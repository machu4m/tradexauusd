"""Setting grid for the course strategies. Best setting chosen on 2017-23 only, checked on 2024-26."""
import sys, time, itertools, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from xau import config as C, data, validate as V, grid as G, backtest as B
from xau.backtest import Market, block_news, simulate

t0 = time.time()
m1 = data.load("xau_m1")
if m1.ts_ny.iloc[-1].hour < 16:
    m1 = m1[m1.tday < m1.tday.max()]
mk = Market(m1, pd.read_parquet(C.DATA / "regime_for_day.parquet"))
block_news(mk)

sweep = dict(gap=[0, 0.5], entry=["edge", "mid", "mkt"], disp=[3, 24], choch=["none", "swing"], pad=[0.1, 0.5])
grids = {
    "1 PO3 sweep+FVG": (G.g1_po3, sweep),
    "7 NY 1H sweep+FVG": (G.g7_ny_hour, sweep),
    "2 4H two-candle FVG": (G.g2_two_candle, dict(gap=[0, 0.25, 0.5], entry=["edge", "mid", "mkt"], pad=[0.1, 0.5])),
    "6 NY SD + IFVG": (G.g6_sd, dict(sd=[1.5, 2, 2.5], pad=[0.1, 0.25, 0.5])),
    "5 False-breakout box": (G.g5_box, dict(box=[8, 12, 16], pad=[0.1, 0.5, 1.0])),
    "10 Daily range reversal": (G.g10_range, dict(zone=[0.1, 0.2], pad=[0.1, 0.5, 1.0])),
}
SIM = [(tr, be) for tr in (1.5, 2.0, 3.0) for be in (1.0, 999.0)]
KZ = lambda t: t[t.entry_ny.dt.hour.isin([2, 3, 4, 7, 8, 9, 10])]
FILTERS = {"all": lambda t: t, "bias": lambda t: t[t.with_bias], "killzone": KZ}
res, cache = [], {}
for sname, (gen, space) in grids.items():
    keys = list(space)
    for vals in itertools.product(*space.values()):
        p = dict(zip(keys, vals))
        cand = gen(mk, p, cache)
        if cand.empty:
            continue
        for tr, be in SIM:
            cand["target_r"] = tr
            B.BE_AT_R = be
            t = simulate(mk, cand)
            t = t[(t.cost_r <= 0.20) & t.regime.notna()]
            for fn, f in FILTERS.items():
                x = f(t)
                if len(x) < 100:
                    continue
                e = V.evaluate_cell(x)
                res.append({"strategy": sname, **p, "target": tr, "be": "1R" if be < 10 else "off", "filter": fn,
                            **{k: e[k] for k in ("n_total", "n_design", "avg_design", "t_design", "n_check", "avg_check",
                                                 "avg_total", "win", "avg_c15", "avg_c2", "years_pos", "verdict", "fails")}})
    B.BE_AT_R = 1.0
    print(sname, len([r for r in res if r["strategy"] == sname]), "configs", f"{time.time()-t0:.0f}s", flush=True)
pd.DataFrame(res).to_csv(C.REPORTS / "grid_all_configs.csv", index=False)
