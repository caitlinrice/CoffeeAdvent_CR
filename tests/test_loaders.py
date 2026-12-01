import pandas as pd
import pytest

import config
import form_responses
from load_csv_notes import get_participant_ratings, load_notes_from_csv, load_season_sheet

FORM_CSV = """Timestamp,Day,Who is submitting?,Tasting notes,Rating (0-10)
12/1/2026 8:00:00,1,Caitlin,"cherry, cocoa",7
12/1/2026 8:05:00,1,Shervin,"jasmine, peach",8.5
12/1/2026 9:00:00,1,Official notes: Onyx,"Cherry | Cocoa | Honey",
12/1/2026 9:10:00,1,Caitlin,"cherry, cocoa, honey",7.5
12/2/2026 8:00:00,2,Caitlin,"lemon",6
"""


def test_2025_sheet_still_loads():
    db = load_notes_from_csv(config.ROOT / "data" / "onyx_advent_2025.csv", participants=["shervin", "caitlin"])
    filled = [d for d in db if db[d]]
    assert len(filled) == 21
    assert {"Shervin", "Caitlin", "Onyx"} <= set(db[1])


def test_2025_sheet_legacy_columns_normalised():
    df = load_season_sheet(config.ROOT / "data" / "onyx_advent_2025.csv")
    assert {"day", "filter_type", "grind_size_um", "box_price"} <= set(df.columns)
    assert df["day"].tolist()[:3] == [1, 2, 3]


def test_2026_template_is_empty(season):
    db = load_notes_from_csv()
    assert len(db) == 24 and not any(db.values())


def test_form_parse_latest_wins_and_official_mapping():
    df = form_responses.parse(FORM_CSV)
    day1 = df[df.day == 1].set_index("who")
    assert day1.loc["Caitlin", "notes"] == "cherry, cocoa, honey"   # second submission wins
    assert day1.loc["Caitlin", "rating"] == 7.5
    assert day1.loc["Onyx", "notes"].startswith("Cherry")
    assert pd.isna(day1.loc["Onyx", "rating"])


def test_form_parse_rejects_wrong_columns():
    with pytest.raises(ValueError):
        form_responses.parse("a,b\n1,2\n")


def test_form_overlays_season_csv(season):
    config.FORM_SNAPSHOT.write_text(FORM_CSV)
    db = load_notes_from_csv()
    assert db[1] == {"Caitlin": "cherry, cocoa, honey", "Shervin": "jasmine, peach", "Onyx": "Cherry | Cocoa | Honey"}
    assert db[2] == {"Caitlin": "lemon"}
    assert get_participant_ratings()[1] == {"Caitlin": 7.5, "Shervin": 8.5}


def test_form_not_applied_to_other_seasons(season):
    config.FORM_SNAPSHOT.write_text(FORM_CSV)
    db = load_notes_from_csv(config.ROOT / "data" / "onyx_advent_2025.csv", participants=["caitlin"])
    assert db[1]["Caitlin"].startswith("Thanksgiving")


def test_refresh_without_url_does_nothing(season):
    assert form_responses.refresh() is None
    assert not config.FORM_SNAPSHOT.exists()


def test_refresh_from_local_file(season, tmp_path):
    src = tmp_path / "export.csv"
    src.write_text(FORM_CSV)
    assert form_responses.refresh(str(src)) == config.FORM_SNAPSHOT
    assert len(form_responses.load_snapshot()) == 4
