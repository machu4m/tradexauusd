# Stage 2 - Regime engine

**How a day is labelled** (known at the previous broker D1 close, so it can be used live):

- Volatility = ATR(20) as % of price, ranked against the last 252 days. Volatile = top half.
- Trend = 20-day efficiency ratio (net move / total path), ranked against the last 252 days. Trending = top half.
- Four regimes: **TV** trending & volatile, **TC** trending & calm, **RV** ranging & volatile, **RC** ranging & calm.
- Bias = price above / below the 50-day SMA (direction filter for trend setups).
- Broker D1 bars are UTC days; the short Sunday bar is merged into Monday. The label for New York trading day D comes from the D1 bar that closes at 00:00 UTC on day D (19:00-20:00 NY the evening before), so every setup starts at 20:00 NY or later.

**Latest label** (last complete D1 bar 2026-11-24, used for the next trading day): **TV - Trending & volatile**, bias **down** (vol rank 0.81, trend rank 0.88, ATR20 105.1 = 2.96% of price, close 3551.1 vs SMA50 4061.5).

## Share of days per regime

| Year | TV | TC | RV | RC | bias up |
|---|---|---|---|---|---|
| 2017 | 7% | 36% | 7% | 51% | 60% |
| 2018 | 18% | 34% | 32% | 16% | 45% |
| 2019 | 23% | 23% | 31% | 23% | 61% |
| 2020 | 33% | 19% | 30% | 18% | 71% |
| 2021 | 13% | 44% | 12% | 31% | 39% |
| 2022 | 31% | 15% | 34% | 20% | 46% |
| 2023 | 15% | 33% | 24% | 28% | 59% |
| 2024 | 27% | 24% | 30% | 18% | 72% |
| 2025 | 26% | 26% | 31% | 18% | 92% |
| 2026 | 34% | 18% | 37% | 11% | 38% |

## Persistence

| Regime | avg run (days) | median run | same label next day |
|---|---|---|---|
| TV | 4.8 | 3 | 79% |
| TC | 5.2 | 3 | 81% |
| RV | 5.7 | 3 | 82% |
| RC | 4.6 | 3 | 78% |

## What the next New York day looks like in each regime (May 2017 - Nov 2026)

| Regime | days | range / ATR20 | trend days (body >= 60%) | direction repeats | close vs open in bias direction (ATR) | breaks PDH/PDL with bias | against bias |
|---|---|---|---|---|---|---|---|
| TV | 578 | 1.05 | 34% | 45% | +0.002 (t +0.1) | 51% | 43% |
| TC | 654 | 1.11 | 33% | 48% | +0.075 (t +2.6) | 60% | 40% |
| RV | 676 | 0.91 | 31% | 44% | +0.013 (t +0.6) | 51% | 42% |
| RC | 561 | 1.03 | 35% | 49% | +0.007 (t +0.2) | 51% | 46% |
| all | 2469 | 1.02 | 33% | 46% | +0.025 (t +1.8) | 53% | 43% |

### Split by period (close vs open in bias direction, ATR units)

| Regime | 2017-2023 | 2024-2026 |
|---|---|---|
| TV | -0.033 (n 362) | +0.061 (n 216) |
| TC | +0.052 (n 483) | +0.139 (n 171) |
| RV | +0.001 (n 431) | +0.034 (n 245) |
| RC | +0.008 (n 444) | +0.003 (n 117) |
| all | +0.010 (n 1720) | +0.061 (n 749) |
