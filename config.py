"""Season-level settings. Edit this file (not the scripts) when a new advent season starts."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent

YEAR = int(os.getenv("ADVENT_YEAR", "2026"))   # override to re-run an old season, e.g. ADVENT_YEAR=2025
NUM_DAYS = 24

# The season's Google Sheet, "Onyx Coffee 2026":
#   https://docs.google.com/spreadsheets/d/1bmFtorIKrFUDjDeZV_OIPkRN5jK317Do5SEzLbuLjfY/edit
# Each taster writes notes and a rating in their own tab ("<Name> Notes" / "<Name> Rating");
# the "Main Sheet" tab holds onyx_notes, instagram_notes and coffee details. season_sheet.py
# downloads each tab through the sheet's publish-to-web link (SEASON_SHEET_PUBLISHED_URL in .env;
# publish the entire document as CSV). Snapshots are gitignored: they hold everyone's notes.
#
# Tab IDs (the gid=... in a tab's URL). Add each new taster's tab here when it's created.
SHEET_MAIN_GID = 0
TASTER_TAB_GIDS = {
    "shervin": 2083045137,
    "caitlin": 760656589,
    # "ash": ...,    # tabs being added 2026-12-01
    # "kelly": ...,
    # "ben": ...,
}

# Local snapshot of the Main Sheet tab, in the wide `<participant>_notes` / `_rating` format.
DATA_CSV = ROOT / "data" / f"onyx_advent_{YEAR}.csv"
# Local snapshots of each taster's tab (overlaid on DATA_CSV; a tab's notes win).
SHEET_TABS_DIR = ROOT / "data" / f"sheet_tabs_{YEAR}"
ANALYSIS_DIR = ROOT / "analysis"
SEASON_DIR = ANALYSIS_DIR / f"season_{YEAR}"   # score_day.py output: days/*.json, leaderboard.md, results.html

# Google Form responses (see form/README.md). The published-CSV link lives in .env as
# FORM_RESPONSES_CSV_URL; each fetch is snapshotted here and overlaid on DATA_CSV.
FORM_SNAPSHOT = ROOT / "data" / f"form_responses_{YEAR}.csv"
CACHE_PATH = ROOT / "data" / "cache" / "api_cache.sqlite"  # see api_cache.py; gitignored

# Everyone who submits notes, in the sheet's column order (colors follow this order).
# Lowercase; must match the `<name>_notes` / `<name>_rating` column prefixes.
PARTICIPANTS = ["shervin", "caitlin", "ash", "kelly", "ben"]

# Who is included in scoring runs by default.
SCORED_PARTICIPANTS = PARTICIPANTS

# A day is scored automatically once every scored taster is in. `score_day.py --now` scores it
# early with whoever's in, as long as at least this many tasters (and an official source) are.
MIN_TASTERS_TO_SCORE = 2

# Reference ("answer key") sources. Key = name used in results, value = CSV column.
OFFICIAL_SOURCES = {
    "Onyx": "onyx_notes",
    "Instagram": "instagram_notes",
}

# Model and scoring settings, locked for the 2026 season on 2026-11-18 after rescoring 2025
# (see analysis/model_comparison_2025/report.html). Changing any of these changes every score,
# so don't change them mid-season.
EXTRACTION_MODEL = "claude-opus-5-5"   # 2024-25 used gpt-4o(-mini); claude-* ids go to Anthropic
EXTRACTION_EFFORT = "low"   # Claude models only (thinking depth); ignored for OpenAI models
EMBEDDING_MODEL = "text-embedding-3-large"
SIMILARITY_THRESHOLD = 0.5
SCORING_RULE = "soft_f1"   # see scoring.py; ties broken by the single closest note
