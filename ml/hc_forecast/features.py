"""Feature engineering shared by training and serving.

Per day t the input vector is:
  0 z_modal   standardized log modal price (forward-filled over gaps)
  1 z_min     standardized log min price
  2 z_max     standardized log max price
  3 observed  1 if a real observation exists on day t, else 0 (value was carried forward)
  4 gap       days since last real observation / 7
  5,6         day-of-week sin/cos
  7,8         month-of-year sin/cos
Standardization uses mean/std of log modal price from the TRAINING period of each series only.

Target: z_modal(t+h) - z_modal(last input day), h = 1..HORIZON (predicting the change makes the
persistence forecast the "zero" baseline the network must improve on). Targets on days without a real
observation are masked out of the loss and the metrics.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WINDOW = 28
HORIZON = 7
N_FEATURES = 9
MAX_FFILL = 7  # longer gaps break the sequence (not interpolated)
QUANTILES = (0.1, 0.5, 0.9)


def series_stats(daily: pd.DataFrame, train_end: pd.Timestamp) -> dict:
    lm = np.log(daily.loc[:train_end, "modal_price"].dropna())
    return {"mean": float(lm.mean()), "std": float(max(lm.std(), 1e-3))}


def n_features(use_month: bool = True) -> int:
    return N_FEATURES if use_month else N_FEATURES - 2


def build_matrix(daily: pd.DataFrame, stats: dict, use_month: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (X [T, F], z_modal_true [T] with NaN where unobserved, valid_input [T])."""
    mu, sd = stats["mean"], stats["std"]
    obs = daily["modal_price"].notna().values
    filled = daily.ffill(limit=MAX_FFILL)
    z = {c: (np.log(filled[c].values) - mu) / sd for c in ("min_price", "max_price", "modal_price")}
    last_obs = pd.Series(np.where(obs, np.arange(len(obs)), np.nan)).ffill().values
    gap = np.where(np.isnan(last_obs), MAX_FFILL + 1, np.arange(len(obs)) - last_obs)
    idx = daily.index
    dow = idx.dayofweek.values
    mon = idx.month.values - 1
    X = np.stack([z["modal_price"], z["min_price"], z["max_price"], obs.astype(float), gap / 7.0,
                  np.sin(2 * np.pi * dow / 7), np.cos(2 * np.pi * dow / 7),
                  np.sin(2 * np.pi * mon / 12), np.cos(2 * np.pi * mon / 12)], axis=1).astype(np.float32)
    if not use_month:
        X = X[:, :7]
    valid_input = ~np.isnan(X).any(axis=1)
    z_true = np.where(obs, (np.log(daily["modal_price"].values) - mu) / sd, np.nan)
    return np.nan_to_num(X), z_true.astype(np.float32), valid_input


def make_windows(X, z_true, valid_input, target_dates: pd.DatetimeIndex, lo: pd.Timestamp, hi: pd.Timestamp,
                 min_obs_in_window: int = WINDOW // 2):
    """Windows whose first forecast day lies in [lo, hi]. Requires a fully valid input window, at least
    `min_obs_in_window` real observations and a real observation on the last input day."""
    xs, ys, ms, anchors, ends = [], [], [], [], []
    T = len(X)
    for end in range(WINDOW, T):  # end = index of first forecast day
        d = target_dates[end]
        if d < lo or d > hi:
            continue
        win = slice(end - WINDOW, end)
        if not valid_input[win].all() or X[win, 3].sum() < min_obs_in_window or X[end - 1, 3] < 1:
            continue
        tgt = z_true[end:end + HORIZON]
        if len(tgt) < HORIZON:
            tgt = np.concatenate([tgt, np.full(HORIZON - len(tgt), np.nan, dtype=np.float32)])
        mask = ~np.isnan(tgt)
        if not mask.any():
            continue
        anchor = X[end - 1, 0]
        xs.append(X[win])
        ys.append(np.nan_to_num(tgt - anchor))
        ms.append(mask)
        anchors.append(anchor)
        ends.append(end)
    if not xs:
        return None
    return (np.stack(xs), np.stack(ys).astype(np.float32), np.stack(ms), np.array(anchors, dtype=np.float32),
            np.array(ends))
