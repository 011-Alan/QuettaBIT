"""Central configuration, business definitions, and visual design tokens for QuettaBIT."""

from pathlib import Path
import pandas as pd

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
EXTRACTED_DIR = RAW_DIR / "extracted"
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"
SQL_DIR = PROJECT_ROOT / "sql"

# Official dataset archive
DATASET_URL = (
    "https://d2ufls9ug2ki79.cloudfront.net/uploaded/"
    "1797833337810-zippto_night_owl_v1.1.zip"
)
REQUIRED_RAW_FILES = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_sheet.json",
    "cost_rider_by_hour.csv",
]

# Official Competition Business Definitions
DATASET_START_IST = pd.Timestamp("2026-08-03 00:00:00")
LAUNCH_TIMESTAMP_IST = pd.Timestamp("2026-09-28 00:00:00")
DATASET_END_DATE_IST = pd.Timestamp("2026-11-22").date()
NIGHT_HOURS_IST = (0, 1, 2, 3)  # 00:00 inclusive to 04:00 exclusive IST

# Canonical city mapping (exact observed variants, zero cross-city merges)
CITY_NORMALIZATION_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}
CANONICAL_CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]

# Hour bands for profitability analysis (exhaustive 00:00–24:00 IST; Night = 00:00–04:00, Day = 04:00–24:00)
HOUR_BANDS = [
    ("00:00–01:00 (Night)", [0]),
    ("01:00–02:00 (Night)", [1]),
    ("02:00–03:00 (Night)", [2]),
    ("03:00–04:00 (Night)", [3]),
    ("04:00–06:00 (Early Morning)", [4, 5]),
    ("06:00–10:00 (Morning)", [6, 7, 8, 9]),
    ("10:00–14:00 (Midday)", [10, 11, 12, 13]),
    ("14:00–18:00 (Afternoon)", [14, 15, 16, 17]),
    ("18:00–22:00 (Evening Peak)", [18, 19, 20, 21]),
    ("22:00–24:00 (Late Evening)", [22, 23]),
]

# Pure-Black Enterprise Analytics Workstation Palette (#000000 Foundation)
PALETTE = {
    "bg_primary": "#000000",
    "bg_card": "#000000",
    "bg_secondary_card": "#0A0A0A",
    "bg_elevated": "#151515",
    "bg_hover": "#151515",
    "border": "#262626",
    "border_subtle": "#333333",
    "text_primary": "#FFFFFF",
    "text_secondary": "#A3A3A3",
    "text_muted": "#737373",
    "accent_indigo": "#8B5CF6",
    "accent_violet": "#8B5CF6",
    "accent_purple": "#A855F7",
    "accent_blue": "#40E0D0",
    "accent_cyan": "#40E0D0",
    "accent_turquoise": "#40E0D0",
    "positive": "#00FA9A",
    "negative": "#F43F5E",
    "warning": "#FFA500",
    "pending": "#FACC15",
    "night": "#8B5CF6",
    "day": "#40E0D0",
    "free_delivery": "#8B5CF6",
    "control": "#737373",
}

CITY_COLORS = {
    "Bengaluru": "#8B5CF6",
    "Mumbai": "#06B6D4",
    "Gurugram": "#A3A3A3",
    "Hyderabad": "#F43F5E",
}
