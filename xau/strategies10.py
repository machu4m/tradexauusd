"""Ten strategies from online courses, turned into fixed rules (see reports/04_ten_strategies.md).

Where a course left a rule vague, one plain definition was fixed up front (no tuning):
  FVG   = 3-candle gap (bar j-2 high < bar j low for bullish), entry = limit at the gap's 50%
  CHOCH = a close beyond the extreme of the 6 bars before the sweep
  IFVG  = an opposite FVG that price then closes through
  sweep = trade beyond a level; stop = sweep extreme + 0.1 ATR
Every trade: target 2R, stop to entry at 1R, entries 20:00-15:00 NY, flat by 16:59 NY.
"""
from __future__ import annotations

import numpy as np

from .backtest import Market, htf_bars, sm_of, wilder_atr
from .setups import NAN, _df

T = 2.0
WIN = (sm_of(20), sm_of(15))


def tf(mk: Market, minutes: int) -> dict:
    b = htf_bars(mk, minutes)
    b["atr"] = wilder_atr(b["h"], b["l"], b["c"], 14)
    b["code"] = mk.code[b["start"]]
    nd = len(mk.days)
    b["ds"] = np.searchsorted(b["code"], np.arange(nd), "left")
    b["de"] = np.searchsorted(b["code"], np.arange(nd), "right")
    b["n"] = len(b["h"])
    return b


def ok_time(mk, a):
    return WIN[0] <= mk.sm[a] < WIN[1]


def row(mk, name, gid, s, kind, a, z, level, stop, hold=1):
    return (name, gid, int(s), kind, int(a), int(z), level, NAN, stop, NAN, T,
            mk.deadline(int(a), hold), bool(mk.bias[mk.code[a]] == s))


def mkt(mk, name, gid, s, a, stop, hold=1):
    return row(mk, name, gid, s, "mkt", a, a, NAN, stop, hold)


def limit_rows(mk, b, name, gid, s, j, mid, stop, valid):
    if j + 1 >= b["n"]:
        return None
    a = b["start"][j + 1]
    if not ok_time(mk, a):
        return None
    z = min(b["end"][min(j + valid, b["n"] - 1)], mk.day_last[mk.code[a]])
    return row(mk, name, gid, s, "limit", a, z, mid, stop)


def fvg_at(b, j, s):
    """FVG completed at bar j in direction s; returns its 50% level or None."""
    h, l = b["h"], b["l"]
    if s < 0 and h[j] < l[j - 2]:
        return (l[j - 2] + h[j]) / 2
    if s > 0 and l[j] > h[j - 2]:
        return (h[j - 2] + l[j]) / 2
    return None


def sweep_fvg(mk, b, name, gid, j0, j1, hi, lo, choch=False, valid=12, max_after=24):
    """Sweep of hi (-> short) or lo (-> long), then FVG (+CHOCH) in the reversal direction."""
    out = []
    h, l, c, atr = b["h"], b["l"], b["c"], b["atr"]
    for s, lvl in ((-1, hi), (1, lo)):
        sj = None
        for j in range(max(j0, 2), j1):
            if sj is None:
                if (h[j] > lvl) if s < 0 else (l[j] < lvl):
                    sj, ext = j, (h[j] if s < 0 else l[j])
                    k = max(j0, j - 6)
                    ref = l[k:j + 1].min() if s < 0 else h[k:j + 1].max()
                continue
            ext = max(ext, h[j]) if s < 0 else min(ext, l[j])
            if j - sj > max_after:
                break
            if j - 2 < sj:
                continue
            mid = fvg_at(b, j, s)
            if mid is None:
                continue
            if choch and not ((c[sj:j + 1].min() < ref) if s < 0 else (c[sj:j + 1].max() > ref)):
                continue
            r = limit_rows(mk, b, name, f"{gid}:{s}", s, j, mid, ext - s * 0.1 * atr[j], valid)
            if r:
                out.append(r)
            break
    return out


def swings(h, l, n):
    """Confirmed fractal swings: list of (bar, price, confirm_bar) for highs and lows."""
    H, L = [], []
    for i in range(n, len(h) - n):
        if h[i] == h[i - n:i + n + 1].max():
            H.append((i, h[i], i + n))
        if l[i] == l[i - n:i + n + 1].min():
            L.append((i, l[i], i + n))
    return H, L


# 1 ---------------------------------------------------------------------------------------
def s1_po3(mk):
    """4H PO3: accumulation = first hour of each 4H candle; sweep of it + CHOCH (as CIST) + M5 FVG."""
    b5, b4 = tf(mk, 5), htf_bars(mk, 240)
    rows = []
    for k in range(len(b4["start"])):
        a, e = b4["start"][k], b4["end"][k]
        acc = np.searchsorted(mk.ts, mk.ts[a] + np.timedelta64(60, "m"))
        if acc >= e:
            continue
        hi, lo = mk.h[a:acc].max(), mk.l[a:acc].min()
        j0, j1 = np.searchsorted(b5["start"], acc), np.searchsorted(b5["start"], e + 1)
        rows += sweep_fvg(mk, b5, "S1_PO3_sweep_FVG", f"S1:{k}", j0, j1, hi, lo, choch=True)
    return _df(rows)


# 2 ---------------------------------------------------------------------------------------
def s2_two_candle(mk):
    """4H candle A (body >50%), candle B closes inside A after taking one side -> trade the
    reversal during candle C from a 15M FVG inside B's range; stop beyond B."""
    b4, b15 = htf_bars(mk, 240), tf(mk, 15)
    o, h, l, c = b4["o"], b4["h"], b4["l"], b4["c"]
    rows = []
    for k in range(1, len(o) - 1):
        rA = h[k - 1] - l[k - 1]
        if rA <= 0 or abs(c[k - 1] - o[k - 1]) < 0.5 * rA or not (l[k - 1] < c[k] < h[k - 1]):
            continue
        up, dn = h[k] > h[k - 1], l[k] < l[k - 1]
        if up == dn:
            continue
        s = -1 if up else 1
        ext = h[k] if s < 0 else l[k]
        j0 = max(np.searchsorted(b15["start"], b4["start"][k + 1]), 2)
        j1 = np.searchsorted(b15["start"], b4["end"][k + 1] + 1)
        for j in range(j0, j1):
            mid = fvg_at(b15, j, s)
            if mid is None or not (l[k] <= mid <= h[k]):
                continue
            r = limit_rows(mk, b15, "S2_4H_two_candle_FVG", f"S2:{k}", s, j, mid, ext - s * 0.1 * b15["atr"][j], 8)
            if r:
                rows.append(r)
            break
    return _df(rows)


# 3 ---------------------------------------------------------------------------------------
def s3_volume_profile(mk, tv):
    """M5 impulse (6 bars, >=4 ATR, >=70% efficient). Tick-volume profile of the move; the
    lowest-volume level in its middle half = LVN. Pullback wicks through the LVN and closes
    back in the impulse direction -> enter next bar, stop beyond the rejection wick."""
    b = tf(mk, 5)
    o, h, l, c, atr = b["o"], b["h"], b["l"], b["c"], b["atr"]
    rows, j = [], 6
    while j < b["n"] - 2:
        a6 = j - 5
        top, bot = h[a6:j + 1].max(), l[a6:j + 1].min()
        mv = c[j] - o[a6]
        if not (atr[j] > 0 and abs(mv) >= 4 * atr[j] and abs(mv) >= 0.7 * (top - bot)):
            j += 1
            continue
        s = 1 if mv > 0 else -1
        m0, m1 = b["start"][a6], b["end"][j]
        bw = 0.25 * atr[j]
        mids = (mk.h[m0:m1 + 1] + mk.l[m0:m1 + 1]) / 2
        idx = ((mids - bot) // bw).astype(int)
        vol = np.bincount(idx, weights=tv[m0:m1 + 1], minlength=idx.max() + 1)
        cen = bot + (np.arange(len(vol)) + 0.5) * bw
        mid_band = (cen > bot + 0.25 * (top - bot)) & (cen < bot + 0.75 * (top - bot))
        if mid_band.any():
            lvn = cen[mid_band][np.argmin(vol[mid_band])]
            for q in range(j + 1, min(j + 37, b["n"] - 1)):
                if (l[q] < bot) if s > 0 else (h[q] > top):
                    break
                rej = (l[q] <= lvn < c[q] and c[q] > o[q]) if s > 0 else (h[q] >= lvn > c[q] and c[q] < o[q])
                if rej:
                    a = b["start"][q + 1]
                    if ok_time(mk, a):
                        stop = (l[q] if s > 0 else h[q]) - s * 0.1 * atr[q]
                        rows.append(mkt(mk, "S3_VolumeProfile_LVN", f"S3:{j}", s, a, stop))
                    break
        j += 6
    return _df(rows)


# 4 ---------------------------------------------------------------------------------------
def s4_trendline_retest(mk):
    """HTF trend = daily SMA50 bias AND last 4H close vs 4H EMA50. On M5, line through the last
    two lower highs (higher lows in uptrend); retest touch + trend-direction close below/above the
    line -> enter next bar; stop beyond the retest bar + 0.1 ATR. Max 2 per day."""
    b, b4 = tf(mk, 5), htf_bars(mk, 240)
    ema4 = np.asarray(__import__("pandas").Series(b4["c"]).ewm(span=50, adjust=False).mean())
    last4 = np.searchsorted(b4["end"], b["start"]) - 1
    o, h, l, c, atr = b["o"], b["h"], b["l"], b["c"], b["atr"]
    H, L = swings(h, l, 3)
    rows, per_day = [], {}
    for s, sw in ((-1, H), (1, L)):
        for t in range(1, len(sw)):
            (ia, pa, _), (ib, pb, cb) = sw[t - 1], sw[t]
            if (pb >= pa) if s < 0 else (pb <= pa):
                continue
            end = sw[t + 1][2] if t + 1 < len(sw) else b["n"] - 1
            for j in range(cb + 1, min(end, b["n"] - 1)):
                line = pa + (pb - pa) * (j - ia) / (ib - ia)
                k4 = last4[j]
                if k4 < 50 or mk.bias[b["code"][j]] != s or (b4["c"][k4] - ema4[k4]) * s <= 0:
                    continue
                if (c[j] - line) * -s > 0.1 * atr[j]:   # closed through the line: trend line broken
                    break
                touch = (h[j] >= line - 0.1 * atr[j]) if s < 0 else (l[j] <= line + 0.1 * atr[j])
                trend_bar = (c[j] < o[j] and c[j] < line) if s < 0 else (c[j] > o[j] and c[j] > line)
                if touch and trend_bar:
                    a = b["start"][j + 1]
                    dc = mk.code[a]
                    if ok_time(mk, a) and per_day.get(dc, 0) < 2:
                        stop = (max(h[j], line) if s < 0 else min(l[j], line)) - s * 0.1 * atr[j]
                        rows.append(mkt(mk, "S4_Trendline_retest", f"S4:{s}:{ib}", s, a, stop))
                        per_day[dc] = per_day.get(dc, 0) + 1
                    break
    return _df(rows)


# 5 ---------------------------------------------------------------------------------------
def s5_false_breakout(mk):
    """15M box = last 8 bars with range <= 1.5 ATR. A close outside the box (fake), then within
    4 bars a close through the opposite side -> trade that clean break; stop beyond the fake extreme."""
    b = tf(mk, 15)
    h, l, c, atr = b["h"], b["l"], b["c"], b["atr"]
    rows, j = [], 9
    while j < b["n"] - 6:
        bh, bl = h[j - 8:j].max(), l[j - 8:j].min()
        if not (atr[j - 1] > 0 and bh - bl <= 1.5 * atr[j - 1]):
            j += 1
            continue
        fake = 1 if c[j] > bh else (-1 if c[j] < bl else 0)
        if fake == 0:
            j += 1
            continue
        ext = h[j] if fake > 0 else l[j]
        for q in range(j + 1, j + 5):
            ext = max(ext, h[q]) if fake > 0 else min(ext, l[q])
            if (c[q] < bl) if fake > 0 else (c[q] > bh):
                s = -fake
                a = b["start"][q + 1]
                if ok_time(mk, a):
                    rows.append(mkt(mk, "S5_False_breakout_box", f"S5:{j}", s, a, ext + fake * 0.1 * atr[q]))
                break
        j += 5
    return _df(rows)


# 6 ---------------------------------------------------------------------------------------
def s6_ny_sd_ifvg(mk):
    """NY opening range 09:30-09:45 (M1). Tap of -2 SD (OR low - 2 x OR range) or +2 SD, then an
    IFVG (opposite M1 FVG closed through) -> enter next minute; stop beyond the tap extreme."""
    rows = []
    h, l, c = mk.h, mk.l, mk.c
    for dc in range(len(mk.days)):
        a, z, e = mk.idx_at(dc, sm_of(9, 30)), mk.idx_at(dc, sm_of(9, 45)), mk.idx_at(dc, sm_of(12))
        if min(a, z, e) < 0 or z - a < 10:
            continue
        H, L = h[a:z].max(), l[a:z].min()
        R = H - L
        if not R > 0.02 * mk.atr_d[dc]:
            continue
        for s, lvl in ((1, L - 2 * R), (-1, H + 2 * R)):
            tap, ext, fv = None, None, []
            for j in range(z, e):
                if tap is None:
                    if (l[j] <= lvl) if s > 0 else (h[j] >= lvl):
                        tap, ext = j, (l[j] if s > 0 else h[j])
                    continue
                ext = min(ext, l[j]) if s > 0 else max(ext, h[j])
                if j - 2 >= tap - 5:
                    if s > 0 and h[j] < l[j - 2]:
                        fv.append(l[j - 2])                 # bearish FVG top
                    if s < 0 and l[j] > h[j - 2]:
                        fv.append(h[j - 2])                 # bullish FVG bottom
                if fv and ((c[j] > max(fv)) if s > 0 else (c[j] < min(fv))):
                    k = j + 1
                    if k < e:
                        rows.append(mkt(mk, "S6_NY_SD_IFVG", f"S6:{dc}:{s}", s, k, ext - s * 0.1 * R))
                    break
                if j - tap > 60:
                    break
    return _df(rows)


# 7 ---------------------------------------------------------------------------------------
def s7_ny_hour_sweep(mk, choch=True):
    """High/low of the 08:00-09:00 NY 1H candle; 09:00-12:00 NY on M5: sweep -> FVG (+CHOCH) -> limit at 50%."""
    b = tf(mk, 5)
    name = "S7_NY_1H_sweep_FVG" + ("_CHOCH" if choch else "")
    rows = []
    for dc in range(len(mk.days)):
        a, z, e = mk.idx_at(dc, sm_of(8)), mk.idx_at(dc, sm_of(9)), mk.idx_at(dc, sm_of(12))
        if min(a, z, e) < 0:
            continue
        hi, lo = mk.h[a:z].max(), mk.l[a:z].min()
        j0, j1 = np.searchsorted(b["start"], z), np.searchsorted(b["start"], e)
        rows += sweep_fvg(mk, b, name, f"{name}:{dc}", j0, j1, hi, lo, choch=choch, max_after=18)
    return _df(rows)


# 8 ---------------------------------------------------------------------------------------
def s8_pivots(mk):
    """Classic pivots (P, R1, S1, R2, S2) from the previous NY day, week and month. On M15 a close
    through a level, then a retest that closes back on the break side -> trade the break; stop beyond
    the retest bar. One trade per level per day, max 3 a day."""
    import pandas as pd
    b = tf(mk, 15)
    d = pd.DataFrame({"h": mk.d_h, "l": mk.d_l, "c": mk.d_c}, index=mk.days)
    def piv(x):
        p = (x.h + x.l + x.c) / 3
        return np.c_[p, 2 * p - x.l, 2 * p - x.h, p + (x.h - x.l), p - (x.h - x.l)]
    lv = [piv(d.shift(1))]
    agg = {"h": "max", "l": "min", "c": "last"}
    wk = d.resample("W-SUN").agg(agg)                      # label = Sunday after the week
    lv.append(piv(wk.reindex(d.index, method="ffill")))     # last completed week
    mo = d.resample("MS").agg(agg).shift(1)                 # previous month
    lv.append(piv(mo.reindex(d.index, method="ffill")))
    levels = np.hstack(lv)
    h, l, c, atr = b["h"], b["l"], b["c"], b["atr"]
    rows = []
    for dc in range(1, len(mk.days)):
        js = [j for j in range(b["ds"][dc], b["de"][dc]) if j > 0]
        taken = 0
        for lvl in levels[dc]:
            if not np.isfinite(lvl) or taken >= 3:
                continue
            brk = 0
            for j in js:
                if brk == 0:
                    brk = 1 if c[j - 1] < lvl <= c[j] else (-1 if c[j - 1] > lvl >= c[j] else 0)
                    continue
                if (c[j] - lvl) * brk < 0:
                    brk = 0
                    continue
                if (l[j] <= lvl) if brk > 0 else (h[j] >= lvl):
                    if j + 1 < b["n"] and ok_time(mk, b["start"][j + 1]):
                        stop = (l[j] if brk > 0 else h[j]) - brk * 0.1 * atr[j]
                        rows.append(mkt(mk, "S8_Pivot_retest", f"S8:{dc}:{lvl:.3f}", brk, b["start"][j + 1], stop))
                        taken += 1
                    break
    return _df(rows)


# 9 ---------------------------------------------------------------------------------------
def s9_three_touch(mk):
    """4H trend line through 3 rising swing lows (middle one within 0.3 ATR of the line), or 3 falling
    highs. First 4H close through the line -> trade the break next bar; stop beyond the break bar;
    hold up to 3 days."""
    b = tf(mk, 240)
    o, h, l, c, atr = b["o"], b["h"], b["l"], b["c"], b["atr"]
    H, L = swings(h, l, 2)
    rows = []
    for s, sw in ((-1, L), (1, H)):                       # break of rising lows -> short
        for t in range(2, len(sw)):
            (i1, p1, _), (i2, p2, _), (i3, p3, c3) = sw[t - 2], sw[t - 1], sw[t]
            rising = p1 < p2 < p3 if s < 0 else p1 > p2 > p3
            if not rising:
                continue
            slope = (p3 - p1) / (i3 - i1)
            if abs(p1 + slope * (i2 - i1) - p2) > 0.3 * atr[i3]:
                continue
            for j in range(c3 + 1, min(c3 + 30, b["n"] - 1)):
                line = p1 + slope * (j - i1)
                if (c[j] < line) if s < 0 else (c[j] > line):
                    a = b["start"][j + 1]
                    if ok_time(mk, a):
                        stop = (h[j] if s < 0 else l[j]) - s * 0.1 * atr[j]
                        rows.append(mkt(mk, "S9_3touch_TL_break_4H", f"S9:{s}:{i3}", s, a, stop, hold=3))
                    break
    return _df(rows)


# 10 --------------------------------------------------------------------------------------
def s10_daily_range(mk):
    """Previous NY day high/low (skip if range < 0.7 daily ATR). On M15: first bearish close after
    trading into the top 10% of that range -> short; bottom 10% + bullish close -> long. Stop beyond
    the day's extreme + 0.1 ATR."""
    b = tf(mk, 15)
    o, h, l, c, atr = b["o"], b["h"], b["l"], b["c"], b["atr"]
    rows = []
    for dc in range(1, len(mk.days)):
        pdh, pdl = mk.d_h[dc - 1], mk.d_l[dc - 1]
        R = pdh - pdl
        if not R >= 0.7 * mk.atr_d[dc]:
            continue
        for s in (-1, 1):
            ext = -np.inf if s < 0 else np.inf
            for j in range(b["ds"][dc], b["de"][dc]):
                if not ok_time(mk, b["start"][j]):
                    continue
                ext = max(ext, h[j]) if s < 0 else min(ext, l[j])
                zone = (h[j] >= pdl + 0.9 * R and c[j] < o[j] and c[j] < pdh) if s < 0 else \
                       (l[j] <= pdh - 0.9 * R and c[j] > o[j] and c[j] > pdl)
                if zone and j + 1 < b["n"]:
                    stop = (max(ext, pdh) if s < 0 else min(ext, pdl)) - s * 0.1 * atr[j]
                    rows.append(mkt(mk, "S10_Daily_range_reversal", f"S10:{dc}:{s}", s, b["start"][j + 1], stop))
                    break
    return _df(rows)
