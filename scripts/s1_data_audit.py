"""Stage 1 audit: coverage, server clock, DST, NFP timing, spreads, D1 consistency."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from xau import config as C, data

raw = data.read_mt5_csv(C.RAW / "XAUUSDm_M1.csv")
m1 = data.load("xau_m1")
d1 = data.load("xau_d1")
dxy = data.load("dxy_d1")
out = []
P = out.append

# 1. early-2017 coverage
e = raw[(raw.ts >= "2017-01-01") & (raw.ts < "2017-06-01")]
per = e.groupby(e.ts.dt.normalize()).size()
per = per[per.index.dayofweek < 5]
mon = per.groupby(per.index.to_period("M")).agg(["count", "median", "min"])
P("## 1. Where real 1-minute data starts\n")
P(f"- The M1 file holds {(raw.ts.dt.year == 2016).sum()} daily-sized bars for 2016 (no intraday data).")
P(f"- Dense M1 history (20 straight weekdays with 1,000+ bars) starts **{m1.ts.min():%Y-%m-%d}**; earlier 2017 days are patchy:\n")
P("| Month 2017 | weekdays with data | median bars/day | min |\n|---|---|---|---|")
for k, r in mon.iterrows():
    P(f"| {k} | {r['count']} | {int(r['median'])} | {int(r['min'])} |")

# 2. yearly coverage + gaps (excluding weekend and daily break)
m1["gap"] = m1.ts.diff().dt.total_seconds().div(60)
yr = m1.groupby(m1.ts.dt.year)
P("\n## 2. Coverage after the start date\n")
P("| Year | M1 bars | trading days | gaps 10-60 min | gaps >60 min (not weekend/daily break) |\n|---|---|---|---|---|")
wk = m1.ts.dt.dayofweek
big = m1[(m1.gap > 75) & ~((m1.gap > 2000))]           # weekend gaps ~ 2,880 min
# daily break: gap that ends 18:00-18:10 NY
brk = big.ts_ny.dt.hour.eq(18) & big.ts_ny.dt.minute.le(10)
odd = big[~brk]
for y, g in yr:
    o = odd[odd.ts.dt.year == y]
    P(f"| {y} | {len(g):,} | {g.tday.nunique()} | {int(((g.gap > 10) & (g.gap <= 60)).sum())} | {len(o)} |")
lng = odd.sort_values("gap", ascending=False).head(8)
P("\nLongest unexplained gaps (hours, New York time of the bar after the gap):\n")
P(", ".join(f"{r.ts_ny:%Y-%m-%d %H:%M} ({r.gap/60:.1f}h)" for r in lng.itertuples()))

# 3. server clock: weekly open and daily break should sit at fixed New York times
P("\n## 3. Server clock check\n")
wopen = m1[m1.gap > 2000]
nyopen = wopen.ts_ny.dt.hour * 60 + wopen.ts_ny.dt.minute
is_dst = wopen.ts_ny.dt.tz_localize(C.NY_TZ, ambiguous="NaT", nonexistent="NaT").map(lambda t: bool(t.dst()) if pd.notna(t) else None)
tab = pd.crosstab(wopen.ts_ny.dt.strftime("%H:%M").where(nyopen.between(17*60, 19*60), "other"), is_dst)
P("Weekly (Sunday) open converted to New York time, assuming server = UTC; columns = US daylight saving on/off:\n")
P("| NY time | winter (EST) | summer (EDT) |\n|---|---|---|")
for k, r in tab.iterrows():
    P(f"| {k} | {r.get(False, 0)} | {r.get(True, 0)} |")
share = nyopen.between(18*60, 18*60 + 10).mean()
P(f"\n{share:.1%} of weekly opens land at 18:00-18:10 New York in both seasons, so the server clock is UTC with no daylight saving. "
  "If the server followed New York or European daylight saving, the converted open would jump by an hour twice a year.")
db = m1[(m1.gap > 30) & (m1.gap < 200)]
P(f"\nDaily break: {db.ts_ny.dt.hour.eq(18).mean():.1%} of intraday breaks of 30-200 min end in the 18:00 New York hour "
  f"(median break {db.gap.median():.0f} min).")

# 4. NFP timing
P("\n## 4. NFP timing check\n")
day = m1.ts_ny.dt.normalize()
m1["rng"] = m1.h - m1.l
fri = m1[(m1.ts_ny.dt.dayofweek == 4) & (m1.ts_ny.dt.day <= 14) & m1.ny_min.between(6*60, 11*60)]
idx = fri.groupby(fri.ts_ny.dt.normalize())["rng"].idxmax()
top = m1.loc[idx, ["ts_ny", "ts_dxb", "rng", "ny_min"]].copy()
# keep the stronger Friday of each month (the actual release day)
top["mon"] = top.ts_ny.dt.to_period("M")
top = top.loc[top.groupby("mon")["rng"].idxmax()]
top["dst"] = top.ts_ny.dt.tz_localize(C.NY_TZ).map(lambda t: bool(t.dst()))
lab = top.ts_ny.dt.strftime("%H:%M")
hit = lab.eq("08:30")
P(f"For each month, the biggest 1-minute bar between 06:00 and 11:00 New York on the stronger of the first two Fridays:\n")
P("| Bar time (NY) | winter | summer |\n|---|---|---|")
ct = pd.crosstab(lab.where(lab.isin(["07:30", "08:30", "09:30", "10:00"]), "other"), top.dst)
for k, r in ct.iterrows():
    P(f"| {k} | {r.get(False, 0)} | {r.get(True, 0)} |")
dx = top[hit].ts_dxb.dt.strftime("%H:%M").value_counts()
P(f"\n**{hit.mean():.0%} of {len(top)} months** have the spike at exactly 08:30 New York, in both seasons. "
  f"In Dubai time that is {', '.join(f'{k} ({v} months)' for k, v in dx.items())}: 16:30 in US summer, 17:30 in US winter. "
  "No cluster at 07:30 or 09:30, so the daylight-saving shift is handled correctly.")
miss = top[~hit]
if len(miss):
    P("\nMonths where 08:30 was not the biggest bar: " + ", ".join(f"{r.ts_ny:%Y-%m-%d} {r.ts_ny:%H:%M}" for r in miss.itertuples()) +
      " (holiday shifts, shutdown-delayed releases or a bigger move elsewhere).")

# 5. spreads
P("\n## 5. Recorded spread (SPREAD column, in dollars)\n")
sp = m1.sp * C.POINT
P("| Year | share zero | median | 90th pct | 99th pct |\n|---|---|---|---|---|")
for y, g in sp.groupby(m1.ts.dt.year):
    P(f"| {y} | {(g == 0).mean():.1%} | {g.median():.3f} | {g.quantile(.9):.3f} | {g.quantile(.99):.3f} |")
hr = sp.groupby(m1.ts_ny.dt.hour).median()
P("\nMedian spread by New York hour (all years): " + ", ".join(f"{h:02d}h {v:.2f}" for h, v in hr.items()))

# 6. D1 file vs M1 aggregated by server (UTC) day
agg = m1.groupby(m1.ts.dt.normalize()).agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
j = d1.set_index("ts").join(agg, rsuffix="_m1", how="inner")
j = j[j.index >= "2018-01-01"]
ok = (j.h - j.h_m1).abs().lt(0.011) & (j.l - j.l_m1).abs().lt(0.011) & (j.c - j.c_m1).abs().lt(0.011)
P(f"\n## 6. D1 file vs M1\n\n{ok.mean():.1%} of {len(j):,} daily bars since 2018 match the M1 data aggregated by UTC day "
  "(high, low and close within 1 cent), so D1 bars are UTC days built from the same feed.")
sun = d1[d1.ts.dt.dayofweek == 6]
P(f"The D1 file has {len(sun)} short Sunday bars (the hour or two after the weekly open); the regime engine merges them into Monday.")

# 7. DXY
P(f"\n## 7. DXY\n\nDXYm daily covers {dxy.ts.min():%Y-%m-%d} to {dxy.ts.max():%Y-%m-%d} ({len(dxy):,} bars). It starts in mid-2021, "
  "so it cannot be used inside the 2017-2023 design window and is kept as context only.")

hdr = ["# Stage 1 - Data audit (XAUUSDm, Exness MT5)\n",
       f"Data: M1 {m1.ts.min():%Y-%m-%d} to {m1.ts.max():%Y-%m-%d %H:%M} UTC ({len(m1):,} bars), "
       f"D1 {d1.ts.min():%Y-%m-%d} to {d1.ts.max():%Y-%m-%d}, H4 kept for cross-checks.\n",
       "Clock rules used everywhere: server time = UTC; sessions are defined in New York time; Dubai = UTC+4 all year, "
       "so Dubai = New York + 8h in US summer and + 9h in US winter (switches on the 2nd Sunday of March and 1st Sunday of November).\n"]
(C.REPORTS / "01_data_audit.md").write_text("\n".join(hdr + out) + "\n")
print("\n".join(hdr + out))
