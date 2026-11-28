"""Summarise the setting grid: pick on 2017-23, judge on 2024-26."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from xau import config as C

g = pd.read_csv(C.REPORTS / "grid_all_configs.csv")
g = g[(g.n_total >= 200) & (g.n_design >= 100)]
setcols = ["gap", "entry", "disp", "choch", "pad", "sd", "box", "zone", "target", "be", "filter"]
f = lambda v: f"{v:+.2f}"
out = ["# Setting grid for the course strategies (senior-trader variations)\n",
       "Each strategy was re-run with many settings (FVG size, entry point, displacement, CHOCH type, stop buffer, "
       "target 1.5/2/3R, breakeven on/off, filters: all / with SMA50 bias / killzones 02-05 & 07-11 NY). "
       "The best setting was picked on **2017-23 only**, then judged on **2024-26**. Same costs and NO-EDGE rules as before.\n",
       "| Strategy | settings tested | positive in 2017-23 | positive in 2024-26 | best setting (picked on 2017-23) | trades | 2017-23 | 2024-26 | 1.5x costs | 2x costs | win % | verdict | top-10 settings, median 2024-26 | settings passing all rules |",
       "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for s, x in g.groupby("strategy", sort=False):
    b = x.sort_values("avg_design", ascending=False)
    best = b.iloc[0]
    st = ", ".join(f"{k}={best[k]}" for k in setcols if k in best and pd.notna(best[k]))
    top10 = b.head(10).avg_check.median()
    out.append(f"| {s} | {len(x)} | {(x.avg_design > 0).mean():.0%} | {(x.avg_check > 0).mean():.0%} | {st} | {int(best.n_total)} | "
               f"{f(best.avg_design)} (t {best.t_design:.1f}) | {f(best.avg_check)} | {f(best.avg_c15)} | {f(best.avg_c2)} | {best.win:.0%} | "
               f"{best.verdict}{': ' + best.fails if isinstance(best.fails, str) and best.fails else ''} | {f(top10)} | {(x.verdict == 'EDGE').sum()} of {len(x)} |")
edge = g[g.verdict == "EDGE"].sort_values("avg_design", ascending=False)
out.append(f"\n{len(edge)} of {len(g)} settings pass every NO-EDGE rule. With this many tries, roughly 5-10% would pass by luck alone.\n")
if len(edge):
    out.append("Strongest passing settings (by 2017-23 result):\n")
    out.append("| Strategy | settings | trades | 2017-23 | 2024-26 | 2x costs |\n|---|---|---|---|---|---|")
    for r in edge.head(8).itertuples():
        st = ", ".join(f"{k}={getattr(r, k)}" for k in setcols if hasattr(r, k) and pd.notna(getattr(r, k)))
        out.append(f"| {r.strategy} | {st} | {r.n_total} | {f(r.avg_design)} | {f(r.avg_check)} | {f(r.avg_c2)} |")
txt = "\n".join(out) + "\n"
(C.REPORTS / "05_setting_grid.md").write_text(txt)
print(txt)
