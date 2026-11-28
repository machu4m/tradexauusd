"""M1 trade simulator.

Conventions (all conservative):
- Prices are MT5 bid bars. Cost per trade = spread recorded on the entry bar + $0.10,
  charged once per round trip and expressed in R.  Stress runs multiply that cost.
- Market entries fill at the open of the next M1 bar after the signal bar closes.
- Stop entries fill at the level (or at the bar open if price gapped through it).
- If stop and target (or stop and the breakeven trigger) are inside the same M1 bar,
  the stop is assumed first.  A gap through a stop fills at the bar open.
- Breakeven: once price reaches +1R, the stop moves to entry from the next bar on.
- Time exit at the close of the deadline bar (default: last bar before 17:00 NY).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

BE_AT_R = 1.0


class Market:
    """M1 arrays plus New York trading-day bookkeeping."""

    def __init__(self, m1: pd.DataFrame, day_regime: pd.DataFrame):
        m1 = m1.reset_index(drop=True)
        self.o, self.h, self.l, self.c = (m1[k].to_numpy() for k in "ohlc")
        self.sp = m1["sp"].to_numpy() * C.POINT
        self.ts = m1["ts"].to_numpy()
        self.ts_ny = m1["ts_ny"].to_numpy()
        self.ny_min = m1["ny_min"].to_numpy().astype(np.int64)
        self.sm = (self.ny_min - C.NY_DAY_ROLL_HOUR * 60) % 1440      # minutes since 17:00 NY
        codes, days = pd.factorize(m1["tday"], sort=True)
        self.code = codes
        self.days = pd.DatetimeIndex(days)
        nd = len(days)
        self.day_first = np.searchsorted(codes, np.arange(nd), "left")
        self.day_last = np.searchsorted(codes, np.arange(nd), "right") - 1
        monday = self.days - pd.to_timedelta(self.days.dayofweek, unit="D")
        wk = pd.factorize(monday)[0]
        self.week_last = pd.Series(np.arange(nd)).groupby(wk).transform("max").to_numpy()
        reg = day_regime.reindex(self.days)
        self.regime = reg["regime"].to_numpy(dtype=object)
        self.bias = np.where(reg["bias"].to_numpy(dtype=object) == "up", 1, -1)
        self.bias[reg["bias"].isna().to_numpy()] = 0
        self.atr_d = reg["atr"].to_numpy(dtype=float)
        self.d_o = self.o[self.day_first]
        self.d_c = self.c[self.day_last]
        self.d_h = np.maximum.reduceat(self.h, self.day_first)
        self.d_l = np.minimum.reduceat(self.l, self.day_first)
        self.blocked = np.zeros(len(self.o), dtype=bool)

    # --- time helpers -------------------------------------------------------------
    def idx_at(self, day_code: int, sm_minute: int) -> int:
        """First M1 index of a trading day at/after a session minute (-1 if none)."""
        a, b = self.day_first[day_code], self.day_last[day_code]
        k = a + np.searchsorted(self.sm[a:b + 1], sm_minute, "left")
        return int(k) if k <= b else -1

    def deadline(self, idx: int, days: int = 1, sm_end: int | None = None) -> int:
        """Last M1 index the trade may be held to (never across a weekend)."""
        cd = self.code[idx]
        end = min(cd + days - 1, self.week_last[cd])
        if sm_end is not None and end == cd:
            k = self.idx_at(cd, sm_end)
            return (k - 1) if k > idx else int(self.day_last[cd])
        return int(self.day_last[end])


def sm_of(hh: int, mm: int = 0) -> int:
    """Session minute (minutes since 17:00 NY) for a New York clock time."""
    return (hh * 60 + mm - C.NY_DAY_ROLL_HOUR * 60) % 1440


def htf_bars(mk: Market, minutes: int) -> dict:
    """Aggregate M1 into UTC-aligned bars; start/end are M1 index ranges."""
    key = mk.ts.astype("datetime64[m]").astype(np.int64) // minutes
    start = np.r_[0, np.flatnonzero(np.diff(key)) + 1]
    end = np.r_[start[1:] - 1, len(key) - 1]
    return {"start": start, "end": end, "o": mk.o[start], "c": mk.c[end],
            "h": np.maximum.reduceat(mk.h, start), "l": np.minimum.reduceat(mk.l, start)}


def wilder_atr(h, l, c, n=14):
    pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    return pd.Series(tr).ewm(alpha=1 / n, adjust=False, min_periods=n).mean().to_numpy()


def _first(mask: np.ndarray) -> int:
    if mask.size == 0:
        return -1
    i = int(mask.argmax())
    return i if mask[i] else -1


def simulate(mk: Market, cand: pd.DataFrame) -> pd.DataFrame:
    """Run candidate orders through M1 data. One fill per `group` (first one wins)."""
    o, h, l, c, sp = mk.o, mk.h, mk.l, mk.c, mk.sp
    cand = cand.sort_values(["group", "arm_idx"]).reset_index(drop=True)
    rows, done = [], set()
    for r in cand.itertuples(index=False):
        if r.group in done:
            continue
        s, i0, i1 = r.side, r.arm_idx, r.expire_idx
        if r.kind == "stop":
            hh, ll = h[i0:i1 + 1], l[i0:i1 + 1]
            f = _first(hh >= r.level) if s > 0 else _first(ll <= r.level)
            if f < 0:
                continue
            if not np.isnan(r.cancel):
                x = _first(ll < r.cancel) if s > 0 else _first(hh > r.cancel)
                if 0 <= x < f:
                    continue
            k = i0 + f
            entry = max(r.level, o[k]) if s > 0 else min(r.level, o[k])
        elif r.kind == "limit":                                   # buy below / sell above market
            hh, ll = h[i0:i1 + 1], l[i0:i1 + 1]
            f = _first(ll <= r.level) if s > 0 else _first(hh >= r.level)
            if f < 0:
                continue
            k = i0 + f
            entry = min(r.level, o[k]) if s > 0 else max(r.level, o[k])
        else:
            k = i0
            entry = o[k]
        if mk.blocked[k]:
            done.add(r.group)
            continue
        stop = r.stop if not np.isnan(r.stop) else entry - s * r.stop_dist
        risk = (entry - stop) * s
        if not risk > 0:
            continue
        done.add(r.group)
        tgt, be = entry + s * r.target_r * risk, entry + s * BE_AT_R * risk
        j1 = max(r.deadline_idx, k)
        hh, ll = h[k:j1 + 1], l[k:j1 + 1]
        if s > 0:
            st, tg, bt = _first(ll <= stop), _first(hh >= tgt), _first(hh >= be)
        else:
            st, tg, bt = _first(hh >= stop), _first(ll <= tgt), _first(ll <= be)
        if st >= 0 and (bt < 0 or st <= bt):                      # original stop first
            e = k + st
            ex = min(stop, o[e]) if s > 0 else max(stop, o[e])
            out = "stop"
        elif bt >= 0 and tg == bt:                                # target inside trigger bar
            e, ex, out = k + tg, tgt, "target"
        elif bt >= 0:
            seg = ll[bt + 1:] <= entry if s > 0 else hh[bt + 1:] >= entry
            b2 = _first(seg)
            b2 = bt + 1 + b2 if b2 >= 0 else -1
            if b2 >= 0 and (tg < 0 or b2 <= tg):
                e = k + b2
                ex = min(entry, o[e]) if s > 0 else max(entry, o[e])
                out = "breakeven"
            elif tg >= 0:
                e, ex, out = k + tg, tgt, "target"
            else:
                e, ex, out = j1, c[j1], "time"
        elif tg >= 0:                                             # breakeven disabled: target before stop
            e, ex, out = k + tg, tgt, "target"
        else:
            e, ex, out = j1, c[j1], "time"
        gross = (ex - entry) * s / risk
        cost = (sp[k] + C.EXTRA_COST_USD) / risk
        rows.append((r.setup, r.group, s, k, e, entry, stop, ex, risk, gross, cost, out, r.with_bias))
    t = pd.DataFrame(rows, columns=["setup", "group", "side", "entry_idx", "exit_idx", "entry", "stop",
                                    "exit", "risk", "gross_r", "cost_r", "outcome", "with_bias"])
    t["entry_ts"] = mk.ts[t.entry_idx]
    t["entry_ny"] = mk.ts_ny[t.entry_idx]
    t["exit_ny"] = mk.ts_ny[t.exit_idx]
    dc = mk.code[t.entry_idx]
    t["tday"] = mk.days[dc]
    t["regime"] = mk.regime[dc]
    for m in C.COST_STRESS:
        t[f"r_{m:g}x"] = t.gross_r - m * t.cost_r
    return t


def block_news(mk: Market) -> int:
    """News stand-in (no calendar): block entries 10 min either side of first-Friday 08:30 NY and of
    any 08:30 / 10:00 / 14:00 NY minute whose range is >= 4x the median of the previous hour."""
    rng = pd.Series(mk.h - mk.l)
    base = rng.rolling(60).median().shift(1).to_numpy()
    ny = pd.DatetimeIndex(mk.ts_ny)
    rel = np.isin(mk.ny_min, [8 * 60 + 30, 10 * 60, 14 * 60])
    nfp = (mk.ny_min == 8 * 60 + 30) & (ny.dayofweek == 4) & (ny.day <= 7)
    ev = np.flatnonzero((rel & (rng.to_numpy() >= 4 * base)) | nfp)
    tsm = mk.ts.astype("datetime64[m]").astype(np.int64)
    blk = np.zeros(len(mk.o) + 1, dtype=np.int32)
    np.add.at(blk, np.searchsorted(tsm, tsm[ev] - 10), 1)
    np.add.at(blk, np.searchsorted(tsm, tsm[ev] + 11), -1)
    mk.blocked = np.cumsum(blk)[:-1] > 0
    return len(ev)
