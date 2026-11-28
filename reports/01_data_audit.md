# Stage 1 - Data audit (XAUUSDm, Exness MT5)

Data: M1 2017-04-28 to 2026-11-25 06:14 UTC (3,375,572 bars), D1 2016-01-03 to 2026-11-25, H4 kept for cross-checks.

Clock rules used everywhere: server time = UTC; sessions are defined in New York time; Dubai = UTC+4 all year, so Dubai = New York + 8h in US summer and + 9h in US winter (switches on the 2nd Sunday of March and 1st Sunday of November).

## 1. Where real 1-minute data starts

- The M1 file holds 310 daily-sized bars for 2016 (no intraday data).
- Dense M1 history (20 straight weekdays with 1,000+ bars) starts **2017-04-28**; earlier 2017 days are patchy:

| Month 2017 | weekdays with data | median bars/day | min |
|---|---|---|---|
| 2017-01 | 21.0 | 1 | 1 |
| 2017-02 | 20.0 | 1 | 1 |
| 2017-03 | 23.0 | 23 | 22 |
| 2017-04 | 20.0 | 23 | 2 |
| 2017-05 | 23.0 | 1380 | 1155 |

## 2. Coverage after the start date

| Year | M1 bars | trading days | gaps 10-60 min | gaps >60 min (not weekend/daily break) |
|---|---|---|---|---|
| 2017 | 236,288 | 177 | 3 | 0 |
| 2018 | 347,537 | 259 | 7 | 4 |
| 2019 | 352,326 | 258 | 0 | 4 |
| 2020 | 354,356 | 259 | 0 | 1 |
| 2021 | 353,389 | 258 | 4 | 0 |
| 2022 | 353,444 | 258 | 1 | 1 |
| 2023 | 352,062 | 257 | 1 | 0 |
| 2024 | 354,188 | 259 | 0 | 0 |
| 2025 | 353,137 | 258 | 3 | 2 |
| 2026 | 318,845 | 233 | 0 | 1 |

Longest unexplained gaps (hours, New York time of the bar after the gap):

2020-01-01 20:00 (31.0h), 2025-12-25 18:11 (28.7h), 2019-01-01 19:00 (26.0h), 2018-08-27 01:32 (3.0h), 2018-03-29 20:00 (3.0h), 2019-03-13 19:01 (2.0h), 2019-03-11 19:01 (2.0h), 2019-03-12 19:01 (2.0h)

## 3. Server clock check

Weekly (Sunday) open converted to New York time, assuming server = UTC; columns = US daylight saving on/off:

| NY time | winter (EST) | summer (EDT) |
|---|---|---|
| 18:00 | 7 | 0 |
| 18:01 | 16 | 25 |
| 18:02 | 1 | 4 |
| 18:03 | 2 | 2 |
| 18:04 | 1 | 1 |
| 18:05 | 124 | 234 |
| 18:06 | 0 | 1 |
| 18:07 | 3 | 0 |
| 18:09 | 1 | 2 |
| 18:13 | 0 | 1 |
| 18:49 | 0 | 1 |
| 19:00 | 9 | 34 |
| other | 6 | 28 |

84.3% of weekly opens land at 18:00-18:10 New York in both seasons, so the server clock is UTC with no daylight saving. If the server followed New York or European daylight saving, the converted open would jump by an hour twice a year.

Daily break: 99.1% of intraday breaks of 30-200 min end in the 18:00 New York hour (median break 63 min).

## 4. NFP timing check

For each month, the biggest 1-minute bar between 06:00 and 11:00 New York on the stronger of the first two Fridays:

| Bar time (NY) | winter | summer |
|---|---|---|
| 08:30 | 29 | 62 |
| 09:30 | 1 | 1 |
| other | 9 | 13 |

**79% of 115 months** have the spike at exactly 08:30 New York, in both seasons. In Dubai time that is 16:30 (62 months), 17:30 (29 months): 16:30 in US summer, 17:30 in US winter. No cluster at 07:30 or 09:30, so the daylight-saving shift is handled correctly.

Months where 08:30 was not the biggest bar: 2017-05-05 09:30, 2017-12-08 08:41, 2018-02-02 09:30, 2019-04-05 08:29, 2020-03-06 10:28, 2020-04-03 08:31, 2020-07-10 09:33, 2020-10-02 09:35, 2020-12-04 08:33, 2021-01-08 09:42, 2021-04-09 08:20, 2022-01-07 08:36, 2022-03-04 10:02, 2022-04-01 09:02, 2022-05-06 08:31, 2022-06-10 08:39, 2024-12-06 08:31, 2025-07-11 09:41, 2025-10-10 09:37, 2025-11-14 09:32, 2025-12-12 10:24, 2026-05-01 10:12, 2026-06-12 10:52, 2026-07-10 10:32 (holiday shifts, shutdown-delayed releases or a bigger move elsewhere).

## 5. Recorded spread (SPREAD column, in dollars)

| Year | share zero | median | 90th pct | 99th pct |
|---|---|---|---|---|
| 2017 | 1.4% | 0.222 | 0.265 | 0.333 |
| 2018 | 0.0% | 0.198 | 0.229 | 0.284 |
| 2019 | 0.2% | 0.260 | 0.260 | 0.336 |
| 2020 | 0.0% | 0.300 | 0.504 | 2.400 |
| 2021 | 0.0% | 0.200 | 0.300 | 0.300 |
| 2022 | 0.0% | 0.200 | 0.200 | 0.400 |
| 2023 | 0.0% | 0.200 | 0.200 | 0.367 |
| 2024 | 0.0% | 0.199 | 0.200 | 0.600 |
| 2025 | 0.0% | 0.160 | 0.160 | 0.160 |
| 2026 | 0.0% | 0.240 | 0.280 | 0.360 |

Median spread by New York hour (all years): 00h 0.20, 01h 0.20, 02h 0.20, 03h 0.20, 04h 0.20, 05h 0.20, 06h 0.20, 07h 0.20, 08h 0.20, 09h 0.20, 10h 0.20, 11h 0.20, 12h 0.20, 13h 0.20, 14h 0.20, 15h 0.20, 16h 0.20, 17h 0.25, 18h 0.23, 19h 0.20, 20h 0.20, 21h 0.20, 22h 0.20, 23h 0.20

## 6. D1 file vs M1

100.0% of 2,762 daily bars since 2018 match the M1 data aggregated by UTC day (high, low and close within 1 cent), so D1 bars are UTC days built from the same feed.
The D1 file has 524 short Sunday bars (the hour or two after the weekly open); the regime engine merges them into Monday.

## 7. DXY

DXYm daily covers 2021-05-19 to 2026-11-25 (1,726 bars). It starts in mid-2021, so it cannot be used inside the 2017-2023 design window and is kept as context only.
