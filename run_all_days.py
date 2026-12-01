"""
Run the coffee tasting comparison pipeline for every day in the season CSV that has data.

    python run_all_days.py            # summary output
    python run_all_days.py --verbose  # include note-by-note matching
"""
import sys

import config
from app import run_local_demo
from load_csv_notes import load_notes_from_csv


def run_all_days(verbose=False):
    db = load_notes_from_csv(participants=config.SCORED_PARTICIPANTS)
    available_days = sorted(day for day in db if db[day])

    print(f"{config.YEAR}: found data for {len(available_days)} days: {available_days}")

    for day in available_days:
        print(f"\n{'='*80}\nDAY {day}\n{'='*80}")
        print("Available: " + ", ".join(sorted(db[day])))
        run_local_demo(day=day, verbose=verbose)

    print(f"\n{'='*80}\nCompleted processing {len(available_days)} days\n{'='*80}")


if __name__ == '__main__':
    run_all_days(verbose='--verbose' in sys.argv or '-v' in sys.argv)
