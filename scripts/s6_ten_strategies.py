"""Backtest the ten course strategies with the same engine, costs and rules as the playbook."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from xau import config as C, data, validate as V, strategies10 as S
from xau.backtest import Market, block_news, simulate

t0 = time.time()
m1 = data.load("xau_m1")
if m1.ts_ny.iloc[-1].hour < 16:
    m1 = m1[m1.tday < m1.tday.max()]
mk = Market(m1, pd.read_parquet(C.DATA / "regime_for_day.parquet"))
block_news(mk)
tv = m1["tv"].to_numpy(dtype=float)
gens = [("1", S.s1_po3), ("2", S.s2_two_candle), ("3", lambda m: S.s3_volume_profile(m, tv)),
        ("4", S.s4_trendline_retest), ("5", S.s5_false_breakout), ("6", S.s6_ny_sd_ifvg),
        ("7", S.s7_ny_hour_sweep), ("7b", lambda m: S.s7_ny_hour_sweep(m, choch=False)),
        ("8", S.s8_pivots), ("9", S.s9_three_touch), ("10", S.s10_daily_range)]
parts = []
for k, g in gens:
    cand = g(mk)
    tr = simulate(mk, cand)
    print(k, len(cand), "candidates ->", len(tr), "trades", f"{time.time()-t0:.0f}s", flush=True)
    parts.append(tr)
t = pd.concat(parts, ignore_index=True)
t["cost_ok"] = t.cost_r <= 0.20
t.to_parquet(C.DATA / "trades_ten.parquet", index=False)
