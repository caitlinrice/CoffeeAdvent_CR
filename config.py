"""Season-level settings. Edit this file (not the scripts) when a new advent season starts."""
import os
from datetime import date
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
    "ash": 411001,
    "kelly": 411002,
    "ben": 411003,
    "steve": 411004,   # added 2026-12-02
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
# Lowercase; must match the `<name>_notes` / `<name>_rating` column prefixes. Past seasons keep
# their own list, so re-running one (ADVENT_YEAR=2025) doesn't wait for people who weren't playing.
SEASON_PARTICIPANTS = {
    2025: ["shervin", "caitlin", "ash", "kelly"],
    2026: ["shervin", "caitlin", "ash", "kelly", "ben", "steve"],
}
PARTICIPANTS = SEASON_PARTICIPANTS.get(YEAR, SEASON_PARTICIPANTS[max(SEASON_PARTICIPANTS)])

# Who is included in scoring runs by default.
SCORED_PARTICIPANTS = PARTICIPANTS

# A day is scored automatically once every scored taster is in. `score_day.py --now` scores it
# early with whoever's in, as long as at least this many tasters (and an official source) are.
MIN_TASTERS_TO_SCORE = 2

# A finished season (an earlier year) never gets more notes, so every day is scored with whoever
# was in, as if --now were given.
SEASON_OVER = YEAR < date.today().year

# Reference ("answer key") sources. Key = name used in results, value = CSV column.
# 2026 scores against Onyx only (decided 2026-12-01). The sheet's instagram_notes column is
# ignored; add "Instagram": "instagram_notes" back here to score against it too.
OFFICIAL_SOURCES = {
    "Onyx": "onyx_notes",
}

# Model and scoring settings, locked for the 2026 season on 2026-11-18 after rescoring 2025
# (see analysis/model_comparison_2025/report.html). Changing any of these changes every score,
# so don't change them mid-season. The rule moved from soft_f1 to soft_f2 on 2026-12-01 (day 1,
# before any other day was scored), so that catching Onyx's notes counts more than a short list.
EXTRACTION_MODEL = "claude-opus-5-5"   # 2024-25 used gpt-4o(-mini); claude-* ids go to Anthropic
EXTRACTION_EFFORT = "low"   # Claude models only (thinking depth); ignored for OpenAI models
EMBEDDING_MODEL = "text-embedding-3-large"
SIMILARITY_THRESHOLD = 0.5
SCORING_RULE = "soft_f2"   # vs official notes; see scoring.py

# How a taster's flavor is matched to Onyx's (decided 2026-12-02, re-scored from day 1):
#   "judge"      Claude grades each pair same (1) / family (½) / unrelated (0) against the coffee
#                flavor wheels (judge.py). Ties go to the higher total embedding closeness of the
#                credited pairs, or to the single closest note if nobody has a match.
#   "embedding"  the 2024-25 way: embedding closeness above SIMILARITY_THRESHOLD counts, weighted
#                by closeness; ties go to the single closest note. Taster-vs-taster agreement
#                always uses this.
# See docs/experiments/match-quality.md for why.
# Past seasons (ADVENT_YEAR=2025) keep "embedding", so re-running them stays free; ADVENT_MATCHING
# overrides either way.
MATCHING = os.getenv("ADVENT_MATCHING", "judge" if YEAR >= 2026 else "embedding")
JUDGE_MODEL = "claude-opus-5-5"
JUDGE_EFFORT = "low"
AGREEMENT_RULE = "soft_f1"  # between two tasters; symmetric, so "A & B" == "B & A"
