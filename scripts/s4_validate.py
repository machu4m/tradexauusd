"""Stage 4: verdict per setup x regime, cost stress, walk-forward. Writes reports/03_setups_by_regime.md."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from xau import config as C, validate as V, regime as R

t = pd.read_parquet(C.DATA / "trades.parquet")
t = t[t.cost_ok & t.regime.notna()].copy()
cells = V.cell_table(t)
cells.round(4).to_csv(C.REPORTS / "cells_all.csv", index=False)
ch = cells[cells.chosen].copy()
# Grade A: passes every rule AND still positive at 2x costs AND >= +0.10R in both periods; else B.
ch["grade"] = np.where(ch.verdict != "EDGE", "-",
                       np.where((ch.avg_c2 > 0) & (ch.avg_design >= 0.10) & (ch.avg_check >= 0.10), "A", "B"))
edge = ch[(ch.verdict == "EDGE") & (ch.regime != "ALL")]
import json
json.dump({"design": C.DESIGN_YEARS, "check": C.CHECK_YEARS,
           "cells": edge[["setup", "regime", "scope", "grade", "n_total", "avg_total", "avg_design", "avg_check",
                          "avg_c15", "avg_c2", "years_pos"]].round(3).to_dict("records")},
          open(C.REPORTS / "playbook_cells.json", "w"), indent=1)
wf, picks = V.walk_forward(t)
picks.to_csv(C.REPORTS / "walkforward_picks.csv", index=False)

NAMES = {"W3_M15": "Wave-3 pullback, M15", "W3_H1": "Wave-3 pullback, H1 (hold <=3 days)",
         "PDHL_break": "PDH/PDL breakout (stop order)", "PDHL_sweep": "PDH/PDL sweep + M15 reclaim",
         "Asia_break": "Asia-range breakout, London KZ (M5)", "Asia_sweep": "Asia sweep + M15 reclaim, London KZ",
         "Mom_10to15": "Intraday momentum 10:00->15:00 NY", "Fri_after_down_Thu": "Friday long after down Thursday",
         "Bias_day": "Baseline: trade the SMA50 bias all day"}
fmt = lambda v, d=2: "-" if pd.isna(v) else f"{v:+.{d}f}"
out = []
P = out.append
P("# Stage 3-4 - Setups by regime, validated\n")
P(f"Trades: {len(t):,} after the cost rule (skip if spread + $0.10 > 20% of risk). Every setup: target 2R, breakeven at 1R, "
  "costs = recorded spread + $0.10, same-minute stop/target = stop, news stand-in windows blocked. "
  "Choice made on 2017-23 (May 2017 onward), checked on 2024-26 (to 25 Nov 2026).\n")
P("**NO EDGE** if any of: under 200 trades, losing in 2024-26, under 60% of years positive (years with 5+ trades), "
  "or not profitable at 1.5x costs. The scope (all trades vs only trades with the SMA50 bias) is picked on 2017-23 only.\n")
P("## Verdict matrix (avg R per trade at 1x costs, full period; scope chosen on 2017-23)\n")
P("| Setup | " + " | ".join(f"{r} {R.REGIME_NAMES[r]}" for r in V.REGS) + " | All regimes |")
P("|---|" + "---|" * 5)
for s in NAMES:
    row = []
    for r in V.REGS + ["ALL"]:
        c = ch[(ch.setup == s) & (ch.regime == r)]
        if c.empty:
            row.append("-"); continue
        c = c.iloc[0]
        tag = f"**EDGE {c.grade}**" if c.verdict == "EDGE" and c.regime != "ALL" else ("edge" if c.verdict == "EDGE" else "no edge")
        sc = " (bias)" if c.scope == "with_bias" else ""
        row.append(f"{tag} {fmt(c.avg_total)}{sc}, n {c.n_total}")
    P(f"| {NAMES[s]} | " + " | ".join(row) + " |")

P("\n## Cells that pass, and the closest misses\n")
P("| Setup | Regime | Scope | Trades | 2017-23 avg (t) | 2024-26 avg (n) | 1.5x costs | 2x costs | Years + | Win % | PF | Max DD (R) | Verdict / failed rules |")
P("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
show = ch[ch.regime != "ALL"].copy()
show["nfail"] = show.fails.str.count(";") + (show.fails != "").astype(int)
show = show.sort_values(["nfail", "avg_total"], ascending=[True, False]).head(14)
for c in show.itertuples():
    P(f"| {NAMES[c.setup]} | {c.regime} | {c.scope} | {c.n_total} | {fmt(c.avg_design)} ({fmt(c.t_design,1)}) | "
      f"{fmt(c.avg_check)} ({c.n_check}) | {fmt(c.avg_c15)} | {fmt(c.avg_c2)} | "
      f"{c.years_pos:.0%} of {c.years_n} | {c.win:.0%} | {c.pf:.2f} | {c.maxdd:.1f} | {c.verdict}{': ' + c.fails if c.fails else ''} |")

P("\nGrade **A** = passes every rule, still positive at 2x costs, and at least +0.10R in both 2017-23 and 2024-26. "
  "Grade **B** = passes the rules but weaker (trade at half risk or demo). The All-regimes column is for reference only.\n")
P("### Year by year, graded cells (R at 1x costs; B cells at half weight)\n")
yrs = sorted(t.tday.dt.year.unique())
P("| Cell | " + " | ".join(str(y) for y in yrs) + " |\n|---|" + "---|" * len(yrs))
port = pd.Series(0.0, index=yrs)
for c in edge.sort_values("grade").itertuples():
    x = V.SCOPES[c.scope](t[(t.setup == c.setup) & (t.regime == c.regime)])
    y = x.groupby(x.tday.dt.year).r_1x.sum().reindex(yrs, fill_value=0)
    port += y * (1 if c.grade == "A" else 0.5)
    P(f"| {c.grade} {c.setup} / {c.regime} / {c.scope} | " + " | ".join(f"{v:+.1f}" for v in y) + " |")
P("| **Playbook total (A full, B half)** | " + " | ".join(f"**{v:+.1f}**" for v in port) + " |")
P("\nThis table uses cells chosen with hindsight of 2024-26, so it flatters; the walk-forward below is the honest estimate.")

P("\n## Walk-forward (each year traded with cells picked from earlier years only)\n")
P("Pick rule each 1 January: 100+ past trades, positive past average, 60%+ positive past years, positive at 1.5x costs.\n")
P("| Year | cells picked | trades | avg R | total R | avg R at 1.5x |\n|---|---|---|---|---|---|")
for r in wf.itertuples():
    P(f"| {r.year} | {r.cells} | {r.trades} | {fmt(r.avg_r)} | {fmt(r.sum_r,1)} | {fmt(r.avg_r_c15)} |")
tot = wf.sum_r.sum(); nt = wf.trades.sum()
P(f"\nOut-of-sample 2020-2026: {nt} trades, {tot:+.1f}R total, {tot/max(nt,1):+.3f}R per trade.")
P(f"\n{len(cells[cells.regime!='ALL'])} setup x regime x scope combinations were evaluated, so a few passes are expected by luck alone; "
  "the 2024-26 check and the walk-forward are the guard against that.")
txt = "\n".join(out) + "\n"
(C.REPORTS / "03_setups_by_regime.md").write_text(txt)
print(txt)
print(picks.groupby("cell").year.apply(list).to_string())
