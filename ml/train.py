"""Train + evaluate the GRU price forecaster on real AGMARKNET data.

    python ml/train.py            # clean -> split -> experiments -> select on validation -> evaluate -> save

Model selection uses the VALIDATION set only (lowest validation P50 MAE in ₹/quintal). Test metrics for every
candidate are logged to reports/experiments.csv for transparency but are never used to choose.

Outputs
  ml/data/processed/prices_clean.csv   cleaned daily observations (also loaded into the app DB)
  ml/data/markets.json                 approximate market coordinates
  ml/artifacts/gru_forecaster.pt       trained checkpoint (weights + vocab + normalization stats)
  ml/artifacts/metadata.json           splits, hyper-parameters, metrics vs. baselines
  ml/reports/*.png|csv|json            training curves, error analysis, sample predictions, experiments
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import torch

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from hc_forecast.data import clean, load_raw, to_daily  # noqa: E402
from hc_forecast.features import (HORIZON, QUANTILES, WINDOW, build_matrix, make_windows, n_features,  # noqa: E402
                                  series_stats)
from hc_forecast.markets import DISTRICT_CENTROIDS, MARKET_COORDS  # noqa: E402
from hc_forecast.model import GRUForecaster, pinball_loss  # noqa: E402

SEED = 42
TRAIN_END = pd.Timestamp("2025-12-31")
VAL_END = pd.Timestamp("2026-05-31")
BATCH, MAX_EPOCHS, PATIENCE = 256, 60, 8
VERSION = "gru-v2"

# Candidate configurations (small, pre-declared grid; chosen by validation MAE)
EXPERIMENTS = [
    {"name": "A_h64_month", "use_month": True, "lr": 1e-3, "wd": 1e-5,
     "hparams": {"hidden": 64, "layers": 2, "dropout": 0.2, "emb_c": 4, "emb_m": 8}},
    {"name": "B_h64_nomonth", "use_month": False, "lr": 1e-3, "wd": 1e-5,
     "hparams": {"hidden": 64, "layers": 2, "dropout": 0.2, "emb_c": 4, "emb_m": 8}},
    {"name": "C_h32_nomonth_reg", "use_month": False, "lr": 5e-4, "wd": 1e-4,
     "hparams": {"hidden": 32, "layers": 1, "dropout": 0.3, "emb_c": 4, "emb_m": 4}},
    {"name": "D_h32_month_reg", "use_month": True, "lr": 5e-4, "wd": 1e-4,
     "hparams": {"hidden": 32, "layers": 1, "dropout": 0.3, "emb_c": 4, "emb_m": 4}},
]

ART, REP, PROC = ROOT / "artifacts", ROOT / "reports", ROOT / "data" / "processed"


def set_seed(s=SEED):
    random.seed(s)
    np.random.seed(s)
    torch.manual_seed(s)


def prepare(df, commodities, markets, use_month):
    test_start = VAL_END + pd.Timedelta(days=1)
    end_all = df["date"].max()
    splits = {"train": [], "val": [], "test": []}
    stats = {}
    for (com, mkt), _ in df.groupby(["commodity", "market"]):
        key = f"{com}|{mkt}"
        daily = to_daily(df, com, mkt)
        if daily.loc[:TRAIN_END, "modal_price"].notna().sum() < 120:
            continue  # not enough training history to fit normalization reliably
        st = series_stats(daily, TRAIN_END)
        stats[key] = st
        X, z, valid = build_matrix(daily, st, use_month)
        for name, lo, hi in (("train", daily.index[0], TRAIN_END),
                             ("val", TRAIN_END + pd.Timedelta(days=1), VAL_END),
                             ("test", test_start, end_all)):
            # forecast origins are cut so that train/val targets never fall into a later split
            hi_eff = hi - pd.Timedelta(days=HORIZON - 1) if name != "test" else hi
            w = make_windows(X, z, valid, daily.index, lo, hi_eff)
            if w is None:
                continue
            xs, ys, ms, anchors, ends = w
            n = len(xs)
            splits[name].append({"x": xs, "y": ys, "m": ms, "anchor": anchors,
                                 "c": np.full(n, commodities[com]), "k": np.full(n, markets[mkt]),
                                 "key": [key] * n, "date": daily.index[ends],
                                 "hist_modal": [daily["modal_price"].values[e - WINDOW:e] for e in ends]})

    def cat(parts):
        out = {k: np.concatenate([p[k] for p in parts]) for k in ("x", "y", "m", "anchor", "c", "k")}
        out["key"] = sum((p["key"] for p in parts), [])
        out["date"] = np.concatenate([np.asarray(p["date"]) for p in parts])
        out["hist_modal"] = sum((p["hist_modal"] for p in parts), [])
        return out

    return {k: cat(v) for k, v in splits.items()}, stats


def tensors(d):
    return [torch.from_numpy(d["x"]), torch.from_numpy(d["y"]), torch.from_numpy(d["m"]),
            torch.from_numpy(d["c"]).long(), torch.from_numpy(d["k"]).long()]


def fit(cfg, D, n_com, n_mkt):
    set_seed()
    tr, va = tensors(D["train"]), tensors(D["val"])
    model = GRUForecaster(n_com, n_mkt, n_features=n_features(cfg["use_month"]), **cfg["hparams"])
    opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"], weight_decay=cfg["wd"])
    sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, factor=0.5, patience=3)
    history, best, best_state, bad = [], float("inf"), None, 0
    n = len(tr[0])
    t0 = time.time()
    for epoch in range(1, MAX_EPOCHS + 1):
        model.train()
        perm = torch.randperm(n)
        tot = 0.0
        for i in range(0, n, BATCH):
            idx = perm[i:i + BATCH]
            x, y, m, c, k = (t[idx] for t in tr)
            loss = pinball_loss(model(x, c, k), y, m)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            tot += loss.item() * len(idx)
        model.eval()
        with torch.no_grad():
            vl = pinball_loss(model(va[0], va[3], va[4]), va[1], va[2]).item()
        tl = tot / n
        sched.step(vl)
        history.append({"epoch": epoch, "train_loss": tl, "val_loss": vl, "lr": opt.param_groups[0]["lr"]})
        print(f"  [{cfg['name']}] epoch {epoch:3d} train {tl:.4f} val {vl:.4f}", flush=True)
        if vl < best - 1e-5:
            best, bad = vl, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    model.load_state_dict(best_state)
    model.eval()
    return model, history, best, round(time.time() - t0, 1)


def predict_split(model, d):
    T = tensors(d)
    with torch.no_grad():
        return model(T[0], T[3], T[4]).numpy()


def main():
    for d in (ART, REP, PROC):
        d.mkdir(parents=True, exist_ok=True)
    raw = load_raw(ROOT / "data" / "raw")
    df, report = clean(raw)
    df.to_csv(PROC / "prices_clean.csv", index=False)
    (REP / "data_report.json").write_text(json.dumps(report, indent=2, default=str))
    print("cleaning:", {k: v for k, v in report.items() if k != "anomaly_examples"})
    commodities = {c: i for i, c in enumerate(sorted(df["commodity"].unique()))}
    markets = {m: i for i, m in enumerate(sorted(df["market"].unique()))}
    end_all = df["date"].max()
    test_start = VAL_END + pd.Timedelta(days=1)

    data_cache, runs = {}, []
    for cfg in EXPERIMENTS:
        if cfg["use_month"] not in data_cache:
            data_cache[cfg["use_month"]] = prepare(df, commodities, markets, cfg["use_month"])
        D, stats = data_cache[cfg["use_month"]]
        model, history, best, secs = fit(cfg, D, len(commodities), len(markets))
        val_eval = evaluate(D["val"], predict_split(model, D["val"]), stats)
        test_eval = evaluate(D["test"], predict_split(model, D["test"]), stats)
        row = {"name": cfg["name"], "use_month": cfg["use_month"], "lr": cfg["lr"], "weight_decay": cfg["wd"],
               **{f"hp_{k}": v for k, v in cfg["hparams"].items()}, "epochs": len(history), "seconds": secs,
               "best_val_pinball": round(best, 5),
               "val_MAE_gru": val_eval["summary"]["overall"]["gru"]["MAE"],
               "val_MAE_persistence": val_eval["summary"]["overall"]["persist"]["MAE"],
               "test_MAE_gru": test_eval["summary"]["overall"]["gru"]["MAE"],
               "test_MAE_persistence": test_eval["summary"]["overall"]["persist"]["MAE"],
               "test_coverage_%": test_eval["summary"]["interval_p10_p90_coverage_%"]}
        print(row, flush=True)
        runs.append((row, cfg, model, history, best, secs, val_eval, test_eval))
    pd.DataFrame([r[0] for r in runs]).to_csv(REP / "experiments.csv", index=False)

    row, cfg, model, history, best, secs, val_eval, test_eval = min(runs, key=lambda r: r[0]["val_MAE_gru"])
    print("selected (by validation MAE):", cfg["name"])
    D, stats = data_cache[cfg["use_month"]]
    results = {"val": val_eval, "test": test_eval}

    series_metrics = {}
    for key, g in test_eval["frame"].groupby("key"):
        series_metrics[key] = {"mae": round(float(g["ae_gru"].mean()), 1),
                               "mape": round(float(g["ape_gru"].mean()), 2),
                               "persistence_mae": round(float(g["ae_persist"].mean()), 1),
                               "n_points": int(len(g))}

    te = tensors(D["test"])
    x1, c1, k1 = te[0][:1], te[3][:1], te[4][:1]
    with torch.no_grad():
        for _ in range(10):
            model(x1, c1, k1)
        t1 = time.perf_counter()
        for _ in range(200):
            model(x1, c1, k1)
    latency_ms = (time.perf_counter() - t1) / 200 * 1000

    hparams = {**cfg["hparams"], "n_features": n_features(cfg["use_month"])}
    torch.save({"version": VERSION, "state_dict": model.state_dict(), "hparams": hparams,
                "use_month": cfg["use_month"], "commodities": commodities, "markets": markets,
                "series_stats": stats, "series_test_metrics": series_metrics, "window": WINDOW, "horizon": HORIZON,
                "quantiles": QUANTILES, "experiment": cfg["name"]}, ART / "gru_forecaster.pt")

    features = ["log modal/min/max (standardized per series on training data)", "observed-day mask",
                "days since last observation", "day-of-week sin/cos"]
    if cfg["use_month"]:
        features.append("month sin/cos")
    meta = {
        "version": VERSION, "selected_experiment": cfg["name"], "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "data_source": "AGMARKNET — 'Variety-wise Daily Market Prices Data of Commodity', data.gov.in "
                       "(resource 35985678-0d79-46b4-9ed6-6f13308a1d24)",
        "scope": {"state": "Tamil Nadu", "districts": sorted(df["district"].unique().tolist()),
                  "commodities": list(commodities), "n_series": len(stats), "n_markets": len(markets)},
        "data_last_date": str(end_all.date()),
        "splits": {"train": f"{df['date'].min().date()} – {TRAIN_END.date()}",
                   "val": f"{(TRAIN_END + pd.Timedelta(days=1)).date()} – {VAL_END.date()}",
                   "test": f"{test_start.date()} – {end_all.date()}",
                   "windows": {k: int(len(v["x"])) for k, v in D.items()}},
        "features": features + ["commodity embedding", "market embedding"],
        "not_used": "Market arrival quantities are not present in this data resource.",
        "window_days": WINDOW, "horizon_days": HORIZON, "quantiles": QUANTILES, "hparams": hparams,
        "training": {"epochs_run": len(history), "best_val_pinball": round(best, 5), "seconds": secs,
                     "optimizer": f"Adam lr={cfg['lr']}, weight_decay={cfg['wd']}, batch={BATCH}, "
                                  f"early stopping patience={PATIENCE}",
                     "selection": "lowest validation P50 MAE among reports/experiments.csv"},
        "metrics": {s: r["summary"] for s, r in results.items()},
        "inference_latency_ms_cpu": round(latency_ms, 2),
        "cleaning": {k: v for k, v in report.items() if k != "anomaly_examples"},
        "limitations": [
            "Only ~2.4 years of dense daily data (mid-2024 onward), so yearly seasonality cannot be learned reliably.",
            "Day-to-day prices are highly persistent; the previous day's price is a very strong baseline.",
            "Uzhavar Sandhai prices are farmer-market prices fixed daily by market officials; other mandis may differ.",
            "Forecasts are indicative wholesale references, not guaranteed or retail prices.",
            "Supply shocks (weather, transport) are not observable from price history alone."],
    }
    (ART / "metadata.json").write_text(json.dumps(meta, indent=2, default=str))
    pd.DataFrame(history).to_csv(REP / "training_history.csv", index=False)
    write_markets(df)
    make_plots(history, test_eval, D["test"], q_test=None, stats=stats)
    print(json.dumps({s: r["summary"]["overall"] for s, r in results.items()}, indent=2))
    print(f"latency {latency_ms:.2f} ms; saved {ART / 'gru_forecaster.pt'}")


def evaluate(d, q, stats) -> dict:
    """Metrics in ₹/quintal on real observed target days only, vs. persistence and moving averages."""
    rows = []
    for i in range(len(d["x"])):
        key = d["key"][i]
        mu, sd = stats[key]["mean"], stats[key]["std"]
        anchor = d["anchor"][i]
        hist = np.asarray(d["hist_modal"][i], dtype=float)
        last = np.exp(anchor * sd + mu)
        ma7 = np.nanmean(hist[-7:]) if np.isfinite(hist[-7:]).any() else last
        ma28 = np.nanmean(hist) if np.isfinite(hist).any() else last
        for h in range(HORIZON):
            if not d["m"][i, h]:
                continue
            actual = float(np.exp((d["y"][i, h] + anchor) * sd + mu))
            p10, p50, p90 = np.exp((q[i, h] + anchor) * sd + mu)
            rows.append({"key": key, "commodity": key.split("|")[0], "h": h + 1,
                         "origin": pd.Timestamp(d["date"][i]) - pd.Timedelta(days=1),
                         "actual": actual, "gru": p50, "p10": p10, "p90": p90, "persist": last, "ma7": ma7,
                         "ma28": ma28})
    f = pd.DataFrame(rows)
    for m in ("gru", "persist", "ma7", "ma28"):
        f[f"ae_{m}"] = (f[m] - f["actual"]).abs()
        f[f"se_{m}"] = (f[m] - f["actual"]) ** 2
        f[f"ape_{m}"] = f[f"ae_{m}"] / f["actual"] * 100
        f[f"sape_{m}"] = 200 * f[f"ae_{m}"] / (f[m].abs() + f["actual"].abs())
    f["covered"] = (f["actual"] >= f["p10"]) & (f["actual"] <= f["p90"])
    # direction: did the model call the move (vs. last price) correctly, among moves > 2%
    move = (f["actual"] - f["persist"]) / f["persist"]
    big = move.abs() > 0.02
    f_dir = (np.sign(f["gru"] - f["persist"]) == np.sign(f["actual"] - f["persist"]))[big]

    def summ(g):
        out = {}
        for m in ("gru", "persist", "ma7", "ma28"):
            out[m] = {"MAE": round(float(g[f"ae_{m}"].mean()), 1),
                      "RMSE": round(float(np.sqrt(g[f"se_{m}"].mean())), 1),
                      "MAPE_%": round(float(g[f"ape_{m}"].mean()), 2),
                      "sMAPE_%": round(float(g[f"sape_{m}"].mean()), 2)}
        return out

    summary = {"n_points": int(len(f)), "overall": summ(f),
               "by_horizon": {int(h): summ(g) for h, g in f.groupby("h")},
               "by_commodity": {c: summ(g) for c, g in f.groupby("commodity")},
               "interval_p10_p90_coverage_%": round(float(f["covered"].mean() * 100), 1),
               "interval_mean_width_rs": round(float((f["p90"] - f["p10"]).mean()), 1),
               "direction_accuracy_on_moves_gt2pct_%": round(float(f_dir.mean() * 100), 1) if len(f_dir) else None,
               "gru_mae_improvement_vs_persistence_%": round(
                   float((1 - f["ae_gru"].mean() / f["ae_persist"].mean()) * 100), 2)}
    return {"summary": summary, "frame": f, "q": None}


def write_markets(df):
    out = {}
    for m in sorted(df["market"].unique()):
        district = df.loc[df["market"] == m, "district"].iloc[0]
        coords = MARKET_COORDS.get(m)
        src = "locality"
        if coords is None:
            coords, src = DISTRICT_CENTROIDS.get(district), "district_centroid"
        if coords:
            out[m] = {"lat": coords[0], "lng": coords[1], "district": district, "precision": src}
    (ROOT / "data" / "markets.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))


def make_plots(history, test_eval, dtest, q_test, stats):
    h = pd.DataFrame(history)
    plt.figure(figsize=(7, 4))
    plt.plot(h.epoch, h.train_loss, label="train")
    plt.plot(h.epoch, h.val_loss, label="validation")
    plt.xlabel("epoch"); plt.ylabel("pinball loss (standardized log price)"); plt.title("GRU training curves")
    plt.legend(); plt.grid(alpha=.3); plt.tight_layout(); plt.savefig(REP / "training_curves.png", dpi=150); plt.close()

    s = test_eval["summary"]
    hs = sorted(s["by_horizon"])
    plt.figure(figsize=(7, 4))
    for m, lab in (("gru", "GRU (P50)"), ("persist", "Previous price"), ("ma7", "7-day mean"), ("ma28", "28-day mean")):
        plt.plot(hs, [s["by_horizon"][k][m]["MAE"] for k in hs], marker="o", label=lab)
    plt.xlabel("forecast horizon (days ahead)"); plt.ylabel("MAE (₹/quintal)")
    plt.title("Test error by horizon vs. baselines"); plt.legend(); plt.grid(alpha=.3); plt.tight_layout()
    plt.savefig(REP / "error_by_horizon.png", dpi=150); plt.close()

    comms = sorted(s["by_commodity"])
    xs = np.arange(len(comms)); wdt = 0.2
    plt.figure(figsize=(7, 4))
    for j, (m, lab) in enumerate((("gru", "GRU"), ("persist", "Previous"), ("ma7", "MA-7"), ("ma28", "MA-28"))):
        plt.bar(xs + (j - 1.5) * wdt, [s["by_commodity"][c][m]["MAPE_%"] for c in comms], wdt, label=lab)
    plt.xticks(xs, comms); plt.ylabel("MAPE %"); plt.title("Test MAPE by commodity"); plt.legend()
    plt.tight_layout(); plt.savefig(REP / "mape_by_commodity.png", dpi=150); plt.close()

    f = test_eval["frame"]
    f.sample(min(len(f), 5000), random_state=0).to_csv(REP / "test_predictions_sample.csv", index=False)
    # error distribution
    plt.figure(figsize=(7, 4))
    err = (f["gru"] - f["actual"]) / f["actual"] * 100
    plt.hist(err.clip(-80, 80), bins=80, alpha=.8)
    plt.xlabel("GRU P50 error (% of actual)"); plt.ylabel("count"); plt.title("Test error distribution")
    plt.tight_layout(); plt.savefig(REP / "error_distribution.png", dpi=150); plt.close()

    # one-day-ahead tracking for a few series + best/worst cases
    h1 = f[f.h == 1]
    picks = h1.groupby("key")["ae_gru"].mean().sort_values()
    chosen = [k for k in ("Tomato|Anna nagar(Uzhavar Sandhai)", "Onion|Singanallur(Uzhavar Sandhai)",
                          "Brinjal|Hasthampatti(Uzhavar Sandhai)") if k in picks.index] or list(picks.index[:3])
    fig, axes = plt.subplots(len(chosen), 1, figsize=(9, 3 * len(chosen)), sharex=False)
    for ax, k in zip(np.atleast_1d(axes), chosen):
        g = h1[h1.key == k].sort_values("origin")
        ax.plot(g.origin + pd.Timedelta(days=1), g.actual, label="actual", color="black", lw=1)
        ax.plot(g.origin + pd.Timedelta(days=1), g.gru, label="GRU P50 (1 day ahead)", color="tab:green", lw=1)
        ax.fill_between(g.origin + pd.Timedelta(days=1), g.p10, g.p90, color="tab:green", alpha=.2, label="P10–P90")
        ax.set_title(k.replace("|", " — ")); ax.set_ylabel("₹/quintal"); ax.grid(alpha=.3)
    np.atleast_1d(axes)[0].legend(loc="upper left")
    plt.tight_layout(); plt.savefig(REP / "sample_forecasts.png", dpi=150); plt.close()

    examples = {"best_series_1d": picks.head(5).round(1).to_dict(), "worst_series_1d": picks.tail(5).round(1).to_dict(),
                "largest_errors": f.nlargest(10, "ape_gru")[["key", "origin", "h", "actual", "gru", "persist",
                                                             "ape_gru"]].astype(str).to_dict("records"),
                "accurate_examples": f.nsmallest(10, "ape_gru")[["key", "origin", "h", "actual", "gru",
                                                                 "ape_gru"]].astype(str).to_dict("records")}
    (REP / "error_analysis.json").write_text(json.dumps(examples, indent=2))


if __name__ == "__main__":
    main()
