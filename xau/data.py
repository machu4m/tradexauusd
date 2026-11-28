"""Load Exness MT5 history exports and attach UTC / New York / Dubai clocks."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C


def read_mt5_csv(path) -> pd.DataFrame:
    """Read an MT5 'Export bars' CSV (tab separated, <DATE> [<TIME>] OHLC ...)."""
    df = pd.read_csv(path, sep="\t")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    ts = df["date"] + " " + (df["time"] if "time" in df else "00:00:00")
    out = pd.DataFrame({
        "ts": pd.to_datetime(ts, format="%Y.%m.%d %H:%M:%S"),
        "o": df["open"].astype("float64"), "h": df["high"].astype("float64"),
        "l": df["low"].astype("float64"), "c": df["close"].astype("float64"),
        "tv": df["tickvol"].astype("int64"), "sp": df["spread"].astype("int32"),
    })
    return out.sort_values("ts").drop_duplicates("ts").reset_index(drop=True)


def add_clocks(df: pd.DataFrame, col: str = "ts") -> pd.DataFrame:
    """Add naive local-time columns: ts_ny, ts_dxb, plus NY trading date and hour."""
    utc = df[col].dt.tz_localize(C.SERVER_TZ).dt.tz_convert("UTC")
    df["ts_ny"] = utc.dt.tz_convert(C.NY_TZ).dt.tz_localize(None)
    df["ts_dxb"] = utc.dt.tz_convert(C.DXB_TZ).dt.tz_localize(None)
    # trading date: bars from 17:00 NY belong to the next calendar day
    df["tday"] = (df["ts_ny"] + pd.Timedelta(hours=24 - C.NY_DAY_ROLL_HOUR)).dt.normalize()
    df["ny_min"] = (df["ts_ny"].dt.hour * 60 + df["ts_ny"].dt.minute).astype("int16")
    return df


def m1_start(df: pd.DataFrame, min_bars: int = 1000, streak_len: int = 20) -> pd.Timestamp:
    """First server date that opens a run of `streak_len` weekdays with >= min_bars M1 bars."""
    per_day = df.groupby(df["ts"].dt.normalize()).size()
    per_day = per_day[per_day.index.dayofweek < 5]
    dense = (per_day >= min_bars).to_numpy()
    streak = 0
    for i, ok in enumerate(dense):
        streak = streak + 1 if ok else 0
        if streak == streak_len:
            return per_day.index[i - streak_len + 1]
    raise ValueError("no dense M1 period found")


def build_cache() -> dict:
    """Parse raw CSVs once and store parquet files under data/."""
    C.DATA.mkdir(exist_ok=True)
    m1 = read_mt5_csv(C.RAW / "XAUUSDm_M1.csv")
    start = m1_start(m1)
    m1 = m1[m1["ts"] >= start].reset_index(drop=True)
    m1 = add_clocks(m1)
    m1.to_parquet(C.DATA / "xau_m1.parquet", index=False)
    d1 = read_mt5_csv(C.RAW / "XAUUSDm_D1.csv")
    d1.to_parquet(C.DATA / "xau_d1.parquet", index=False)
    h4 = read_mt5_csv(C.RAW / "XAUUSDm_H4.csv")
    h4.to_parquet(C.DATA / "xau_h4.parquet", index=False)
    dxy = read_mt5_csv(C.RAW / "DXYm_D1.csv")
    dxy.to_parquet(C.DATA / "dxy_d1.parquet", index=False)
    return {"m1_start": start, "m1_rows": len(m1)}


def load(name: str) -> pd.DataFrame:
    return pd.read_parquet(C.DATA / f"{name}.parquet")


def resample_ny(m1: pd.DataFrame, rule: str) -> pd.DataFrame:
    """Resample M1 to a higher timeframe on the New York clock (bars labelled by open)."""
    g = m1.set_index("ts_ny").resample(rule, label="left", closed="left")
    out = pd.DataFrame({"o": g["o"].first(), "h": g["h"].max(), "l": g["l"].min(),
                        "c": g["c"].last(), "tv": g["tv"].sum(), "sp": g["sp"].median()})
    return out.dropna(subset=["o"])
