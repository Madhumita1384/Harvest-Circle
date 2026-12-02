"""Loading and cleaning AGMARKNET records into daily per-market series.

Findings from inspecting the downloaded data (see ml/reports/data_report.json):
* Fields: State, District, Market, Commodity, Variety, Grade, Arrival_Date (dd/mm/yyyy), Min/Max/Modal
  price in ₹/quintal. There is NO arrivals-quantity field in this resource, so arrivals are not used.
* Dense daily data exists only from mid-2024 (Uzhavar Sandhai farmer markets); 2005–2018 records are a
  few hundred scattered points and are excluded (MIN_DATE).
* Exact duplicate rows and multiple same-day rows (different varieties/grades) occur → one row per
  (commodity, market, date) using the median of each price.
* Anomalies: min > max, modal outside [min, max], implausible spikes/drops (e.g. ₹15/quintal) → handled
  with explicit, logged rules (never silently invented values).
"""
from __future__ import annotations

import glob
import re
from pathlib import Path

import numpy as np
import pandas as pd

MIN_DATE = pd.Timestamp("2024-01-01")
OUTLIER_LOG_RATIO = np.log(2.5)  # point > 2.5x or < 1/2.5x its 15-day rolling median is treated as anomalous
MIN_OBS_PER_SERIES = 400


def normalize_market(name: str) -> str:
    name = re.sub(r"\s+", " ", str(name)).strip()
    name = name.replace("( ", "(").replace(" )", ")")
    return name


def load_raw(raw_dir: str | Path) -> pd.DataFrame:
    files = sorted(glob.glob(str(Path(raw_dir) / "*.csv")))
    if not files:
        raise FileNotFoundError(f"No raw CSVs in {raw_dir}. Run ml/fetch_agmarknet.py first.")
    return pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True)


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    rep: dict = {"raw_rows": int(len(raw))}
    df = raw.copy()
    df["date"] = pd.to_datetime(df["Arrival_Date"], format="%d/%m/%Y", errors="coerce")
    for c in ("Min_Price", "Max_Price", "Modal_Price"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    rep["unparseable_dates"] = int(df["date"].isna().sum())
    df = df.dropna(subset=["date", "Modal_Price"])
    rep["exact_duplicates_removed"] = int(df.duplicated().sum())
    df = df.drop_duplicates()
    rep["rows_before_min_date"] = int((df["date"] < MIN_DATE).sum())
    df = df[df["date"] >= MIN_DATE]

    df["market"] = df["Market"].map(normalize_market)
    df["commodity"] = df["Commodity"].str.strip()
    df["district"] = df["District"].str.strip()
    df["state"] = df["State"].str.strip()
    # max == 0 / missing max or min -> fall back to modal for that bound
    df.loc[df["Max_Price"] <= 0, "Max_Price"] = np.nan
    df.loc[df["Min_Price"] <= 0, "Min_Price"] = np.nan
    df["Max_Price"] = df["Max_Price"].fillna(df["Modal_Price"])
    df["Min_Price"] = df["Min_Price"].fillna(df["Modal_Price"])
    swapped = df["Min_Price"] > df["Max_Price"]
    rep["min_gt_max_swapped"] = int(swapped.sum())
    df.loc[swapped, ["Min_Price", "Max_Price"]] = df.loc[swapped, ["Max_Price", "Min_Price"]].values
    outside = (df["Modal_Price"] < df["Min_Price"]) | (df["Modal_Price"] > df["Max_Price"])
    rep["modal_outside_range_clipped"] = int(outside.sum())
    df["Modal_Price"] = df["Modal_Price"].clip(df["Min_Price"], df["Max_Price"])

    same_day = df.duplicated(["commodity", "market", "date"], keep=False)
    rep["same_day_multi_variety_rows"] = int(same_day.sum())
    agg = (df.groupby(["commodity", "state", "district", "market", "date"], as_index=False)
           .agg(min_price=("Min_Price", "median"), max_price=("Max_Price", "median"),
                modal_price=("Modal_Price", "median")))

    # Anomalous spikes/drops relative to the local (centred) rolling median → removed (treated as missing)
    def flag(g: pd.DataFrame) -> pd.Series:
        s = g.set_index("date")["modal_price"]
        med = s.rolling("15D", center=True, min_periods=5).median()
        ratio = np.abs(np.log(s / med))
        return pd.Series((ratio > OUTLIER_LOG_RATIO).values, index=g.index)

    agg = agg.sort_values(["commodity", "market", "date"])
    mask = agg.groupby(["commodity", "market"], group_keys=False).apply(flag)
    rep["anomalies_removed"] = int(mask.sum())
    rep["anomaly_examples"] = agg[mask].head(10).astype(str).to_dict("records")
    agg = agg[~mask]

    counts = agg.groupby(["commodity", "market"])["date"].transform("size")
    rep["series_dropped_too_short"] = int(agg[counts < MIN_OBS_PER_SERIES].groupby(["commodity", "market"]).ngroups)
    agg = agg[counts >= MIN_OBS_PER_SERIES].reset_index(drop=True)
    rep["clean_rows"] = int(len(agg))
    rep["series"] = int(agg.groupby(["commodity", "market"]).ngroups)
    rep["date_range"] = [str(agg["date"].min().date()), str(agg["date"].max().date())]
    return agg, rep


def to_daily(df: pd.DataFrame, commodity: str, market: str, end: pd.Timestamp | None = None) -> pd.DataFrame:
    """Reindex one series to a continuous daily calendar; missing days stay NaN (masked downstream)."""
    s = df[(df["commodity"] == commodity) & (df["market"] == market)].set_index("date").sort_index()
    idx = pd.date_range(s.index.min(), end or s.index.max(), freq="D")
    return s[["min_price", "max_price", "modal_price"]].reindex(idx)
