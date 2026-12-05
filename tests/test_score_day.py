import json
import sys

import pytest

import config
import season_report
import season_sheet
import score_day
from tests.conftest import write_main_sheet, write_tab
from tests.test_loaders import FORM_CSV
from load_csv_notes import get_participant_ratings, load_notes_from_csv


def run(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["score_day.py", "--no-fetch", *map(str, args)])
    score_day.main()


DAY1_NOTES = {
    "Shervin": ("jasmine, peach", "8"),
    "Caitlin": ("cherry, cocoa, honey", "7.5"),
    "Ash": ("cherry, tobacco", "6"),
    "Kelly": ("lemon", "7"),
    "Ben": ("cocoa, honey", "9"),
}
DAY1_MAIN = {1: {"onyx_notes": "Cherry | Cocoa | Honey", "bean": "Kenya Gakuyu-Ini AA", "process": "Washed"}}


def write_tabs(notes=DAY1_NOTES, day=1):
    config.SHEET_TABS_DIR.mkdir(parents=True, exist_ok=True)
    for name, (n, r) in notes.items():
        write_tab(config.SHEET_TABS_DIR / f"{name.lower()}.csv", name, {day: (n, r)})


def test_tabs_overlay_main_sheet(season):
    write_main_sheet(config.DATA_CSV, {1: {"caitlin_notes": "typed in main", "caitlin_rating": "5", **DAY1_MAIN[1]}})
    write_tabs({"Caitlin": ("from my tab", "6.5"), "Ash": ("", "")})
    db = load_notes_from_csv()
    assert db[1]["Caitlin"] == "from my tab"                # tab wins over Main Sheet
    assert db[1]["Onyx"] == "Cherry | Cocoa | Honey"       # official notes from Main Sheet
    assert "Ash" not in db[1]                               # empty tab cell isn't a submission
    assert get_participant_ratings()[1]["Caitlin"] == 6.5


def test_split_smell_and_taste_columns(season):
    import csv
    config.SHEET_TABS_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.SHEET_TABS_DIR / "shervin.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Day", "Shervin Notes Smell", "Shervins Notes Taste", "Shervin Rating", "Region", "Process"])
        w.writerow([1, "Red cherry, cloves", "Black cherry, dried date", "7.5", "Colombia", "Natural"])
        w.writerow([2, "", "Lime zest", "6", "", ""])
        w.writerow([3, "", "", "", "", ""])
    tab = season_sheet.read_tab(config.SHEET_TABS_DIR / "shervin.csv", "shervin").set_index("day")
    assert tab.loc[1, "notes"] == "Smell: Red cherry, cloves Taste: Black cherry, dried date"
    assert tab.loc[2, "notes"] == "Taste: Lime zest"
    assert tab.loc[3, "notes"] == ""
    assert tab.loc[1, "rating"] == 7.5
    db = load_notes_from_csv()
    assert db[1]["Shervin"].startswith("Smell: Red cherry") and 3 not in [d for d in db if db[d]]


def test_waits_for_everyone_by_default(season, fake_models, monkeypatch, capsys):
    write_main_sheet(config.DATA_CSV, DAY1_MAIN)
    write_tabs({k: DAY1_NOTES[k] for k in ("Shervin", "Caitlin")})
    run(monkeypatch)
    out = capsys.readouterr().out
    assert "Day 1: waiting for Ash, Kelly, Ben." in out
    assert not (config.SEASON_DIR / "days" / "day_01.json").exists()


def test_now_scores_whoever_is_in_and_stays_blind(season, fake_models, monkeypatch, capsys):
    config.FORM_SNAPSHOT.write_text(FORM_CSV)           # optional form path still works
    run(monkeypatch, "--now")
    out = capsys.readouterr().out

    day1 = json.loads((config.SEASON_DIR / "days" / "day_01.json").read_text())
    assert day1["winners"]["Onyx"] == "Caitlin"
    assert day1["vs"]["Onyx"]["Caitlin"]["score"] == pytest.approx(1.0)
    assert day1["tasters"] == ["Shervin", "Caitlin"]
    assert day1["missing"] == ["Ash", "Kelly", "Ben"]
    assert day1["ratings"] == {"Shervin": 8.5, "Caitlin": 7.5}

    assert not (config.SEASON_DIR / "days" / "day_02.json").exists()
    assert "Day 2: waiting for Shervin, Ash, Kelly, Ben, official notes." in out
    assert "lemon" not in out
    page = (config.SEASON_DIR / "results.html").read_text()
    assert "Day 1" in page and "lemon" not in page
    assert "| Wins vs Onyx | 0 | 1 | 0 | 0 | 0 |" in (config.SEASON_DIR / "leaderboard.md").read_text()


def test_full_day_from_tabs(season, fake_models, monkeypatch):
    write_main_sheet(config.DATA_CSV, DAY1_MAIN)
    write_tabs()
    run(monkeypatch, 1)
    day1 = json.loads((config.SEASON_DIR / "days" / "day_01.json").read_text())
    assert day1["missing"] == []
    assert day1["winners"]["Onyx"] == "Caitlin"
    assert day1["coffee"] == {"bean": "Kenya Gakuyu-Ini AA", "process": "Washed"}
    assert len(day1["agreement"]) == 10                     # 5 tasters -> 10 pairs
    assert day1["ratings"]["Ben"] == 9.0
    assert "Caitlin 1, Shervin 0" in season_report.standings_line()


def test_report_layout_and_signal_summary(season, fake_models, monkeypatch):
    write_main_sheet(config.DATA_CSV, DAY1_MAIN)
    write_tabs()
    run(monkeypatch, 1)
    page = (config.SEASON_DIR / "results.html").read_text()
    headings = [h for h in ("Standings", "Rarest notes", "Ratings", "Most in sync", "How scoring works") if f"<h2>{h}</h2>" in page]
    assert headings == ["Standings", "Rarest notes", "Ratings", "Most in sync", "How scoring works"]
    assert "day by day" not in page                         # the old score heatmap is gone
    assert page.index("Most in sync</h2>") < page.index("Taste twins")
    assert "matched cherry → cherry" in page                # what matched is visible text, not hover-only
    text = (config.SEASON_DIR / "share" / "day_01.txt").read_text()
    assert text.startswith("☕ Coffee Advent day 1: Kenya Gakuyu-Ini AA")
    assert "🏆 Caitlin 1.00" in text and "Standings: Caitlin 1" in text
    assert "**" not in text                                  # plain text for Signal, no markdown
    assert "Rare-note awards:" in text
    assert "🎯 Best catch: cherry → cherry (Caitlin)" in text   # rarest credited note (fake rarity = length)
    assert "Best-catch awards: Caitlin 1" in text
    assert "Best catch</span> cherry → cherry" in page
    season_card = (config.SEASON_DIR / "share" / "day_01_season_card.html").read_text()
    assert "<h2>Rarest notes</h2>" in season_card and "<h2>Ratings</h2>" in season_card
    assert "Standings" not in season_card                    # standings live on the first image
    assert not (config.SEASON_DIR / "share" / "day_01.png").exists()   # Chrome is off in tests


def test_late_notes_rescore_the_day(season, fake_models, monkeypatch):
    write_main_sheet(config.DATA_CSV, DAY1_MAIN)
    write_tabs({k: v for k, v in DAY1_NOTES.items() if k not in ("Kelly", "Ben")})
    run(monkeypatch, 1, "--now")
    assert json.loads((config.SEASON_DIR / "days" / "day_01.json").read_text())["missing"] == ["Kelly", "Ben"]
    write_tabs()
    run(monkeypatch, 1)
    assert json.loads((config.SEASON_DIR / "days" / "day_01.json").read_text())["missing"] == []


def test_explicit_day_with_no_entries(season, fake_models, monkeypatch, capsys):
    run(monkeypatch, 3)
    assert "Day 3: waiting for everyone." in capsys.readouterr().out


def test_refresh_downloads_main_and_tabs(season, tmp_path):
    main = tmp_path / "main_export.csv"
    write_main_sheet(main, DAY1_MAIN)
    tab = tmp_path / "caitlin_export.csv"
    write_tab(tab, "Caitlin", {1: ("cherry, cocoa", "7")})
    out = season_sheet.refresh(main_source=str(main), tab_sources={"caitlin": str(tab)})
    assert out["tabs"] == {"caitlin": config.SHEET_TABS_DIR / "caitlin.csv"}
    db = load_notes_from_csv()
    assert db[1] == {"Caitlin": "cherry, cocoa", "Onyx": "Cherry | Cocoa | Honey"}


def test_refresh_rejects_wrong_tabs_and_keeps_local_copy(season, tmp_path):
    before = config.DATA_CSV.read_text()
    brew = tmp_path / "brew.csv"
    brew.write_text("Day,Filter type,Grind size (µm),Final drain time\n1,Flat,Not published,4:20\n")
    with pytest.raises(RuntimeError, match="Main Sheet"):
        season_sheet.refresh(main_source=str(brew), tab_sources={})
    main = tmp_path / "main.csv"
    write_main_sheet(main)
    with pytest.raises(RuntimeError, match="caitlin"):
        season_sheet.refresh(main_source=str(main), tab_sources={"caitlin": str(brew)})
    page = tmp_path / "page.csv"
    page.write_text("<!doctype html><html><body>Sign in</body></html>")
    with pytest.raises(RuntimeError, match="web page"):
        season_sheet.refresh(main_source=str(page), tab_sources={})
    assert config.DATA_CSV.read_text() == before


def test_published_link_to_tab_urls(monkeypatch):
    monkeypatch.setenv("SEASON_SHEET_PUBLISHED_URL",
                       "https://docs.google.com/spreadsheets/d/e/2PACX-abc/pub?gid=0&single=true&output=csv")
    assert season_sheet.tab_url(760656589) == \
        "https://docs.google.com/spreadsheets/d/e/2PACX-abc/pub?gid=760656589&single=true&output=csv"


def test_missing_tabs_reported(monkeypatch):
    assert season_sheet.missing_tabs() == []                # every taster's tab is registered in config
    monkeypatch.setattr(config, "TASTER_TAB_GIDS", {"shervin": 1, "caitlin": 2})
    assert season_sheet.missing_tabs() == ["Ash", "Kelly", "Ben", "Steve"]


def test_judge_half_credit_scores_and_shows_in_report(fake_models):
    from pipeline import score_entries
    r = score_entries({"Caitlin": "dark cherry, honey", "Ben": "lemon"}, {"Onyx": "cherry | honey"})
    v = r["vs"]["Onyx"]["Caitlin"]
    assert [(p["mine"], p["credit"]) for p in v["pairs"] if p["counted"]] == [("honey", 1.0), ("dark cherry", 0.5)]
    assert v["score"] == pytest.approx(5 * 0.75 * 0.75 / (4 * 0.75 + 0.75))   # credit 1.5 of 2 each way
    assert r["winners"]["Onyx"] == "Caitlin"
    d = {"vs": r["vs"], "winners": r["winners"], "ratings": {}}
    rows = season_report.day_rows(d, "Onyx")
    assert ("dark cherry", "cherry (½)") in rows[0][2]


def test_finished_season_scores_whoever_was_in_and_skips_unrated(season, fake_models, monkeypatch, capsys):
    monkeypatch.setattr(config, "SEASON_OVER", True)
    write_main_sheet(config.DATA_CSV, {**DAY1_MAIN, 2: {"onyx_notes": "Lemon | Honey"}})
    config.SHEET_TABS_DIR.mkdir(parents=True, exist_ok=True)
    write_tab(config.SHEET_TABS_DIR / "shervin.csv", "Shervin", {1: ("cherry", "8"), 2: ("lemon", "6")})
    write_tab(config.SHEET_TABS_DIR / "caitlin.csv", "Caitlin", {1: ("cocoa", ""), 2: ("honey", "7")})
    write_tab(config.SHEET_TABS_DIR / "ash.csv", "Ash", {1: ("honey", "5"), 2: ("lemon", "9")})
    run(monkeypatch)                                    # no --now needed for a finished season
    out = capsys.readouterr().out
    assert "waiting for" not in out
    assert (config.SEASON_DIR / "days" / "day_01.json").exists()
    assert (config.SEASON_DIR / "results.html").exists()   # a day with an unrated taster doesn't crash the report
