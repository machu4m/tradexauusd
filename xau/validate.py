"""Design/check split, NO-EDGE rules, cost stress and an expanding-window walk-forward."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

REGS = ["TV", "TC", "RV", "RC"]
SCOPES = {"all": lambda t: t, "with_bias": lambda t: t[t.with_bias]}
MIN_DESIGN_FOR_CHOICE = 50
MIN_TRADES_PER_YEAR = 5


def stats(x: pd.DataFrame, col: str = "r_1x") -> dict:
    r = x[col].to_numpy()
    n = len(r)
    if n == 0:
        return {"n": 0, "avg": np.nan, "t": np.nan, "win": np.nan, "pf": np.nan, "maxdd": np.nan, "sum": 0.0}
    sd = r.std(ddof=1) if n > 1 else np.nan
    eq = np.cumsum(r[np.argsort(x.entry_ts.to_numpy(), kind="stable")])
    neg = -r[r < 0].sum()
    return {"n": n, "avg": r.mean(), "t": r.mean() / (sd / np.sqrt(n)) if n > 2 else np.nan,
            "win": (r > 0).mean(), "pf": r[r > 0].sum() / neg if neg > 0 else np.inf,
            "maxdd": (np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]).max(), "sum": r.sum()}


def year_share(x: pd.DataFrame, col: str = "r_1x"):
    y = x.groupby(x.tday.dt.year)[col].agg(["size", "sum"])
    y = y[y["size"] >= MIN_TRADES_PER_YEAR]
    return ((y["sum"] > 0).mean() if len(y) else np.nan), len(y), y


def evaluate_cell(x: pd.DataFrame) -> dict:
    yr = x.tday.dt.year
    des, chk = x[yr.between(*C.DESIGN_YEARS)], x[yr.between(*C.CHECK_YEARS)]
    sd, sc, sa = stats(des), stats(chk), stats(x)
    share, ny, _ = year_share(x)
    out = {"n_total": sa["n"], "avg_total": sa["avg"], "t_total": sa["t"], "win": sa["win"], "pf": sa["pf"],
           "maxdd": sa["maxdd"], "n_design": sd["n"], "avg_design": sd["avg"], "t_design": sd["t"],
           "n_check": sc["n"], "avg_check": sc["avg"], "sum_check": sc["sum"],
           "avg_c15": stats(x, "r_1.5x")["avg"], "avg_c2": stats(x, "r_2x")["avg"],
           "years_pos": share, "years_n": ny}
    fails = []
    if out["n_total"] < C.MIN_TRADES: fails.append(f"<{C.MIN_TRADES} trades")
    if not out["avg_design"] > 0: fails.append("negative 2017-23")
    if not out["avg_check"] > 0: fails.append("losing 2024-26")
    if not (out["years_pos"] >= C.MIN_POSITIVE_YEAR_SHARE): fails.append("<60% years positive")
    if not out["avg_c15"] > 0: fails.append("fails at 1.5x costs")
    out["fails"] = "; ".join(fails)
    out["verdict"] = "EDGE" if not fails else "NO EDGE"
    return out


def cell_table(t: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for setup, ts in t.groupby("setup"):
        for reg in REGS + ["ALL"]:
            tr = ts if reg == "ALL" else ts[ts.regime == reg]
            for sc, f in SCOPES.items():
                x = f(tr)
                if setup in ("Bias_day",) and sc == "with_bias":
                    continue
                rows.append({"setup": setup, "regime": reg, "scope": sc, **evaluate_cell(x)})
    df = pd.DataFrame(rows)
    # choose the scope on 2017-23 only
    df["chosen"] = False
    for (s, r), g in df.groupby(["setup", "regime"]):
        ok = g[g.n_design >= MIN_DESIGN_FOR_CHOICE]
        pick = (ok if len(ok) else g).avg_design.idxmax() if g.avg_design.notna().any() else g.index[0]
        df.loc[pick, "chosen"] = True
    return df


def walk_forward(t: pd.DataFrame, first_year: int = 2020) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Each year, pick cells using only earlier years, then trade them in that year."""
    yr = t.tday.dt.year
    res, picks = [], []
    for Y in range(first_year, int(yr.max()) + 1):
        past, now = t[yr < Y], t[yr == Y]
        sel_trades = []
        for setup in t.setup.unique():
            for reg in REGS:
                best = None
                for sc, f in SCOPES.items():
                    p = f(past[(past.setup == setup) & (past.regime == reg)])
                    if len(p) < 100:
                        continue
                    st = stats(p)
                    share, ny, _ = year_share(p)
                    ok = st["avg"] > 0 and ny >= 2 and share >= C.MIN_POSITIVE_YEAR_SHARE and p["r_1.5x"].mean() > 0
                    if ok and (best is None or st["avg"] > best[1]):
                        best = (sc, st["avg"])
                if best:
                    f = SCOPES[best[0]]
                    sel_trades.append(f(now[(now.setup == setup) & (now.regime == reg)]))
                    picks.append({"year": Y, "cell": f"{setup}/{reg}/{best[0]}", "past_avg": best[1]})
        x = pd.concat(sel_trades) if sel_trades else now.iloc[:0]
        s = stats(x)
        res.append({"year": Y, "cells": len(sel_trades), "trades": s["n"], "avg_r": s["avg"], "sum_r": s["sum"],
                    "avg_r_c15": x["r_1.5x"].mean() if len(x) else np.nan})
    return pd.DataFrame(res), pd.DataFrame(picks)
