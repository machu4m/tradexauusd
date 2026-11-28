"""Senior-trader setting variations for the course strategies (see scripts/s8_grid.py)."""
from __future__ import annotations

import numpy as np

from .backtest import htf_bars, sm_of
from .setups import _df
from .strategies10 import ok_time, row, mkt, tf, swings
from . import strategies10 as S


def last_swings(b, n=3):
    """Price of the most recent *confirmed* swing high / low as of each bar."""
    H, L = swings(b["h"], b["l"], n)
    sh, sl = np.full(b["n"], np.nan), np.full(b["n"], np.nan)
    for arr, out in ((H, sh), (L, sl)):
        for i, p, cf in arr:
            if cf < b["n"]:
                out[cf] = p
    import pandas as pd
    return pd.Series(sh).ffill().to_numpy(), pd.Series(sl).ffill().to_numpy()


def sweep_fvg_p(mk, b, name, gid, j0, j1, hi, lo, p, sw=None, max_after=24):
    """Sweep -> FVG with settings p: gap (min gap in ATR), entry (edge/mid/mkt), disp (max bars
    from sweep to FVG), choch (none/bar6/swing), pad (stop beyond sweep extreme, ATR)."""
    out = []
    h, l, c, atr = b["h"], b["l"], b["c"], b["atr"]
    for s, lvl in ((-1, hi), (1, lo)):
        sj = None
        for j in range(max(j0, 2), j1):
            if sj is None:
                if (h[j] > lvl) if s < 0 else (l[j] < lvl):
                    sj, ext = j, (h[j] if s < 0 else l[j])
                    if p["choch"] == "swing" and sw is not None:
                        ref = sw[1][j] if s < 0 else sw[0][j]
                    else:
                        k = max(j0, j - 6)
                        ref = l[k:j + 1].min() if s < 0 else h[k:j + 1].max()
                continue
            ext = max(ext, h[j]) if s < 0 else min(ext, l[j])
            if j - sj > min(max_after, p["disp"]):
                break
            if j - 2 < sj:
                continue
            if s < 0:
                top, bot = l[j - 2], h[j]
            else:
                top, bot = l[j], h[j - 2]
            if not top - bot > max(p["gap"] * atr[j], 0):
                continue
            if p["choch"] != "none" and not (ref == ref and ((c[sj:j + 1].min() < ref) if s < 0 else (c[sj:j + 1].max() > ref))):
                continue
            stop = ext - s * p["pad"] * atr[j]
            g = f"{gid}:{s}"
            if p["entry"] == "mkt":
                if j + 1 < b["n"] and ok_time(mk, b["start"][j + 1]):
                    out.append(mkt(mk, name, g, s, b["start"][j + 1], stop))
            else:
                lvl_e = (top + bot) / 2 if p["entry"] == "mid" else (bot if s < 0 else top)
                r = S.limit_rows(mk, b, name, g, s, j, lvl_e, stop, 12)
                if r:
                    out.append(r)
            break
    return out


def g1_po3(mk, p, cache):
    b5 = cache.setdefault("b5", tf(mk, 5))
    sw = cache.setdefault("sw5", last_swings(b5))
    b4 = cache.setdefault("b4", htf_bars(mk, 240))
    rows = []
    for k in range(len(b4["start"])):
        a, e = b4["start"][k], b4["end"][k]
        acc = np.searchsorted(mk.ts, mk.ts[a] + np.timedelta64(60, "m"))
        if acc >= e:
            continue
        j0, j1 = np.searchsorted(b5["start"], acc), np.searchsorted(b5["start"], e + 1)
        rows += sweep_fvg_p(mk, b5, "S1", f"S1:{k}", j0, j1, mk.h[a:acc].max(), mk.l[a:acc].min(), p, sw)
    return _df(rows)


def g7_ny_hour(mk, p, cache):
    b5 = cache.setdefault("b5", tf(mk, 5))
    sw = cache.setdefault("sw5", last_swings(b5))
    rows = []
    for dc in range(len(mk.days)):
        a, z, e = mk.idx_at(dc, sm_of(8)), mk.idx_at(dc, sm_of(9)), mk.idx_at(dc, sm_of(12))
        if min(a, z, e) < 0:
            continue
        j0, j1 = np.searchsorted(b5["start"], z), np.searchsorted(b5["start"], e)
        rows += sweep_fvg_p(mk, b5, "S7", f"S7:{dc}", j0, j1, mk.h[a:z].max(), mk.l[a:z].min(), p, sw, max_after=18)
    return _df(rows)


def g2_two_candle(mk, p, cache):
    b4 = cache.setdefault("b4", htf_bars(mk, 240))
    b15 = cache.setdefault("b15", tf(mk, 15))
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
            top, bot = (b15["l"][j - 2], b15["h"][j]) if s < 0 else (b15["l"][j], b15["h"][j - 2])
            if not top - bot > max(p["gap"] * b15["atr"][j], 0):
                continue
            mid = (top + bot) / 2
            if not l[k] <= mid <= h[k]:
                continue
            stop = ext - s * p["pad"] * b15["atr"][j]
            if p["entry"] == "mkt":
                if j + 1 < b15["n"] and ok_time(mk, b15["start"][j + 1]):
                    rows.append(mkt(mk, "S2", f"S2:{k}", s, b15["start"][j + 1], stop))
            else:
                e = mid if p["entry"] == "mid" else (bot if s < 0 else top)
                r = S.limit_rows(mk, b15, "S2", f"S2:{k}", s, j, e, stop, 8)
                if r:
                    rows.append(r)
            break
    return _df(rows)


def g6_sd(mk, p, cache):
    """S6 with SD level p['sd'] and stop pad p['pad'] x opening range."""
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
        for s, lvl in ((1, L - p["sd"] * R), (-1, H + p["sd"] * R)):
            tap, ext, fv = None, None, []
            for j in range(z, e):
                if tap is None:
                    if (l[j] <= lvl) if s > 0 else (h[j] >= lvl):
                        tap, ext = j, (l[j] if s > 0 else h[j])
                    continue
                ext = min(ext, l[j]) if s > 0 else max(ext, h[j])
                if s > 0 and h[j] < l[j - 2]:
                    fv.append(l[j - 2])
                if s < 0 and l[j] > h[j - 2]:
                    fv.append(h[j - 2])
                if fv and ((c[j] > max(fv)) if s > 0 else (c[j] < min(fv))):
                    if j + 1 < e:
                        rows.append(mkt(mk, "S6", f"S6:{dc}:{s}", s, j + 1, ext - s * p["pad"] * R))
                    break
                if j - tap > 60:
                    break
    return _df(rows)


def g5_box(mk, p, cache):
    b = cache.setdefault("b15", tf(mk, 15))
    h, l, c, atr = b["h"], b["l"], b["c"], b["atr"]
    n_box = p["box"]
    rows, j = [], n_box + 1
    while j < b["n"] - 6:
        bh, bl = h[j - n_box:j].max(), l[j - n_box:j].min()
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
                a = b["start"][q + 1]
                if ok_time(mk, a):
                    rows.append(mkt(mk, "S5", f"S5:{j}", -fake, a, ext + fake * p["pad"] * atr[q]))
                break
        j += 5
    return _df(rows)


def g10_range(mk, p, cache):
    b = cache.setdefault("b15", tf(mk, 15))
    o, h, l, c, atr = b["o"], b["h"], b["l"], b["c"], b["atr"]
    zf = p["zone"]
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
                zone = (h[j] >= pdl + (1 - zf) * R and c[j] < o[j] and c[j] < pdh) if s < 0 else \
                       (l[j] <= pdh - (1 - zf) * R and c[j] > o[j] and c[j] > pdl)
                if zone and j + 1 < b["n"]:
                    stop = (max(ext, pdh) if s < 0 else min(ext, pdl)) - s * p["pad"] * atr[j]
                    rows.append(mkt(mk, "S10", f"S10:{dc}:{s}", s, b["start"][j + 1], stop))
                    break
    return _df(rows)
