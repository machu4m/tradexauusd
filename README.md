# tradexauusd: regime-aware XAUUSD playbook

A tested playbook for intraday gold (Exness **XAUUSDm**, MT5, 1M/5M/15M/1H, Dubai time). It answers one question each day: *given today's market regime, which setups have a real edge after costs, and which should I skip?*

**Start here:** [`playbook/XAU_Regime_Playbook.pdf`](playbook/XAU_Regime_Playbook.pdf) (2 pages, also as `.md`).

## Result in one table

Choice made on 2017-23, checked on 2024-26, on M1 data with recorded spread + $0.10, target 2R, stop to entry at 1R. **NO EDGE** if under 200 trades, losing in 2024-26, under 60% of years positive, or not profitable at 1.5x costs.

| Regime (known at yesterday's D1 close) | Trade | Grade |
|---|---|---|
| TV trending & volatile | Wave-3 pullback M15, with the SMA50 bias | **A** (+0.13R → +0.42R, +0.21R at 2x costs) |
| TC trending & calm | Asia-range breakout in the London killzone, with bias | **A** (+0.12R → +0.31R, +0.09R at 2x costs) |
| TV / TC / RV | Five weaker cells | B (half risk or demo) |
| RC ranging & calm | nothing | NO EDGE |

Honest caveat: a year-by-year walk-forward of the selection process made only **+0.01R per trade over 2020-26**. The edges are real but small and mostly come from the 2024-26 trends. Forward-test before trading real money. Full detail: [`reports/03_setups_by_regime.md`](reports/03_setups_by_regime.md).

## Layout

| Path | What |
|---|---|
| `xau/config.py` | clocks, sessions, costs, validation split and NO-EDGE thresholds |
| `xau/data.py` | MT5 CSV loader; server time (UTC) → New York and Dubai, NY trading day (17:00 roll) |
| `xau/regime.py` | regime engine: ATR20% and ER20 ranked against the trailing 252 days, SMA50 bias |
| `xau/backtest.py` | M1 simulator (conservative fills, stop-first on same-minute hits, breakeven at 1R) |
| `xau/setups.py` | the nine setups tested |
| `xau/validate.py` | design/check split, NO-EDGE rules, cost stress, walk-forward |
| `scripts/s1…s5` | the pipeline: data audit → regimes → backtest → validation → playbook PDF |
| `reports/` | outputs: data audit, regime study, verdicts, every cell's metrics (`cells_all.csv`), daily regime labels |
| `tools/pretrade_check.py` | GO / NO-GO plus lot size, with every risk rule hard-coded |
| `tools/mt5/XAU_Demo_EA.mq5` | demo forward-test EA: the tested setups, risk rules and CSV logs |
| `tools/review_demo.py` | weekly review of the EA log against the backtest |
| `tools/mt5/XAU_Regime_Panel.mq5` | MT5 panel: regime, allowed setups, Dubai clock, Asia range, London-KZ breakout alert |
| `tools/pine/XAU_Regime_Panel.pine` | the same panel for TradingView |

## Reproduce

The MT5 exports (M1/H4/D1 XAUUSDm, DXYm D1) are not in git; they live in Drive `Claude Outputs/XAU_Regime_Playbook`.

```bash
pip install -r requirements.txt
export XAU_RAW=/path/to/csvs   # files named XAUUSDm_M1.csv, XAUUSDm_D1.csv, XAUUSDm_H4.csv, DXYm_D1.csv
python -c "from xau import data; print(data.build_cache())"
python scripts/s1_data_audit.py && python scripts/s2_regimes.py && python scripts/s3_backtest.py && python scripts/s4_validate.py
python scripts/s5_playbook_pdf.py   # needs Chromium; set CHROME=/path/to/chrome
```

## Demo forward-test EA

`tools/mt5/XAU_Demo_EA.mq5` trades only the setups that passed the backtest, with the same rules (2R target, stop to entry at 1R, entries 20:00-15:00 NY, flat 16:59 NY, max 2 trades/day, -2R/3-loss day stop, -4R week stop, cost <= 20% of stop, no entries +/-10 min of high-impact USD news via the MT5 calendar). It refuses to run on a real account.

| Code | Setup | Regime and grade |
|---|---|---|
| W3 | Wave-3 pullback M15 | TV: A 0.50% (bias) · TC: B 0.25% (bias) · RV: B (both ways) |
| AS | Asia-range breakout, London killzone | TC: A 0.50% (bias) · TV: B 0.25% (bias) |
| F4 | 4H two-candle + M15 FVG (gap 0.25 ATR, market entry) | any regime, with bias, B 0.25% |

Setup on the Windows laptop or a Windows VPS (must stay on 24/5):
1. Open an Exness **demo** account (USD, $10,000, Standard), log in with MT5, open an **XAUUSDm M15** chart.
2. MT5: File → Open Data Folder → `MQL5/Experts`, copy `XAU_Demo_EA.mq5` there. Open it in MetaEditor and press **Compile** (F7). Send any errors back to Claude.
3. Tools → Options → Expert Advisors: tick *Allow algorithmic trading*. Drag the EA onto the chart, keep the defaults, press **Algo Trading** on the toolbar.
4. The top-left text shows regime, bias, trades today and day/week R. Optional first check: Strategy Tester, XAUUSDm, M15, *Every tick based on real ticks*, 2024-2026.
5. Every week send `XAU_DemoEA_trades.csv` and `XAU_DemoEA_signals.csv` from `%APPDATA%\MetaQuotes\Terminal\Common\Files` and run `python tools/review_demo.py XAU_DemoEA_trades.csv XAU_DemoEA_signals.csv`.

Judge after about 60 trades (2-3 months). A setup that is clearly below its backtest after 30+ trades gets paused.

## Pre-trade check

```bash
python tools/pretrade_check.py --d1 XAUUSDm_Daily.csv --regime-only
python tools/pretrade_check.py --d1 XAUUSDm_Daily.csv --setup W3_M15 --side short --entry 3540 --stop 3548 \
    --spread 0.22 --equity 10000 --trades-today 0 --day-r 0 --week-r 0 --news "2026-12-04 17:30"
```

Exit code 0 = GO and 1 = NO-GO, so it can be scripted.
