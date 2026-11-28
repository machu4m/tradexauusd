# Stage 3-4 - Setups by regime, validated

Trades: 12,357 after the cost rule (skip if spread + $0.10 > 20% of risk). Every setup: target 2R, breakeven at 1R, costs = recorded spread + $0.10, same-minute stop/target = stop, news stand-in windows blocked. Choice made on 2017-23 (May 2017 onward), checked on 2024-26 (to 25 Nov 2026).

**NO EDGE** if any of: under 200 trades, losing in 2024-26, under 60% of years positive (years with 5+ trades), or not profitable at 1.5x costs. The scope (all trades vs only trades with the SMA50 bias) is picked on 2017-23 only.

## Verdict matrix (avg R per trade at 1x costs, full period; scope chosen on 2017-23)

| Setup | TV Trending & volatile | TC Trending & calm | RV Ranging & volatile | RC Ranging & calm | All regimes |
|---|---|---|---|---|---|
| Wave-3 pullback, M15 | **EDGE A** +0.25 (bias), n 242 | **EDGE B** +0.05 (bias), n 243 | **EDGE B** +0.05, n 531 | no edge +0.04 (bias), n 222 | edge +0.08 (bias), n 965 |
| Wave-3 pullback, H1 (hold <=3 days) | no edge +0.20, n 90 | no edge -0.02, n 95 | no edge -0.16, n 100 | no edge +0.02, n 99 | no edge +0.02 (bias), n 205 |
| PDH/PDL breakout (stop order) | no edge +0.03, n 348 | **EDGE B** +0.07 (bias), n 259 | no edge -0.04, n 433 | no edge +0.06 (bias), n 210 | no edge +0.01, n 1632 |
| PDH/PDL sweep + M15 reclaim | no edge -0.07, n 238 | no edge -0.08, n 248 | no edge -0.02, n 273 | no edge -0.04 (bias), n 107 | no edge -0.06, n 973 |
| Asia-range breakout, London KZ (M5) | **EDGE B** +0.05 (bias), n 216 | **EDGE A** +0.18 (bias), n 246 | no edge -0.10, n 533 | no edge -0.12 (bias), n 210 | no edge -0.01 (bias), n 943 |
| Asia sweep + M15 reclaim, London KZ | no edge -0.18, n 145 | no edge -0.24, n 141 | no edge -0.09, n 186 | no edge -0.12, n 135 | no edge -0.15, n 607 |
| Intraday momentum 10:00->15:00 NY | no edge +0.03, n 533 | no edge +0.06 (bias), n 314 | no edge -0.06 (bias), n 319 | no edge -0.06, n 500 | no edge -0.02, n 2244 |
| Friday long after down Thursday | no edge -0.07 (bias), n 25 | no edge +0.13, n 62 | no edge +0.08, n 70 | no edge +0.62 (bias), n 23 | no edge +0.15 (bias), n 116 |
| Baseline: trade the SMA50 bias all day | no edge -0.03, n 579 | **EDGE B** +0.07, n 654 | no edge -0.03, n 677 | no edge +0.02, n 562 | no edge +0.01, n 2472 |

## Cells that pass, and the closest misses

| Setup | Regime | Scope | Trades | 2017-23 avg (t) | 2024-26 avg (n) | 1.5x costs | 2x costs | Years + | Win % | PF | Max DD (R) | Verdict / failed rules |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Wave-3 pullback, M15 | TV | with_bias | 242 | +0.13 (+1.3) | +0.42 (101) | +0.23 | +0.21 | 78% of 9 | 46% | 1.72 | 7.5 | EDGE |
| Asia-range breakout, London KZ (M5) | TC | with_bias | 246 | +0.12 (+1.3) | +0.31 (66) | +0.13 | +0.09 | 70% of 10 | 35% | 1.36 | 14.6 | EDGE |
| Baseline: trade the SMA50 bias all day | TC | all | 654 | +0.03 (+0.6) | +0.19 (171) | +0.05 | +0.03 | 60% of 10 | 41% | 1.17 | 28.4 | EDGE |
| PDH/PDL breakout (stop order) | TC | with_bias | 259 | +0.01 (+0.1) | +0.24 (71) | +0.03 | -0.00 | 60% of 10 | 31% | 1.14 | 18.4 | EDGE |
| Wave-3 pullback, M15 | RV | all | 531 | +0.07 (+1.3) | +0.01 (184) | +0.03 | +0.01 | 60% of 10 | 38% | 1.13 | 24.8 | EDGE |
| Asia-range breakout, London KZ (M5) | TV | with_bias | 216 | +0.03 (+0.3) | +0.09 (77) | +0.02 | -0.02 | 78% of 9 | 31% | 1.11 | 7.9 | EDGE |
| Wave-3 pullback, M15 | TC | with_bias | 243 | +0.03 (+0.4) | +0.10 (69) | +0.02 | -0.00 | 60% of 10 | 40% | 1.11 | 9.3 | EDGE |
| Friday long after down Thursday | RC | with_bias | 23 | +0.64 (+2.3) | +0.48 (3) | +0.60 | +0.58 | 100% of 1 | 61% | 3.15 | 2.1 | NO EDGE: <200 trades |
| Intraday momentum 10:00->15:00 NY | TC | with_bias | 314 | -0.00 (-0.0) | +0.23 (89) | +0.03 | -0.01 | 60% of 10 | 41% | 1.15 | 14.1 | NO EDGE: negative 2017-23 |
| Wave-3 pullback, M15 | RC | with_bias | 222 | +0.05 (+0.6) | -0.01 (36) | +0.01 | -0.03 | 60% of 10 | 34% | 1.09 | 16.2 | NO EDGE: losing 2024-26 |
| PDH/PDL breakout (stop order) | TV | all | 348 | +0.02 (+0.3) | +0.05 (114) | +0.01 | -0.02 | 40% of 10 | 31% | 1.06 | 17.9 | NO EDGE: <60% years positive |
| Intraday momentum 10:00->15:00 NY | TV | all | 533 | -0.03 (-0.6) | +0.13 (210) | +0.01 | -0.01 | 70% of 10 | 42% | 1.07 | 34.0 | NO EDGE: negative 2017-23 |
| Wave-3 pullback, H1 (hold <=3 days) | TV | all | 90 | -0.01 (-0.0) | +0.48 (37) | +0.19 | +0.18 | 70% of 10 | 47% | 1.62 | 8.5 | NO EDGE: <200 trades; negative 2017-23 |
| Friday long after down Thursday | TC | all | 62 | +0.16 (+1.0) | +0.06 (17) | +0.12 | +0.10 | 57% of 7 | 47% | 1.36 | 4.3 | NO EDGE: <200 trades; <60% years positive |

Grade **A** = passes every rule, still positive at 2x costs, and at least +0.10R in both 2017-23 and 2024-26. Grade **B** = passes the rules but weaker (trade at half risk or demo). The All-regimes column is for reference only.

### Year by year, graded cells (R at 1x costs; B cells at half weight)

| Cell | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|
| A Asia_break / TC / with_bias | +14.3 | -3.6 | -5.9 | +6.1 | +10.9 | -5.0 | +5.7 | +3.9 | +12.6 | +4.2 |
| A W3_M15 / TV / with_bias | -0.3 | +2.2 | +1.8 | -1.4 | +5.1 | +13.2 | -2.0 | +12.6 | +6.6 | +22.7 |
| B Asia_break / TV / with_bias | -0.5 | +1.7 | +4.7 | -4.3 | +5.2 | +1.1 | -3.3 | +2.7 | +3.4 | +0.5 |
| B Bias_day / TC / all | -3.1 | +18.0 | +5.3 | +13.1 | -3.0 | +0.7 | -16.9 | +12.8 | +22.5 | -3.2 |
| B PDHL_break / TC / with_bias | +3.6 | -0.4 | +3.5 | +7.0 | +5.8 | -7.6 | -10.7 | +5.0 | +13.8 | -2.1 |
| B W3_M15 / TC / with_bias | -2.5 | +2.4 | +4.4 | -6.7 | +3.4 | +4.8 | -0.7 | -1.9 | +5.3 | +3.3 |
| B W3_M15 / RV / all | -2.8 | +11.8 | +5.6 | +13.5 | -9.4 | +7.4 | -0.3 | +8.1 | +8.7 | -14.3 |
| **Playbook total (A full, B half)** | **+11.3** | **+15.3** | **+7.6** | **+16.1** | **+16.9** | **+11.4** | **-12.3** | **+29.9** | **+46.0** | **+19.0** |

This table uses cells chosen with hindsight of 2024-26, so it flatters; the walk-forward below is the honest estimate.

## Walk-forward (each year traded with cells picked from earlier years only)

Pick rule each 1 January: 100+ past trades, positive past average, 60%+ positive past years, positive at 1.5x costs.

| Year | cells picked | trades | avg R | total R | avg R at 1.5x |
|---|---|---|---|---|---|
| 2020 | 4 | 197 | +0.09 | +17.1 | +0.06 |
| 2021 | 6 | 311 | -0.11 | -34.8 | -0.13 |
| 2022 | 7 | 307 | -0.02 | -4.7 | -0.04 |
| 2023 | 8 | 255 | -0.17 | -43.2 | -0.19 |
| 2024 | 2 | 69 | +0.25 | +17.3 | +0.23 |
| 2025 | 6 | 237 | +0.24 | +56.5 | +0.23 |
| 2026 | 7 | 216 | +0.05 | +10.7 | +0.04 |

Out-of-sample 2020-2026: 1592 trades, +18.9R total, +0.012R per trade.

68 setup x regime x scope combinations were evaluated, so a few passes are expected by luck alone; the 2024-26 check and the walk-forward are the guard against that.
