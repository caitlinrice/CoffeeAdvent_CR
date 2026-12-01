"""
Extract tasting notes (via the LLM) for every person and official source in the season CSV
and save raw vs. extracted side by side to analysis/extracted_notes_inspection.csv,
so you can eyeball whether the extraction prompt is behaving.
"""
import pandas as pd

import config
from load_csv_notes import load_notes_from_csv
from openai_stuff import extract_tasting_notes


def extract_all_notes(participants=None):
    db = load_notes_from_csv(participants=participants or config.SCORED_PARTICIPANTS)

    results = []
    for day in sorted(d for d in db if db[d]):
        print(f"Processing Day {day}...")
        row = {'day': day}
        for who, raw in db[day].items():
            extracted = ', '.join(extract_tasting_notes(raw).notes)
            row[f'{who.lower()}_raw'] = raw
            row[f'{who.lower()}_extracted'] = extracted
            print(f"  {who}: {extracted}")
        results.append(row)

    df = pd.DataFrame(results)
    config.ANALYSIS_DIR.mkdir(exist_ok=True)
    output_path = config.ANALYSIS_DIR / 'extracted_notes_inspection.csv'
    df.to_csv(output_path, index=False)
    print(f"Saved extraction results to {output_path} ({len(results)} days)")
    return df


if __name__ == '__main__':
    extract_all_notes()
