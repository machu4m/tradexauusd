"""Stage 2: daily regimes, persistence, and next-day behaviour per regime."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from xau import config as C, data, regime as R

d1 = data.load("xau_d1")
m1 = data.load("xau_m1")
last = m1.ts.iloc[-1]
last_complete = last.normalize() - pd.Timedelta(days=1) if last.hour < 21 else last.normalize()
daily = R.merge_sundays(d1, last_complete)
feat = R.features(daily)
day = R.regime_for_day(feat)                       # label used to trade each date
feat.round(5).to_csv(C.REPORTS / "regimes_daily.csv", index_label="date")
day.to_parquet(C.DATA / "regime_for_day.parquet")

# NY trading days from M1 (17:00 NY roll)
g = m1.groupby("tday")
ny = pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last(), "n": g.size()})
ny = ny[ny.n > 600]
ny = ny.join(day, how="inner").dropna(subset=["regime"])
ny["ret"] = ny.c / ny.o - 1
ny["rng_atr"] = (ny.h - ny.l) / ny.atr
ny["body"] = (ny.c - ny.o).abs() / (ny.h - ny.l)
ny["trend_day"] = ny.body >= 0.6
ny["prev_dir"] = np.sign(ny.c.shift(1) - ny.o.shift(1))
ny["repeat"] = np.sign(ny.c - ny.o) == ny.prev_dir
bs = np.where(ny.bias == "up", 1, -1)
ny["ret_bias_atr"] = (ny.c - ny.o) * bs / ny.atr
pdh, pdl = ny.h.shift(1), ny.l.shift(1)
ny["brk_pdh"], ny["brk_pdl"] = ny.h > pdh, ny.l < pdl
ny["brk_with"] = np.where(bs > 0, ny.brk_pdh, ny.brk_pdl)
ny["brk_against"] = np.where(bs > 0, ny.brk_pdl, ny.brk_pdh)
ny = ny.iloc[1:]

out = []
P = out.append
last = feat.dropna(subset=["regime"]).iloc[-1]
P("# Stage 2 - Regime engine\n")
P("**How a day is labelled** (known at the previous broker D1 close, so it can be used live):\n")
P("- Volatility = ATR(20) as % of price, ranked against the last 252 days. Volatile = top half.")
P("- Trend = 20-day efficiency ratio (net move / total path), ranked against the last 252 days. Trending = top half.")
P("- Four regimes: **TV** trending & volatile, **TC** trending & calm, **RV** ranging & volatile, **RC** ranging & calm.")
P("- Bias = price above / below the 50-day SMA (direction filter for trend setups).")
P("- Broker D1 bars are UTC days; the short Sunday bar is merged into Monday. "
  "The label for New York trading day D comes from the D1 bar that closes at 00:00 UTC on day D "
  "(19:00-20:00 NY the evening before), so every setup starts at 20:00 NY or later.\n")
P(f"**Latest label** (last complete D1 bar {last.name:%Y-%m-%d}, used for the next trading day): **{last.regime} - {R.REGIME_NAMES[last.regime]}**, bias **{last.bias}** "
  f"(vol rank {last.vol_rank:.2f}, trend rank {last.trend_rank:.2f}, ATR20 {last.atr:.1f} = {last.atr_pct:.2%} of price, "
  f"close {last.c:.1f} vs SMA50 {last.sma50:.1f}).\n")

lab = feat.dropna(subset=["regime"])
share = pd.crosstab(lab.index.year, lab.regime, normalize="index")[list(R.REGIMES)]
P("## Share of days per regime\n\n| Year | TV | TC | RV | RC | bias up |\n|---|---|---|---|---|---|")
up = (lab.bias == "up").groupby(lab.index.year).mean()
for y, r in share.iterrows():
    P(f"| {y} | " + " | ".join(f"{v:.0%}" for v in r) + f" | {up[y]:.0%} |")

runs = (lab.regime != lab.regime.shift()).cumsum()
rl = lab.groupby(runs).agg(reg=("regime", "first"), n=("regime", "size"))
stay = (lab.regime == lab.regime.shift(-1)).groupby(lab.regime).mean()
P("\n## Persistence\n\n| Regime | avg run (days) | median run | same label next day |\n|---|---|---|---|")
for k in R.REGIMES:
    x = rl[rl.reg == k].n
    P(f"| {k} | {x.mean():.1f} | {x.median():.0f} | {stay[k]:.0%} |")

P("\n## What the next New York day looks like in each regime (May 2017 - Nov 2026)\n")
P("| Regime | days | range / ATR20 | trend days (body >= 60%) | direction repeats | close vs open in bias direction (ATR) | breaks PDH/PDL with bias | against bias |")
P("|---|---|---|---|---|---|---|---|")
for k in list(R.REGIMES) + ["all"]:
    x = ny if k == "all" else ny[ny.regime == k]
    se = x.ret_bias_atr.std() / np.sqrt(len(x))
    P(f"| {k} | {len(x)} | {x.rng_atr.mean():.2f} | {x.trend_day.mean():.0%} | {x.repeat.mean():.0%} | "
      f"{x.ret_bias_atr.mean():+.3f} (t {x.ret_bias_atr.mean()/se:+.1f}) | {x.brk_with.mean():.0%} | {x.brk_against.mean():.0%} |")

P("\n### Split by period (close vs open in bias direction, ATR units)\n\n| Regime | 2017-2023 | 2024-2026 |\n|---|---|---|")
for k in list(R.REGIMES) + ["all"]:
    x = ny if k == "all" else ny[ny.regime == k]
    a, b = x[x.index.year <= 2023].ret_bias_atr, x[x.index.year >= 2024].ret_bias_atr
    P(f"| {k} | {a.mean():+.3f} (n {len(a)}) | {b.mean():+.3f} (n {len(b)}) |")

txt = "\n".join(out) + "\n"
(C.REPORTS / "02_regimes.md").write_text(txt)
print(txt)
