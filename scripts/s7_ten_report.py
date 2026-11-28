"""Score the ten strategies and write reports/04_ten_strategies.md."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from xau import config as C, validate as V

t = pd.read_parquet(C.DATA / "trades_ten.parquet")
t = t[t.cost_ok & t.regime.notna()].copy()
cells = V.cell_table(t)
cells.round(4).to_csv(C.REPORTS / "cells_ten.csv", index=False)
rows = []
for s, x in t.groupby("setup", sort=False):
    e = V.evaluate_cell(x)
    b = V.evaluate_cell(x[x.with_bias])
    rc = cells[(cells.setup == s) & cells.chosen & (cells.regime != "ALL")].sort_values("avg_total", ascending=False).iloc[0]
    rows.append({"setup": s, "n": e["n_total"], "win": e["win"], "target": (x.outcome == "target").mean(),
                 "avg": e["avg_total"], "des": e["avg_design"], "chk": e["avg_check"], "c15": e["avg_c15"],
                 "yrs": e["years_pos"], "verdict": e["verdict"], "fails": e["fails"], "bias_avg": b["avg_total"],
                 "best": f"{rc.regime}/{rc.scope}: {rc.avg_total:+.2f}R n{rc.n_total} -> {rc.verdict}" + (f" ({rc.fails})" if rc.fails else "")})
r = pd.DataFrame(rows)
f = lambda v: f"{v:+.2f}"
out = ["# Ten course strategies - backtest on Exness XAUUSDm M1 (May 2017 - Nov 2026)\n",
       "Same engine and costs as the playbook: recorded spread + $0.10, stop-first on same-minute hits, target 2R, "
       "stop to entry at 1R, flat by 16:59 NY, news windows blocked, skip if cost > 20% of stop. "
       "Win % = trades closed in profit after costs. Rules fixed in advance where the course was vague (see xau/strategies10.py).\n",
       "| # | Strategy | Trades | Win % | Hit 2R | Avg R | 2017-23 | 2024-26 | 1.5x costs | Years + | Verdict | With SMA50 bias | Best regime cell |",
       "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for q in r.itertuples():
    out.append(f"| {q.setup.split('_')[0][1:]} | {q.setup} | {q.n} | {q.win:.0%} | {q.target:.0%} | {f(q.avg)} | {f(q.des)} | {f(q.chk)} | "
               f"{f(q.c15)} | {q.yrs:.0%} | {q.verdict}{': ' + q.fails if q.fails else ''} | {f(q.bias_avg)} | {q.best} |")
txt = "\n".join(out) + "\n"
(C.REPORTS / "04_ten_strategies.md").write_text(txt)
print(r[["setup", "n", "win", "target", "avg", "des", "chk", "c15", "yrs", "verdict", "bias_avg"]].round(3).to_string(index=False))
print(r[["setup", "fails", "best"]].to_string(index=False))
