"""Weekly review of the demo EA log against the backtest.

Usage:  python tools/review_demo.py XAU_DemoEA_trades.csv [XAU_DemoEA_signals.csv]

The CSVs are written by tools/mt5/XAU_Demo_EA.mq5 to the MT5 common Files folder
(%APPDATA%\\MetaQuotes\\Terminal\\Common\\Files).
"""
import sys

import pandas as pd

# 2024-26 check-period result per trade (R after costs) from the backtest reports
EXPECTED = {
    ("W3", "A"): 0.42,  # Wave-3 M15 in TV, with bias      (reports/03_setups_by_regime.md)
    ("AS", "A"): 0.31,  # Asia breakout in TC, with bias   (reports/03_setups_by_regime.md)
    ("AS", "B"): 0.09,  # Asia breakout in TV, with bias
    ("W3", "B"): 0.05,  # Wave-3 in TC (bias) / RV (both), roughly
    ("F4", "B"): 0.20,  # 4H two-candle FVG, gap 0.25, target 2R, bias (reports/05_setting_grid.md)
}


def max_dd(r: pd.Series) -> float:
    eq = r.cumsum()
    return float((eq - eq.cummax()).min()) if len(eq) else 0.0


def main(trades_csv: str, signals_csv: str | None = None) -> None:
    t = pd.read_csv(trades_csv)
    if t.empty:
        print("No closed trades yet.")
        return
    print(f"{len(t)} trades, {t.R.sum():+.2f}R total, {t.R.mean():+.3f}R per trade, "
          f"win {100 * (t.R > 0.05).mean():.0f}%, max drawdown {max_dd(t.R):.2f}R\n")
    rows = []
    for (setup, grade), g in t.groupby(["setup", "grade"]):
        exp = EXPECTED.get((setup, grade))
        se = g.R.std(ddof=1) / len(g) ** 0.5 if len(g) > 1 else float("nan")
        low = g.R.mean() + 2 * se if se == se else float("nan")
        if len(g) < 30:
            verdict = "too few trades to judge (need 30+)"
        elif exp is not None and low < 0:
            verdict = "BELOW EXPECTATION: live result is clearly worse than backtest -> pause this setup"
        else:
            verdict = "in line with backtest"
        rows.append({"setup": setup, "grade": grade, "trades": len(g), "win %": round(100 * (g.R > 0.05).mean()),
                     "avg R": round(g.R.mean(), 3), "total R": round(g.R.sum(), 2),
                     "backtest R": exp, "outcomes": g.outcome.value_counts().to_dict(), "verdict": verdict})
    print(pd.DataFrame(rows).to_string(index=False))
    print("\nBy regime:")
    print(t.groupby("regime").R.agg(["count", "mean", "sum"]).round(3).to_string())
    if signals_csv:
        s = pd.read_csv(signals_csv)
        sent = s.decision.str.startswith("SENT").sum()
        print(f"\nSignals: {len(s)}, sent {sent}. Skip reasons:")
        print(s.loc[~s.decision.str.startswith("SENT"), "decision"].str.split(" \\|").str[0]
              .value_counts().to_string())


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(*sys.argv[1:3])
