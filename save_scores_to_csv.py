"""
Run the pipeline for all days and save one row of scores per day to analysis/daily_scores.csv.

Scores use config.SCORING_RULE; winners break ties on the closest single note.
Columns: day, <name>_vs_<source> for each scored participant and official source,
<source>_winner, pairwise_<a>_<b>, <name>_rating. Note: this calls the OpenAI API for every
note on every run (no caching yet), so it costs a little each time.
"""
import pandas as pd

import config
from app import process_tasting_notes
from load_csv_notes import load_notes_from_csv, get_participant_ratings, split_official_and_participants


def collect_all_scores(participants=None):
    participants = [p.lower() for p in (participants or config.SCORED_PARTICIPANTS)]
    db = load_notes_from_csv(participants=participants)
    ratings = get_participant_ratings(participants=participants)

    results = []
    for day in sorted(d for d in db if db[d]):
        official_messages, participants_messages = split_official_and_participants(db[day])
        if not official_messages or len(participants_messages) < 2:
            print(f"Day {day}: skipped (need an official source and 2+ participants)")
            continue
        print(f"Processing Day {day}...")

        scores_to_official, pairwise_scores, winners = process_tasting_notes(
            participants_messages, official_messages, verbose=False
        )

        row = {'day': day}
        for source in config.OFFICIAL_SOURCES:
            source_scores = scores_to_official.get(source, {})
            for p in participants:
                row[f'{p}_vs_{source.lower()}'] = source_scores.get(p.capitalize())
            row[f'{source.lower()}_winner'] = winners.get(source)
        for (a, b), score in pairwise_scores.items():
            row[f'pairwise_{a.lower()}_{b.lower()}'] = score
        if len(pairwise_scores) == 1:  # name used by the 2025 analysis scripts
            row['pairwise_agreement'] = next(iter(pairwise_scores.values()))
        for p in participants:
            row[f'{p}_rating'] = ratings.get(day, {}).get(p.capitalize())
        results.append(row)

    return pd.DataFrame(results)


if __name__ == '__main__':
    print(f"Collecting scores for {config.YEAR}...")
    df = collect_all_scores()

    config.ANALYSIS_DIR.mkdir(exist_ok=True)
    output_path = config.ANALYSIS_DIR / 'daily_scores.csv'
    df.to_csv(output_path, index=False)
    print(f"\nSaved scores to {output_path}")

    if df.empty:
        print("No scorable days yet.")
    else:
        print(f"\nTotal days: {len(df)}")
        for source in config.OFFICIAL_SOURCES:
            col = f'{source.lower()}_winner'
            if col in df:
                print(f"\n{source} winner counts:\n{df[col].value_counts()}")
        print("\n" + df.to_string(index=False))
