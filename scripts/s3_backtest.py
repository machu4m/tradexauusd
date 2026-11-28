"""Stage 3: generate candidates for every setup, simulate on M1, save the trade log."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from xau import config as C, data, setups as S
from xau.backtest import Market

t0 = time.time()
m1 = data.load("xau_m1")
if m1.ny_min.iloc[-1] != 16 * 60 + 59 and m1.ts_ny.iloc[-1].hour < 16:
    m1 = m1[m1.tday < m1.tday.max()]                # unfinished last trading day
day = pd.read_parquet(C.DATA / "regime_for_day.parquet")
mk = Market(m1, day)

# News stand-in (no calendar): block entries 10 min either side of first-Friday 08:30 NY and of
# any 08:30 / 10:00 / 14:00 NY minute whose range is >= 4x the median of the previous hour.
rng = pd.Series(mk.h - mk.l)
base = rng.rolling(60).median().shift(1).to_numpy()
ny = pd.DatetimeIndex(mk.ts_ny)
rel = np.isin(mk.ny_min, [8 * 60 + 30, 10 * 60, 14 * 60])
spike = rel & (rng.to_numpy() >= 4 * base)
nfp = (mk.ny_min == 8 * 60 + 30) & (ny.dayofweek == 4) & (ny.day <= 7)
ev = np.flatnonzero(spike | nfp)
blk = np.zeros(len(mk.o) + 1, dtype=np.int32)
tsm = mk.ts.astype("datetime64[m]").astype(np.int64)
lo = np.searchsorted(tsm, tsm[ev] - 10); hi = np.searchsorted(tsm, tsm[ev] + 11)
np.add.at(blk, lo, 1); np.add.at(blk, hi, -1)
mk.blocked = np.cumsum(blk)[:-1] > 0
print(f"news stand-in: {len(ev)} event minutes, {mk.blocked.mean():.2%} of bars blocked")

cand = S.all_candidates(mk)
print("candidates", len(cand), cand.groupby("setup").size().to_dict(), f"{time.time()-t0:.0f}s")
tr = S_trades = __import__("xau.backtest", fromlist=["simulate"]).simulate(mk, cand)
tr["cost_ok"] = tr.cost_r <= 0.20
tr.to_parquet(C.DATA / "trades.parquet", index=False)
print("trades", len(tr), f"{time.time()-t0:.0f}s")
print(tr.groupby("setup").agg(n=("r_1x", "size"), ok=("cost_ok", "mean"), avg=("r_1x", "mean"),
                              win=("gross_r", lambda x: (x > 0).mean())).round(3))
