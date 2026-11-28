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

## Pre-trade check

```bash
python tools/pretrade_check.py --d1 XAUUSDm_Daily.csv --regime-only
python tools/pretrade_check.py --d1 XAUUSDm_Daily.csv --setup W3_M15 --side short --entry 3540 --stop 3548 \
    --spread 0.22 --equity 10000 --trades-today 0 --day-r 0 --week-r 0 --news "2026-12-04 17:30"
```

Exit code 0 = GO and 1 = NO-GO, so it can be scripted.
