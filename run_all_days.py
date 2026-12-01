"""
Run the coffee tasting comparison pipeline for all available days.
"""
import sys
from app import run_local_demo
from load_csv_notes import load_notes_from_csv
import pandas as pd

def run_all_days(verbose=False, save_results=True):
    """
    Run the pipeline for all days with data.

    Args:
        verbose: If True, print detailed matching information
        save_results: If True, save summary results to CSV
    """
    # Load notes to find which days have data
    db = load_notes_from_csv(participants=['shervin', 'caitlin'])

    # Filter out empty days (days with no data)
    available_days = sorted([day for day in db.keys() if len(db[day]) > 0])

    print(f"Found data for {len(available_days)} days: {available_days}")
    print("="*80)

    all_results = []

    for day in available_days:
        print(f"\n{'='*80}")
        print(f"DAY {day}")
        print(f"{'='*80}\n")

        # Check what data we have for this day
        has_onyx = 'Onyx' in db[day]
        has_instagram = 'Instagram' in db[day]
        has_shervin = 'Shervin' in db[day]
        has_caitlin = 'Caitlin' in db[day]

        print(f"Available data: Onyx={has_onyx}, Instagram={has_instagram}, Shervin={has_shervin}, Caitlin={has_caitlin}")

        # Run the pipeline
        run_local_demo(day=day, verbose=verbose)

        # Store results if we want to save them
        # Note: Would need to modify run_local_demo to return values for this

        print("\n")

    print("="*80)
    print(f"Completed processing all {len(available_days)} days")
    print("="*80)

if __name__ == '__main__':
    # Check if user wants verbose output
    verbose = '--verbose' in sys.argv or '-v' in sys.argv

    run_all_days(verbose=verbose)
