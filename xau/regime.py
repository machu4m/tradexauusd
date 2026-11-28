"""Daily regime engine.

Every feature is ranked against the trailing 12 months (252 daily bars), so the
labels adapt to gold's changing price level and volatility.  The regime used on
a given day is computed from the last *completed* broker D1 bar (no lookahead).

  vol_rank   = percentile of ATR(20)/close among the last 252 days
  trend_rank = percentile of 20-day efficiency ratio among the last 252 days
  regime     = TV trending+volatile | TC trending+calm | RV ranging+volatile | RC ranging+calm
               (trending = trend_rank >= 0.5, volatile = vol_rank >= 0.5)
  bias       = up if close > SMA(50) else down
"""
from __future__ import annotations

import numpy as np
import pandas as pd

RANK_WINDOW = 252
ATR_LEN = 20
ER_LEN = 20
SMA_LEN = 50
REGIMES = ("TV", "TC", "RV", "RC")
REGIME_NAMES = {"TV": "Trending & volatile", "TC": "Trending & calm",
                "RV": "Ranging & volatile", "RC": "Ranging & calm"}


def merge_sundays(d1: pd.DataFrame, last_complete=None) -> pd.DataFrame:
    """Broker D1 bars (UTC days) with the short Sunday bar folded into Monday.
    Bars after `last_complete` (an unfinished day) are dropped."""
    d = d1.copy()
    if last_complete is not None:
        d = d[d["ts"] <= pd.Timestamp(last_complete)]
        while len(d) and d["ts"].iloc[-1].dayofweek == 6:   # Sunday whose Monday is unfinished
            d = d.iloc[:-1]
    d["date"] = d["ts"].dt.normalize()
    sun = d["ts"].dt.dayofweek == 6
    d.loc[sun, "date"] += pd.Timedelta(days=1)
    g = d.groupby("date")
    return pd.DataFrame({"o": g["o"].first(), "h": g["h"].max(), "l": g["l"].min(),
                         "c": g["c"].last(), "tv": g["tv"].sum()})


def pct_rank(s: pd.Series, window: int = RANK_WINDOW) -> pd.Series:
    """Share of the previous `window` values that are <= today's value
    (same definition as Pine's ta.percentrank, reproduced in the MT5 panel)."""
    a = s.to_numpy(dtype=float)
    out = np.full(len(a), np.nan)
    for i in range(window, len(a)):
        w = a[i - window:i]
        if not (np.isnan(w).any() or np.isnan(a[i])):
            out[i] = (w <= a[i]).mean()
    return pd.Series(out, index=s.index)


def features(daily: pd.DataFrame) -> pd.DataFrame:
    """Regime features as of each daily close."""
    d = daily.copy()
    pc = d["c"].shift(1)
    tr = np.maximum(d["h"] - d["l"], np.maximum((d["h"] - pc).abs(), (d["l"] - pc).abs()))
    d["atr"] = tr.rolling(ATR_LEN).mean()
    d["atr_pct"] = d["atr"] / d["c"]
    d["er"] = (d["c"] - d["c"].shift(ER_LEN)).abs() / d["c"].diff().abs().rolling(ER_LEN).sum()
    d["sma50"] = d["c"].rolling(SMA_LEN).mean()
    d["vol_rank"] = pct_rank(d["atr_pct"])
    d["trend_rank"] = pct_rank(d["er"])
    trending = d["trend_rank"] >= 0.5
    volatile = d["vol_rank"] >= 0.5
    d["regime"] = np.select([trending & volatile, trending & ~volatile, ~trending & volatile],
                            ["TV", "TC", "RV"], "RC")
    d.loc[d["vol_rank"].isna() | d["trend_rank"].isna(), "regime"] = None
    d["bias"] = np.where(d["c"] > d["sma50"], "up", "down")
    return d


def regime_for_day(feat: pd.DataFrame) -> pd.DataFrame:
    """Shift by one bar: the label you trade a day with is known at the prior close."""
    cols = ["regime", "bias", "vol_rank", "trend_rank", "atr", "atr_pct", "er", "sma50", "c"]
    r = feat[cols].shift(1)
    r.columns = [f"{c}_prev" if c == "c" else c for c in cols]
    return r


def attach_to_bars(bars: pd.DataFrame, day_regime: pd.DataFrame, ts_col: str = "ts") -> pd.DataFrame:
    """Map intraday bars (server/UTC time) to the regime of their D1 date."""
    date = bars[ts_col].dt.normalize()
    date = date.where(bars[ts_col].dt.dayofweek != 6, date + pd.Timedelta(days=1))
    out = bars.assign(_date=date).merge(day_regime, left_on="_date", right_index=True, how="left")
    return out.drop(columns="_date")
