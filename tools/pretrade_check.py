#!/usr/bin/env python3
"""XAUUSD pre-trade checker: GO / NO-GO plus lot size, from an MT5 D1 export.

Examples
  python tools/pretrade_check.py --d1 XAUUSDm_Daily.csv --regime-only
  python tools/pretrade_check.py --d1 XAUUSDm_Daily.csv --setup W3_M15 --side short \
      --entry 3520.5 --stop 3528.0 --spread 0.22 --equity 10000 --news "2026-12-04 17:30"

Times are Dubai time (UTC+4). The broker server clock (Exness) is UTC.
Every rule below is hard-coded on purpose: change them only after re-running the tests.
"""
from __future__ import annotations

import argparse
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from xau import regime as R  # noqa: E402
from xau.data import read_mt5_csv  # noqa: E402

DXB, NY = ZoneInfo("Asia/Dubai"), ZoneInfo("America/New_York")

# ---- Playbook (from reports/03_setups_by_regime.md; grade A = full risk, B = half) -------------
PLAYBOOK = {
    "TV": {"W3_M15": ("A", "with_bias"), "Asia_break": ("B", "with_bias")},
    "TC": {"Asia_break": ("A", "with_bias"), "W3_M15": ("B", "with_bias"),
           "PDHL_break": ("B", "with_bias"), "Bias_day": ("B", "with_bias")},
    "RV": {"W3_M15": ("B", "all")},
    "RC": {},
}
SETUP_NAMES = {"W3_M15": "Wave-3 pullback (M15)", "Asia_break": "Asia-range breakout, London KZ (M5 close)",
               "PDHL_break": "PDH/PDL breakout stop order", "Bias_day": "SMA50-bias day trade"}
# entry windows in New York time (start, end) as (hour, minute); end exclusive
WINDOWS = {"W3_M15": ((20, 0), (15, 0)), "Asia_break": ((2, 0), (5, 5)),
           "PDHL_break": ((20, 0), (11, 0)), "Bias_day": ((20, 0), (20, 15))}

# ---- Hard risk rules ------------------------------------------------------------------------
RISK_PCT = {"A": 0.50, "B": 0.25}     # % of equity per trade
MAX_TRADES_PER_DAY = 2
DAY_STOP_R = -2.0                      # stop trading for the day at -2R
MAX_LOSSES_IN_ROW = 3                  # ... or after 3 losses in a row
WEEK_STOP_R = -4.0                     # stop for the week at -4R
MAX_COST_SHARE = 0.20                  # (spread + slippage) must be <= 20% of the stop distance
SLIPPAGE = 0.10                        # $ added to the spread
NEWS_BUFFER_MIN = 10                   # no entries 10 min either side of high-impact news
TARGET_R, BE_R = 2.0, 1.0
FLAT_BY_NY = (16, 59)                  # every trade closed before the 17:00 NY daily break


def to_ny(t_dxb: datetime) -> datetime:
    return t_dxb.astimezone(NY)


def in_window(ny: datetime, win) -> bool:
    m = ny.hour * 60 + ny.minute
    a, b = win[0][0] * 60 + win[0][1], win[1][0] * 60 + win[1][1]
    return a <= m < b if a < b else (m >= a or m < b)


def regime_now(d1_path: str, now_dxb: datetime) -> pd.Series:
    d1 = read_mt5_csv(d1_path)
    today_utc = now_dxb.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
    last_complete = pd.Timestamp(today_utc.date()) - pd.Timedelta(days=1)   # today's bar is unfinished
    feat = R.features(R.merge_sundays(d1, last_complete)).dropna(subset=["regime"])
    if feat.empty:
        sys.exit("Not enough D1 history: export at least 320 daily bars.")
    return feat.iloc[-1]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--d1", required=True, help="MT5 D1 export (tab separated) for XAUUSDm")
    ap.add_argument("--regime-only", action="store_true")
    ap.add_argument("--setup", choices=sorted(SETUP_NAMES))
    ap.add_argument("--side", choices=["long", "short"])
    ap.add_argument("--entry", type=float)
    ap.add_argument("--stop", type=float)
    ap.add_argument("--spread", type=float, default=0.20, help="current spread in $ (0.20 = 20 cents)")
    ap.add_argument("--equity", type=float, default=10000)
    ap.add_argument("--contract", type=float, default=100, help="oz per 1.00 lot (Exness XAUUSDm: 100)")
    ap.add_argument("--trades-today", type=int, default=0)
    ap.add_argument("--day-r", type=float, default=0.0, help="today's closed result in R")
    ap.add_argument("--week-r", type=float, default=0.0, help="this week's closed result in R")
    ap.add_argument("--losses-in-row", type=int, default=0)
    ap.add_argument("--news", action="append", default=[], help='Dubai time of a high-impact release, "YYYY-MM-DD HH:MM"')
    ap.add_argument("--now", help='Dubai time, "YYYY-MM-DD HH:MM" (default: now)')
    a = ap.parse_args(argv)

    now = datetime.strptime(a.now, "%Y-%m-%d %H:%M").replace(tzinfo=DXB) if a.now else datetime.now(DXB)
    ny = to_ny(now)
    r = regime_now(a.d1, now)
    reg, bias = r["regime"], r["bias"]
    allowed = PLAYBOOK[reg]
    print(f"Dubai {now:%a %d %b %H:%M} | New York {ny:%H:%M} ({'EDT' if ny.dst() else 'EST'})")
    print(f"Regime {reg} ({R.REGIME_NAMES[reg]}), bias {bias.upper()} | vol rank {r.vol_rank:.2f}, "
          f"trend rank {r.trend_rank:.2f}, ATR20 {r.atr:.1f} ({r.atr_pct:.2%}), from D1 close {r.name:%Y-%m-%d}")
    if not allowed:
        print("Allowed today: nothing (NO EDGE in this regime). Stand aside.")
    for s, (g, sc) in allowed.items():
        side = f"{bias.upper()} only" if sc == "with_bias" else "both directions"
        print(f"  {g}  {SETUP_NAMES[s]}: {side}, risk {RISK_PCT[g]:.2f}%")
    if a.regime_only:
        return 0
    if None in (a.setup, a.side, a.entry, a.stop):
        ap.error("--setup, --side, --entry and --stop are required unless --regime-only")

    side = 1 if a.side == "long" else -1
    checks = []
    ok = lambda cond, msg: checks.append((bool(cond), msg))
    g, sc = allowed.get(a.setup, (None, None))
    ok(g is not None, f"{a.setup} has an edge in {reg}" if g else f"{a.setup} has NO EDGE in {reg}")
    if g and sc == "with_bias":
        ok((side > 0) == (bias == "up"), f"direction must follow the {bias} bias")
    (h1, m1), (h2, m2) = WINDOWS[a.setup]
    ok(in_window(ny, WINDOWS[a.setup]), f"entry window {h1:02d}:{m1:02d}-{h2:02d}:{m2:02d} New York")
    ok(ny.weekday() < 5 or (ny.weekday() == 6 and ny.hour >= 20), "market day")
    risk = (a.entry - a.stop) * side
    ok(risk > 0, "stop on the correct side of entry")
    cost = a.spread + SLIPPAGE
    if risk > 0:
        ok(cost / risk <= MAX_COST_SHARE, f"cost ${cost:.2f} = {cost / risk:.0%} of stop (max {MAX_COST_SHARE:.0%})")
    for n in a.news:
        t = datetime.strptime(n, "%Y-%m-%d %H:%M").replace(tzinfo=DXB)
        ok(abs((now - t).total_seconds()) > NEWS_BUFFER_MIN * 60, f"clear of news at {n} (+/-{NEWS_BUFFER_MIN} min)")
    ok(a.trades_today < MAX_TRADES_PER_DAY, f"trades today {a.trades_today} < {MAX_TRADES_PER_DAY}")
    ok(a.day_r > DAY_STOP_R, f"day result {a.day_r:+.1f}R above {DAY_STOP_R}R")
    ok(a.losses_in_row < MAX_LOSSES_IN_ROW, f"losses in a row {a.losses_in_row} < {MAX_LOSSES_IN_ROW}")
    ok(a.week_r > WEEK_STOP_R, f"week result {a.week_r:+.1f}R above {WEEK_STOP_R}R")

    lots = 0.0
    if g and risk > 0:
        risk_usd = a.equity * RISK_PCT[g] / 100
        lots = math.floor(risk_usd / (risk * a.contract) / 0.01) * 0.01
        ok(lots >= 0.01, f"lot size {lots:.2f} (min 0.01) for ${risk_usd:.0f} risk")
    go = all(c for c, _ in checks)
    print("\n" + ("GO" if go else "NO-GO"))
    for c, msg in checks:
        print(f"  [{'ok' if c else 'XX'}] {msg}")
    if go:
        tgt, be = a.entry + side * TARGET_R * risk, a.entry + side * BE_R * risk
        flat = ny.replace(hour=FLAT_BY_NY[0], minute=FLAT_BY_NY[1])
        if (ny.hour, ny.minute) >= (17, 0):
            flat += timedelta(days=1)
        print(f"\n  {a.side.upper()} {lots:.2f} lots | entry {a.entry:.2f} | stop {a.stop:.2f} | "
              f"target {tgt:.2f} (2R) | move stop to entry at {be:.2f} (1R)")
        print(f"  risk ${lots * risk * a.contract:.0f} | close by {flat.astimezone(DXB):%H:%M} Dubai if still open")
    return 0 if go else 1


if __name__ == "__main__":
    sys.exit(main())
