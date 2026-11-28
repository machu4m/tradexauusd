# XAUUSD Regime Playbook — Exness XAUUSDm, Dubai time

v1.0 · tested on M1 data May 2017 – 24 Nov 2026 · costs = recorded spread + $0.10 · target 2R, stop to entry at 1R · picked on 2017-23, checked on 2024-26

## 1. Every day: read the regime first

Open the **MT5 panel** (`XAU_Regime_Panel.mq5`), the **Pine panel**, or run `python tools/pretrade_check.py --d1 <D1 export> --regime-only`. The label comes from yesterday's completed D1 bar, so it is fixed for the whole day.

- **Volatile** = ATR(20) as % of price is in the top half of the last 252 days. **Trending** = the 20-day efficiency ratio (net move ÷ total path) is in the top half of the last 252 days.
- **Bias** = price above (UP) or below (DOWN) the 50-day SMA.
- Four regimes: **TV** trending & volatile · **TC** trending & calm · **RV** ranging & volatile · **RC** ranging & calm. They last about 5 days on average.
- **As of the 24 Nov 2026 close: TV, bias DOWN** (vol rank 0.81, trend rank 0.88, ATR20 $105 = 3.0% of price).

## 2. Clock (sessions are fixed in New York time)

| Window | New York | Dubai, Mar–Nov (US summer) | Dubai, Nov–Mar (US winter) |
|---|---|---|---|
| Asia range (build it) | 20:00–00:00 | 04:00–08:00 | 05:00–09:00 |
| London killzone (Asia breakout) | 02:00–05:00 | 10:00–13:00 | 11:00–14:00 |
| New York open | 08:00–11:00 | 16:00–19:00 | 17:00–20:00 |
| Main US news (NFP, CPI 08:30 · ISM 10:00 · FOMC 14:00) | 08:30 / 10:00 / 14:00 | 16:30 / 18:00 / 22:00 | 17:30 / 19:00 / 23:00 |
| No new entries | 15:00–20:00 | 23:00–04:00 | 00:00–05:00 |
| Flat by | 16:59 | 00:59 | 01:59 |

The US clock changes on the 2nd Sunday of March and the 1st Sunday of November; Dubai never changes.

## 3. What to trade in each regime

| Regime | Trade | Grade · risk | 2017-23 → 2024-26 avg R | at 2× costs | trades |
|---|---|---|---|---|---|
| **TV** | Wave-3 pullback, M15, **with bias only** | **A · 0.50%** | +0.13 → +0.42 | +0.21 | 242 |
| TV | Asia-range breakout, London KZ, with bias | B · 0.25% | +0.03 → +0.09 | −0.02 | 216 |
| **TC** | Asia-range breakout, London KZ, **with bias only** | **A · 0.50%** | +0.12 → +0.31 | +0.09 | 246 |
| TC | Wave-3 M15 · PDH/PDL breakout · bias-day trade, with bias | B · 0.25% | +0.03 / +0.01 / +0.03 → +0.10 / +0.24 / +0.19 | ≈0 | 243–654 |
| RV | Wave-3 pullback, M15, both directions | B · 0.25% | +0.07 → +0.01 | +0.01 | 531 |
| **RC** | **Nothing: no edge. Stand aside.** | — | — | — | — |

**A** = passed every NO-EDGE rule, still positive at 2× costs, and at least +0.10R in both periods. **B** = passed the rules but weak: trade at half risk or on demo.

## 4. Setup rules (exactly as tested)

**Wave-3 pullback (M15).** (1) Find swings with a zigzag of 3 × ATR(14) on M15. (2) Impulse P0→P1, then a pullback that retraces 38.2–78.6% and does not break P0. (3) Place a stop order at P1, in the bias direction only (TV/TC). (4) Stop = P2 ∓ 0.1 ATR; cancel if price breaks P2 before the fill. (5) Target 2R; move the stop to entry at +1R; close by 16:59 NY.

**Asia-range breakout (London killzone).** (1) Asia range = high/low from 20:00 to 00:00 NY. (2) Between 02:00 and 05:00 NY, take the **first** M5 close beyond the range. If it is in the bias direction, enter at the next bar; if it is against the bias, there is no trade today. (3) Stop = Asia midpoint. Skip if the stop is under 0.05× or over 0.5× the daily ATR20. (4) Target 2R; stop to entry at +1R; close by 16:59 NY. The panels flag this automatically.

**B-only extras (TC).** *PDH/PDL breakout:* stop order at the previous NY day's high (bias up) or low (bias down), live 20:00–11:00 NY; skip if it was already broken before 20:00. Stop 0.25 × daily ATR20. *Bias day:* at 20:00 NY enter in the bias direction, stop 0.5 × daily ATR20. Both: 2R target, stop to entry at 1R, flat by 16:59 NY.

## 5. Hard risk rules (coded in `pretrade_check.py`, shown on both panels)

1. Trade only what section 3 allows today. Where it says "with bias", the direction must match the bias.
2. Risk **0.50%** of equity on an A trade and **0.25%** on a B trade, never more. Lots = risk $ ÷ (stop distance × 100 oz).
3. Maximum **2 trades a day**. Stop for the day at **−2R** or after **3 losses in a row**. Stop for the week at **−4R**.
4. Skip the trade if **spread + $0.10 is more than 20% of the stop distance**.
5. No entries **10 minutes either side** of high-impact news. Check the calendar every morning; the backtest used a stand-in (first-Friday 08:30 plus 08:30/10:00/14:00 spikes) because no calendar was available.
6. Target 2R and stop to entry at +1R. No other management, and no adding to a position.
7. Be flat by **16:59 NY**. No new entries between 15:00 and 20:00 NY (the reopen has wide spreads).

## 6. Do not trade (tested on the same data: NO EDGE in any regime)

Asia sweep + reclaim (−0.15R per trade) · PDH/PDL sweep + reclaim (−0.06R) · intraday momentum 10:00→15:00 NY · Wave-3 on H1 (too few trades) · Friday long after a down Thursday (+0.15R, but only 116 trades: keep watching). Earlier studies also rejected ORB, FVG, Wyckoff, Market Profile, Fib/Gann levels and M5 scalping. Prior-day highs and lows break more often than they hold, so use them as breakout levels or targets, not reversal points.

## 7. What to expect

- The edges are small and come mostly from the strong 2024-26 trends. A mechanical walk-forward (each year traded only with cells picked from earlier years) made **+0.01R per trade over 2020-26**, about breakeven, with losing years in 2021 and 2023. **Expect live results well below the backtest.**
- Wave-3 was already known to work since 2024 from your earlier 10-year study, so its 2024-26 check is not blind. The Asia-breakout-in-TC result is new.
- B cells are fragile: one changed verdict after a tiny change to the rank formula.
- **Forward-test on demo for 2–3 months (about 60 trades) before using real money.** Re-run `scripts/s1–s4` every quarter with a fresh MT5 export, and update this page.
