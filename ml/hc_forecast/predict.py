"""Live inference from the saved checkpoint (used by the FastAPI backend)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import torch

from .features import HORIZON, MAX_FFILL, WINDOW, build_matrix
from .model import GRUForecaster


class Forecaster:
    def __init__(self, ckpt_path: str | Path):
        ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
        self.version = ckpt["version"]
        self.commodities: dict = ckpt["commodities"]
        self.markets: dict = ckpt["markets"]
        self.stats: dict = ckpt["series_stats"]  # "Commodity|Market" -> {mean, std}
        self.metrics: dict = ckpt.get("series_test_metrics", {})
        self.use_month = ckpt.get("use_month", True)
        self.model = GRUForecaster(len(self.commodities), len(self.markets), **ckpt["hparams"])
        self.model.load_state_dict(ckpt["state_dict"])
        self.model.eval()
        torch.set_num_threads(1)

    def supports(self, commodity: str, market: str) -> bool:
        return f"{commodity}|{market}" in self.stats

    def series_metrics(self, commodity: str, market: str) -> dict | None:
        return self.metrics.get(f"{commodity}|{market}")

    @torch.no_grad()
    def predict(self, commodity: str, market: str, history: pd.DataFrame) -> dict:
        """history: DataFrame with columns date, min_price, max_price, modal_price (₹/quintal)."""
        key = f"{commodity}|{market}"
        if key not in self.stats:
            return {"available": False, "reason": "series not in model"}
        h = history.copy()
        h["date"] = pd.to_datetime(h["date"])
        h = h.set_index("date").sort_index()[["min_price", "max_price", "modal_price"]]
        last_date = h.index.max()
        daily = h.reindex(pd.date_range(last_date - pd.Timedelta(days=WINDOW + MAX_FFILL + 5), last_date, freq="D"))
        X, _, valid = build_matrix(daily, self.stats[key], self.use_month)
        if not valid[-WINDOW:].all() or X[-WINDOW:, 3].sum() < WINDOW // 2:
            return {"available": False,
                    "reason": "Not enough recent observations (needs ≥14 of the last 28 days) for a reliable forecast."}
        x = torch.from_numpy(X[-WINDOW:]).unsqueeze(0)
        c = torch.tensor([self.commodities[commodity]])
        m = torch.tensor([self.markets[market]])
        out = self.model(x, c, m)[0].numpy()  # [H, 3]
        anchor = X[-1, 0]
        mu, sd = self.stats[key]["mean"], self.stats[key]["std"]
        prices = np.exp((out + anchor) * sd + mu)
        dates = pd.date_range(last_date + pd.Timedelta(days=1), periods=HORIZON, freq="D")
        return {"available": True, "horizon": [
            {"date": d.date().isoformat(), "p10": round(float(p[0]), 0), "p50": round(float(p[1]), 0),
             "p90": round(float(p[2]), 0)} for d, p in zip(dates, prices)]}
