# Setting grid for the course strategies (senior-trader variations)

Each strategy was re-run with many settings (FVG size, entry point, displacement, CHOCH type, stop buffer, target 1.5/2/3R, breakeven on/off, filters: all / with SMA50 bias / killzones 02-05 & 07-11 NY). The best setting was picked on **2017-23 only**, then judged on **2024-26**. Same costs and NO-EDGE rules as before.

| Strategy | settings tested | positive in 2017-23 | positive in 2024-26 | best setting (picked on 2017-23) | trades | 2017-23 | 2024-26 | 1.5x costs | 2x costs | win % | verdict | top-10 settings, median 2024-26 | settings passing all rules |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 PO3 sweep+FVG | 660 | 1% | 9% | gap=0.0, entry=mkt, disp=3.0, choch=swing, pad=0.1, target=1.5, be=1R, filter=bias | 207 | +0.10 (t 1.0) | -0.08 | -0.01 | -0.05 | 40% | NO EDGE: losing 2024-26; fails at 1.5x costs | -0.07 | 0 of 660 |
| 7 NY 1H sweep+FVG | 456 | 1% | 37% | gap=0.0, entry=edge, disp=24.0, choch=swing, pad=0.1, target=2.0, be=off, filter=bias | 216 | +0.03 (t 0.3) | +0.00 | -0.01 | -0.04 | 45% | NO EDGE: <60% years positive; fails at 1.5x costs | +0.00 | 0 of 456 |
| 2 4H two-candle FVG | 192 | 29% | 55% | gap=0.5, entry=mkt, pad=0.1, target=3.0, be=1R, filter=all | 314 | +0.17 (t 2.0) | +0.02 | +0.09 | +0.07 | 34% | EDGE | -0.01 | 18 of 192 |
| 6 NY SD + IFVG | 114 | 2% | 28% | pad=0.5, sd=1.5, target=3.0, be=1R, filter=killzone | 393 | +0.01 (t 0.2) | +0.03 | -0.02 | -0.06 | 35% | NO EDGE: fails at 1.5x costs | +0.03 | 0 of 114 |
| 5 False-breakout box | 18 | 6% | 56% | pad=0.1, box=8.0, target=3.0, be=1R, filter=all | 240 | +0.01 (t 0.0) | +0.07 | -0.01 | -0.06 | 25% | NO EDGE: fails at 1.5x costs | +0.07 | 0 of 18 |
| 10 Daily range reversal | 108 | 0% | 11% | pad=0.1, zone=0.2, target=2.0, be=1R, filter=killzone | 479 | -0.06 (t -1.1) | -0.06 | -0.09 | -0.12 | 34% | NO EDGE: negative 2017-23; losing 2024-26; <60% years positive; fails at 1.5x costs | -0.07 | 0 of 108 |

18 of 1548 settings pass every NO-EDGE rule. With this many tries, roughly 5-10% would pass by luck alone.

Strongest passing settings (by 2017-23 result):

| Strategy | settings | trades | 2017-23 | 2024-26 | 2x costs |
|---|---|---|---|---|---|
| 2 4H two-candle FVG | gap=0.5, entry=mkt, pad=0.1, target=3.0, be=1R, filter=all | 314 | +0.17 | +0.02 | +0.07 |
| 2 4H two-candle FVG | gap=0.25, entry=mkt, pad=0.5, target=1.5, be=1R, filter=bias | 285 | +0.16 | +0.15 | +0.10 |
| 2 4H two-candle FVG | gap=0.25, entry=mkt, pad=0.1, target=1.5, be=1R, filter=bias | 281 | +0.15 | +0.15 | +0.09 |
| 2 4H two-candle FVG | gap=0.5, entry=mkt, pad=0.5, target=3.0, be=1R, filter=all | 319 | +0.13 | +0.01 | +0.04 |
| 2 4H two-candle FVG | gap=0.25, entry=mkt, pad=0.1, target=3.0, be=1R, filter=bias | 281 | +0.12 | +0.23 | +0.10 |
| 2 4H two-candle FVG | gap=0.25, entry=mkt, pad=0.5, target=2.0, be=1R, filter=bias | 285 | +0.12 | +0.21 | +0.10 |
| 2 4H two-candle FVG | gap=0.25, entry=mkt, pad=0.1, target=2.0, be=1R, filter=bias | 281 | +0.12 | +0.20 | +0.09 |
| 2 4H two-candle FVG | gap=0.25, entry=mkt, pad=0.1, target=3.0, be=1R, filter=killzone | 247 | +0.12 | +0.14 | +0.07 |
