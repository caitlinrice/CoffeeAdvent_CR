"""Shared test setup: run from the repo root, never call real APIs, and point every season path
at a temporary folder."""
import hashlib
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def fake_embedding(text, dim=256):
    """Deterministic pseudo-random unit vector per string: equal strings -> similarity 1,
    different strings -> similarity near 0."""
    seed = int(hashlib.sha256(text.lower().encode()).hexdigest()[:8], 16)
    v = np.random.default_rng(seed).normal(size=dim)
    return list(v / np.linalg.norm(v))


@pytest.fixture(autouse=True)
def _repo_root(monkeypatch):
    monkeypatch.chdir(ROOT)
    monkeypatch.delenv("FORM_RESPONSES_CSV_URL", raising=False)
    monkeypatch.delenv("SEASON_SHEET_CSV_URL", raising=False)
    monkeypatch.delenv("SEASON_SHEET_PUBLISHED_URL", raising=False)
    monkeypatch.setenv("ADVENT_NO_IMAGE", "1")   # don't launch headless Chrome in tests


# Header of the 2026 Google Sheet's "Main Sheet" tab (same as 2025's).
MAIN_SHEET_HEADER = ["Day", "shervin_notes", "shervin_rating", "caitlin_notes", "caitlin_rating", "brew_method",
                     "Filter type", "grind_size_µm", "final_drain_time", "day", "bean", "origin", "process",
                     "varietal", "onyx_box_price", "onyx_green_price", "cup_score", "agtron", "onyx_notes",
                     "instagram_notes", "ash_notes", "ash_rating", "kelly_notes", "kelly_rating"]


def write_main_sheet(path, rows=None):
    """Empty 24-day Main Sheet (plus Median/Mean footer rows like the real one), with optional
    {day: {column: value}} filled in."""
    import csv
    rows = rows or {}
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(MAIN_SHEET_HEADER)
        for d in range(1, 25):
            vals = {"Day": d, "day": d, **rows.get(d, {})}
            w.writerow([vals.get(c, "") for c in MAIN_SHEET_HEADER])
        w.writerow(["Median"] + [""] * (len(MAIN_SHEET_HEADER) - 1))
        w.writerow(["Mean"] + [""] * (len(MAIN_SHEET_HEADER) - 1))


def write_tab(path, name, notes_by_day):
    """A taster tab like the real ones: Day | <Name> Notes | <Name> Rating | guess columns."""
    import csv
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Day", f"{name} Notes", f"{name} Rating", "Guess of Region", "Actual Region"])
        for d in range(1, 25):
            notes, rating = notes_by_day.get(d, ("", ""))
            w.writerow([d, notes, rating, "", ""])


@pytest.fixture
def season(tmp_path, monkeypatch):
    """A throwaway 2026 season: empty Main Sheet, no tab or form snapshots, temp outputs."""
    import config
    data_csv = tmp_path / "onyx_advent_2026.csv"
    write_main_sheet(data_csv)
    monkeypatch.setattr(config, "DATA_CSV", data_csv)
    monkeypatch.setattr(config, "SHEET_TABS_DIR", tmp_path / "sheet_tabs_2026")
    monkeypatch.setattr(config, "FORM_SNAPSHOT", tmp_path / "form_responses_2026.csv")
    monkeypatch.setattr(config, "SEASON_DIR", tmp_path / "season_2026")
    roster = ["shervin", "caitlin", "ash", "kelly", "ben"]   # the tests are written for these five
    monkeypatch.setattr(config, "PARTICIPANTS", roster)
    monkeypatch.setattr(config, "SCORED_PARTICIPANTS", roster)
    return tmp_path


def fake_judge(mine, theirs):
    """Offline stand-in for judge.grade: identical text is same (1); a shared word is family (½)."""
    def g(a, b):
        if a.lower() == b.lower():
            return 1.0
        return 0.5 if set(a.lower().split()) & set(b.lower().split()) else 0.0
    return [[g(a, b) for b in theirs] for a in mine]


@pytest.fixture
def fake_models(monkeypatch):
    """Replace extraction (split on commas and |), embeddings, the flavor judge and rarity with
    offline fakes."""
    import pipeline
    from openai_stuff import CoffeeTasting
    monkeypatch.setattr(pipeline, "extract_tasting_notes",
                        lambda text, model=None: CoffeeTasting(notes=[n.strip().lower() for n in re.split(r"[,|]", text) if n.strip()]))
    monkeypatch.setattr(pipeline, "get_embeddings", lambda notes, model=None: [fake_embedding(n) for n in notes])
    monkeypatch.setattr(pipeline, "judge_grade", fake_judge)
    monkeypatch.setattr(pipeline, "get_rarity_scores",
                        lambda notes, emb: ([float(len(n)) for n in notes], ["Other"] * len(notes), [0.5] * len(notes)))
