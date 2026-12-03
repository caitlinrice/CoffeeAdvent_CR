"""
Score advent days and rebuild the season leaderboard and results page.

    .venv/bin/python score_day.py 5          # download the Google Sheet tabs, score day 5, rebuild outputs
    .venv/bin/python score_day.py            # score every day that's ready
    .venv/bin/python score_day.py 5 --now    # score day 5 now with whoever's in (someone skipped)
    .venv/bin/python score_day.py --no-fetch # use the local copy of the sheet (offline)

A day is scored once every taster in config.SCORED_PARTICIPANTS and at least one official source
are in. With --now it's scored with whoever's in (at least config.MIN_TASTERS_TO_SCORE tasters);
running it again after late notes arrive re-scores the day. Until a day can be scored it prints
who's still missing, and never anyone's notes.
Results go to config.SEASON_DIR: days/day_NN.json, leaderboard.md, results.html.
Re-scoring is free: all model calls are cached.
"""
import argparse
import datetime as dt
import json

import pandas as pd

import config
import form_responses
import season_report
import season_sheet
from load_csv_notes import (get_participant_ratings, load_notes_from_csv, load_season_sheet,
                            split_official_and_participants)
from pipeline import score_entries

COFFEE_FIELDS = ["bean", "origin", "process", "varietal", "onyx_box_price", "cup_score", "agtron"]


def tasters():
    return [p.capitalize() for p in config.SCORED_PARTICIPANTS]


def day_status(entries, now=False):
    """(ready, waiting_for) for one day's entries. With now=True, a day with at least
    MIN_TASTERS_TO_SCORE tasters and an official source is ready even if others are missing."""
    official, people = split_official_and_participants(entries)
    missing = [t for t in tasters() if t not in people]
    present = len(tasters()) - len(missing)
    waiting = list(missing)
    if not official:
        waiting.append("official notes")
    if now and official and present >= config.MIN_TASTERS_TO_SCORE:
        return True, waiting
    return not waiting, waiting


def coffee_info(day):
    try:
        sheet = load_season_sheet(config.DATA_CSV)
    except FileNotFoundError:
        return {}
    row = sheet[sheet["day"] == day]
    if row.empty:
        return {}
    row = row.iloc[0]
    return {f: (row[f].item() if hasattr(row[f], "item") else row[f])
            for f in COFFEE_FIELDS if f in row and pd.notna(row[f]) and str(row[f]).strip()}


def score_one(day, entries, ratings):
    official, people = split_official_and_participants(entries)
    people = {t: people[t] for t in tasters() if t in people}
    result = score_entries(people, official)
    return {
        "day": day,
        "year": config.YEAR,
        "scored_at": dt.datetime.now().isoformat(timespec="seconds"),
        "settings": {"extraction_model": config.EXTRACTION_MODEL, "rule": config.SCORING_RULE,
                     "matching": config.MATCHING,
                     **({"judge_model": config.JUDGE_MODEL} if config.MATCHING == "judge"
                        else {"threshold": config.SIMILARITY_THRESHOLD})},
        "coffee": coffee_info(day),
        "tasters": list(people),
        "missing": [t for t in tasters() if t not in people],
        "ratings": {t: ratings.get(day, {}).get(t) for t in people},
        "raw": {**people, **official},
        **result,
    }


def day_path(day):
    return config.SEASON_DIR / "days" / f"day_{day:02d}.json"


def print_day(r):
    coffee = r["coffee"].get("bean") or ""
    print(f"\nDay {r['day']}" + (f" · {coffee}" if coffee else ""))
    if r.get("missing"):
        print(f"  (scored without {', '.join(r['missing'])})")
    for source, by_taster in r["vs"].items():
        ranked = sorted(by_taster.items(), key=lambda kv: -kv[1]["score"])
        scores = ", ".join(f"{t} {v['score']:.2f}" for t, v in ranked)
        print(f"  vs {source}: {scores}  → winner: {r['winners'][source]}")
    if r["agreement"]:
        pair, a = max(r["agreement"].items(), key=lambda kv: kv[1]["score"])
        print(f"  most in sync: {pair} ({a['score']:.2f})")
    if r["rarest"]:
        top = r["rarest"][0]
        print(f"  rarest note: '{top['note']}' ({top['taster']})")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("days", nargs="*", type=int, help="days to score (default: every ready day)")
    parser.add_argument("--no-fetch", action="store_true", help="don't download the sheet or form responses")
    parser.add_argument("--now", action="store_true",
                        help="score even if some tasters are missing (needs MIN_TASTERS_TO_SCORE and an official source)")
    args = parser.parse_args()

    if not args.no_fetch:
        try:
            if season_sheet.refresh() is None:
                print("No SEASON_SHEET_PUBLISHED_URL in .env; using the local copy of the season sheet.")
        except Exception as e:  # keep scoring from the last copy if the network is down
            print(f"Couldn't fetch the season sheet ({e}); using the local copy.")
        try:
            form_responses.refresh()  # optional: only if FORM_RESPONSES_CSV_URL is set
        except Exception as e:
            print(f"Couldn't fetch form responses ({e}); using the last snapshot.")

    if season_sheet.missing_tabs():
        print(f"Note: no sheet tab registered yet for {', '.join(season_sheet.missing_tabs())} "
              "(config.TASTER_TAB_GIDS), so their notes can't be read.")

    db = load_notes_from_csv(participants=config.SCORED_PARTICIPANTS)
    ratings = get_participant_ratings(participants=config.SCORED_PARTICIPANTS)
    days = args.days or list(range(1, config.NUM_DAYS + 1))

    scored, waiting = [], {}
    for day in days:
        entries = db.get(day, {})
        if not entries:
            if args.days:
                waiting[day] = ["everyone"]
            continue
        ready, missing = day_status(entries, now=args.now or config.SEASON_OVER)
        if not ready:
            waiting[day] = missing
            continue
        result = score_one(day, entries, ratings)
        day_path(day).parent.mkdir(parents=True, exist_ok=True)
        day_path(day).write_text(json.dumps(result, indent=2, ensure_ascii=False))
        scored.append(result)

    for day, missing in waiting.items():
        print(f"Day {day}: waiting for {', '.join(missing)}.")
    explicit = set(args.days)
    for r in scored:
        if not explicit or r["day"] in explicit:
            print_day(r)

    outputs = season_report.rebuild()
    if outputs:
        print("\n" + season_report.standings_line() + "\nUpdated " + ", ".join(str(p) for p in outputs))


if __name__ == "__main__":
    main()
