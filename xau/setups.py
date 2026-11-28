"""Setup definitions -> candidate orders for backtest.simulate().

All rules are fixed in advance (no parameter search): target 2R, breakeven at 1R,
entries only between 20:00 and 15:00 New York, flat by 17:00 New York unless noted.
Every candidate carries `with_bias` (trade direction agrees with the 50-day SMA bias).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .backtest import Market, htf_bars, sm_of, wilder_atr

TARGET_R = 2.0
COLS = ["setup", "group", "side", "kind", "arm_idx", "expire_idx", "level", "cancel",
        "stop", "stop_dist", "target_r", "deadline_idx", "with_bias"]
NAN = np.nan


def _df(rows):
    return pd.DataFrame(rows, columns=COLS)


def _day_bar_ranges(mk: Market, b: dict):
    code = mk.code[b["start"]]
    nd = len(mk.days)
    return mk.sm[b["start"]], np.searchsorted(code, np.arange(nd), "left"), np.searchsorted(code, np.arange(nd), "right")


def wave3(mk: Market, minutes: int, name: str, k=3.0, rmin=0.382, rmax=0.786, buf=0.1,
          hold_days=1, max_wait=48, win=(sm_of(20), sm_of(15))):
    """Wave-3 proxy: ATR zigzag impulse (P0->P1), pullback 38.2-78.6% not breaking P0,
    stop order at P1, stop P2 -/+ 0.1 ATR, cancel if P2 breaks before the fill."""
    b = htf_bars(mk, minutes)
    h, l, c, start, end = b["h"], b["l"], b["c"], b["start"], b["end"]
    n = len(h)
    atr = wilder_atr(h, l, c, 14)
    piv, d, ext, ei = [], 1, h[0], 0
    for i in range(1, n):
        a = atr[i]
        if d == 1:
            if h[i] >= ext:
                ext, ei = h[i], i
            elif a == a and l[i] <= ext - k * a:
                piv.append((ei, ext, 1, i)); d, ext, ei = -1, l[i], i
        else:
            if l[i] <= ext:
                ext, ei = l[i], i
            elif a == a and h[i] >= ext + k * a:
                piv.append((ei, ext, -1, i)); d, ext, ei = 1, h[i], i
    rows = []
    for j in range(1, len(piv)):
        p1i, p1, s, ic = piv[j]
        p0 = piv[j - 1][1]
        w1 = (p1 - p0) * s
        if w1 <= 0 or ic >= n - 1:
            continue
        if s > 0:
            if ic > p1i and h[p1i + 1:ic + 1].max() >= p1:
                continue
            p2 = l[p1i + 1:ic + 1].min() if ic > p1i else l[ic]
        else:
            if ic > p1i and l[p1i + 1:ic + 1].min() <= p1:
                continue
            p2 = h[p1i + 1:ic + 1].max() if ic > p1i else h[ic]
        gid, i = f"{name}:{p1i}", ic
        while i < min(ic + max_wait, n - 1):
            retr = (p1 - p2) * s / w1
            if (p2 - p0) * s <= 0 or retr > rmax:
                break
            jn = i + 1
            if retr >= rmin:
                a0 = start[jn]
                if win[0] <= mk.sm[a0] < win[1]:
                    rows.append((name, gid, s, "stop", a0, end[jn], p1, p2, p2 - s * buf * atr[i], NAN,
                                 TARGET_R, mk.deadline(a0, hold_days), bool(mk.bias[mk.code[a0]] == s)))
            if (h[jn] >= p1) if s > 0 else (l[jn] <= p1):
                break
            p2 = min(p2, l[jn]) if s > 0 else max(p2, h[jn])
            i = jn
    return _df(rows)


def pdhl_break(mk: Market, name="PDHL_break", stop_atr=0.25, win=(sm_of(20), sm_of(11))):
    """Stop orders at the previous NY day high/low, live 20:00-11:00 NY, stop 0.25 x daily ATR."""
    rows = []
    for dc in range(1, len(mk.days)):
        a, z = mk.idx_at(dc, win[0]), mk.idx_at(dc, win[1])
        atr = mk.atr_d[dc]
        if a < 0 or not atr > 0:
            continue
        z = z - 1 if z > 0 else mk.day_last[dc]
        pre = slice(mk.day_first[dc], a)
        pdh, pdl, dl = mk.d_h[dc - 1], mk.d_l[dc - 1], mk.deadline(a)
        if mk.h[pre].max(initial=-np.inf) < pdh:
            rows.append((name, f"{name}:{dc}:L", 1, "stop", a, z, pdh, NAN, NAN, stop_atr * atr, TARGET_R, dl, bool(mk.bias[dc] == 1)))
        if mk.l[pre].min(initial=np.inf) > pdl:
            rows.append((name, f"{name}:{dc}:S", -1, "stop", a, z, pdl, NAN, NAN, stop_atr * atr, TARGET_R, dl, bool(mk.bias[dc] == -1)))
    return _df(rows)


def _sweep(mk, b, atr, dc, js, side, lvl, name, pad_atr, max_bars, last_entry_sm):
    """Price trades through `lvl`, then a bar closes back inside -> fade at next M1 open."""
    breach, ext = None, None
    for j in js:
        hj, lj, cj = b["h"][j], b["l"][j], b["c"][j]
        beyond = hj > lvl if side < 0 else lj < lvl
        if breach is None and beyond:
            breach, ext = j, (hj if side < 0 else lj)
        elif breach is not None:
            ext = max(ext, hj) if side < 0 else min(ext, lj)
        if breach is None:
            continue
        if (cj < lvl) if side < 0 else (cj > lvl):
            k = b["end"][j] + 1
            if k > mk.day_last[dc] or mk.sm[k] >= last_entry_sm:
                return None
            stop = ext - side * pad_atr * atr[j]
            return (name, f"{name}:{dc}:{side}", side, "mkt", k, k, NAN, NAN, stop, NAN, TARGET_R,
                    mk.deadline(k), bool(mk.bias[dc] == side))
        if j - breach >= max_bars:
            return None
    return None


def pdhl_sweep(mk: Market, name="PDHL_sweep", minutes=15, pad_atr=0.25, max_bars=8,
               win=(sm_of(20), sm_of(11))):
    """Sweep of PDH/PDL and M15 close back inside, stop beyond the sweep + 0.25 M15 ATR."""
    b = htf_bars(mk, minutes)
    atr = wilder_atr(b["h"], b["l"], b["c"], 14)
    bsm, ds, de = _day_bar_ranges(mk, b)
    rows = []
    for dc in range(1, len(mk.days)):
        js = [j for j in range(ds[dc], de[dc]) if win[0] <= bsm[j] < win[1]]
        if not js:
            continue
        pre = slice(mk.day_first[dc], b["start"][js[0]])
        pdh, pdl = mk.d_h[dc - 1], mk.d_l[dc - 1]
        if mk.h[pre].max(initial=-np.inf) < pdh:
            r = _sweep(mk, b, atr, dc, js, -1, pdh, name, pad_atr, max_bars, win[1]); rows += [r] if r else []
        if mk.l[pre].min(initial=np.inf) > pdl:
            r = _sweep(mk, b, atr, dc, js, 1, pdl, name, pad_atr, max_bars, win[1]); rows += [r] if r else []
    return _df(rows)


def _asia(mk: Market, dc: int):
    a, z = mk.idx_at(dc, sm_of(20)), mk.idx_at(dc, sm_of(0))
    if a < 0 or z <= a:
        return None
    return mk.h[a:z].max(), mk.l[a:z].min()


def asia_break(mk: Market, name="Asia_break", minutes=5, win=(sm_of(2), sm_of(5)), min_r=0.05, max_r=0.5):
    """London killzone: first M5 close beyond the Asia range (20:00-00:00 NY), stop at Asia midpoint."""
    b = htf_bars(mk, minutes)
    bsm, ds, de = _day_bar_ranges(mk, b)
    rows = []
    for dc in range(len(mk.days)):
        rng, atr = _asia(mk, dc), mk.atr_d[dc]
        if rng is None or not atr > 0:
            continue
        ah, al = rng
        mid = (ah + al) / 2
        for j in range(ds[dc], de[dc]):
            if not win[0] <= bsm[j] < win[1]:
                continue
            cj = b["c"][j]
            s = 1 if cj > ah else (-1 if cj < al else 0)
            if s == 0:
                continue
            k = b["end"][j] + 1
            risk = (cj - mid) * s
            if k <= mk.day_last[dc] and min_r * atr <= risk <= max_r * atr:
                rows.append((name, f"{name}:{dc}", s, "mkt", k, k, NAN, NAN, mid, NAN, TARGET_R,
                             mk.deadline(k), bool(mk.bias[dc] == s)))
            break
    return _df(rows)


def asia_sweep(mk: Market, name="Asia_sweep", minutes=15, pad_atr=0.25, max_bars=8,
               win=(sm_of(2), sm_of(5)), last_entry=sm_of(7)):
    """London killzone sweep of the Asia high/low and M15 close back inside."""
    b = htf_bars(mk, minutes)
    atr = wilder_atr(b["h"], b["l"], b["c"], 14)
    bsm, ds, de = _day_bar_ranges(mk, b)
    rows = []
    for dc in range(len(mk.days)):
        rng = _asia(mk, dc)
        if rng is None:
            continue
        ah, al = rng
        js = [j for j in range(ds[dc], de[dc]) if win[0] <= bsm[j] < last_entry]
        if not js:
            continue
        pre = slice(mk.idx_at(dc, sm_of(0)), b["start"][js[0]])
        if mk.h[pre].max(initial=-np.inf) < ah:
            r = _sweep(mk, b, atr, dc, js, -1, ah, name, pad_atr, max_bars, last_entry); rows += [r] if r else []
        if mk.l[pre].min(initial=np.inf) > al:
            r = _sweep(mk, b, atr, dc, js, 1, al, name, pad_atr, max_bars, last_entry); rows += [r] if r else []
    return _df(rows)


def momentum(mk: Market, name="Mom_10to15", stop_atr=0.25):
    """At 10:00 NY trade in the direction of the move since the 18:00 open; exit by 15:00 NY."""
    rows = []
    for dc in range(len(mk.days)):
        k, atr = mk.idx_at(dc, sm_of(10)), mk.atr_d[dc]
        if k < 0 or mk.sm[k] > sm_of(10, 5) or not atr > 0:
            continue
        s = int(np.sign(mk.o[k] - mk.d_o[dc]))
        if s:
            rows.append((name, f"{name}:{dc}", s, "mkt", k, k, NAN, NAN, NAN, stop_atr * atr, TARGET_R,
                         mk.deadline(k, sm_end=sm_of(15)), bool(mk.bias[dc] == s)))
    return _df(rows)


def friday_reversal(mk: Market, name="Fri_after_down_Thu", stop_atr=0.5):
    """Long Friday from 20:00 NY Thursday when Thursday's NY day closed down."""
    rows = []
    for dc in range(1, len(mk.days)):
        if mk.days[dc].dayofweek != 4 or mk.days[dc - 1].dayofweek != 3:
            continue
        k, atr = mk.idx_at(dc, sm_of(20)), mk.atr_d[dc]
        if k >= 0 and atr > 0 and mk.d_c[dc - 1] < mk.d_o[dc - 1]:
            rows.append((name, f"{name}:{dc}", 1, "mkt", k, k, NAN, NAN, NAN, stop_atr * atr, TARGET_R,
                         mk.deadline(k), bool(mk.bias[dc] == 1)))
    return _df(rows)


def bias_day(mk: Market, name="Bias_day", stop_atr=0.5):
    """Baseline: trade the 50-day SMA bias from 20:00 NY, flat by 17:00 NY."""
    rows = []
    for dc in range(len(mk.days)):
        k, atr, s = mk.idx_at(dc, sm_of(20)), mk.atr_d[dc], int(mk.bias[dc])
        if k >= 0 and atr > 0 and s:
            rows.append((name, f"{name}:{dc}", s, "mkt", k, k, NAN, NAN, NAN, stop_atr * atr, TARGET_R,
                         mk.deadline(k), True))
    return _df(rows)


def all_candidates(mk: Market) -> pd.DataFrame:
    parts = [
        wave3(mk, 15, "W3_M15", hold_days=1),
        wave3(mk, 60, "W3_H1", hold_days=3, max_wait=24),
        pdhl_break(mk), pdhl_sweep(mk), asia_break(mk), asia_sweep(mk),
        momentum(mk), friday_reversal(mk), bias_day(mk),
    ]
    return pd.concat(parts, ignore_index=True)
