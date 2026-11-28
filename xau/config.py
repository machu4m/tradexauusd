"""Single source of truth for paths, clocks, sessions, costs and risk rules."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("XAU_RAW", "/home/user/data_raw"))  # MT5 CSV exports (not committed)
DATA = ROOT / "data"                        # parquet cache (gitignored)
REPORTS = ROOT / "reports"

# Exness MT5 server clock = UTC, no daylight saving (verified in reports/01_data_audit.md)
SERVER_TZ = "UTC"
NY_TZ = "America/New_York"
DXB_TZ = "Asia/Dubai"                       # UTC+4 all year

POINT = 0.001                               # XAUUSDm price step; SPREAD column is in points

# Sessions are defined in New York time (start inclusive, end exclusive, hours)
SESSIONS_NY = {
    "asia": (20, 24),
    "london_open": (2, 5),
    "london": (2, 8),
    "ny_open": (8, 11),
    "ny_pm": (11, 17),
}
NY_DAY_ROLL_HOUR = 17                        # trading day rolls at 17:00 New York

# Cost model: recorded spread + fixed slippage, stress-tested at higher multiples
EXTRA_COST_USD = 0.10
COST_STRESS = (1.0, 1.5, 2.0)

# Validation split and NO-EDGE rules
DESIGN_YEARS = (2017, 2023)
CHECK_YEARS = (2024, 2026)
MIN_TRADES = 200
MIN_POSITIVE_YEAR_SHARE = 0.60
