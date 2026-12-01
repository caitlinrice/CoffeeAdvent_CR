"""
Run the pipeline for all days and save scores to CSV.
"""
import pandas as pd
from app import run_local_demo, process_tasting_notes
from load_csv_notes import load_notes_from_csv, get_participant_ratings

def collect_all_scores():
    """Run pipeline for all days and collect scores into a DataFrame."""

    # Load notes
    db = load_notes_from_csv(participants=['shervin', 'caitlin'])
    ratings = get_participant_ratings()

    # Filter to days with data
    available_days = sorted([day for day in db.keys() if len(db[day]) > 0])

    results = []

    for day in available_days:
        print(f"Processing Day {day}...")

        # Separate official sources from participants
        official_sources = ['Onyx', 'Instagram']
        official_messages = {}
        participants_messages = {}

        for key, value in db[day].items():
            if key in official_sources:
                official_messages[key] = value
            else:
                participants_messages[key] = value

        # Skip if no participants or no official sources
        if not participants_messages or not official_messages:
            continue

        # Run the pipeline (verbose=False to suppress output)
        scores_to_official, pairwise_scores = process_tasting_notes(
            participants_messages, official_messages, verbose=False
        )

        # Build row data
        row = {'day': day}

        # Scores to Onyx
        if 'Onyx' in scores_to_official:
            row['shervin_vs_onyx'] = scores_to_official['Onyx'].get('Shervin', None)
            row['caitlin_vs_onyx'] = scores_to_official['Onyx'].get('Caitlin', None)
            # Winner
            if row['shervin_vs_onyx'] and row['caitlin_vs_onyx']:
                row['onyx_winner'] = 'Shervin' if row['shervin_vs_onyx'] > row['caitlin_vs_onyx'] else 'Caitlin'
        else:
            row['shervin_vs_onyx'] = None
            row['caitlin_vs_onyx'] = None
            row['onyx_winner'] = None

        # Scores to Instagram
        if 'Instagram' in scores_to_official:
            row['shervin_vs_instagram'] = scores_to_official['Instagram'].get('Shervin', None)
            row['caitlin_vs_instagram'] = scores_to_official['Instagram'].get('Caitlin', None)
            # Winner
            if row['shervin_vs_instagram'] and row['caitlin_vs_instagram']:
                row['instagram_winner'] = 'Shervin' if row['shervin_vs_instagram'] > row['caitlin_vs_instagram'] else 'Caitlin'
        else:
            row['shervin_vs_instagram'] = None
            row['caitlin_vs_instagram'] = None
            row['instagram_winner'] = None

        # Pairwise agreement
        pair_key = ('Shervin', 'Caitlin')
        if pair_key in pairwise_scores:
            row['pairwise_agreement'] = pairwise_scores[pair_key]
        else:
            # Try reverse order
            pair_key = ('Caitlin', 'Shervin')
            row['pairwise_agreement'] = pairwise_scores.get(pair_key, None)

        # Add ratings from CSV
        if day in ratings:
            row['shervin_rating'] = ratings[day].get('Shervin', None)
            row['caitlin_rating'] = ratings[day].get('Caitlin', None)
        else:
            row['shervin_rating'] = None
            row['caitlin_rating'] = None

        results.append(row)

    # Create DataFrame
    df = pd.DataFrame(results)

    # Reorder columns
    column_order = [
        'day',
        'shervin_vs_onyx', 'caitlin_vs_onyx', 'onyx_winner',
        'shervin_vs_instagram', 'caitlin_vs_instagram', 'instagram_winner',
        'pairwise_agreement',
        'shervin_rating', 'caitlin_rating'
    ]
    df = df[column_order]

    return df

if __name__ == '__main__':
    print("Collecting scores for all days...")
    df = collect_all_scores()

    # Save to CSV
    output_path = './analysis/daily_scores.csv'
    df.to_csv(output_path, index=False)
    print(f"\nSaved scores to {output_path}")

    # Print summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"\nTotal days: {len(df)}")
    print(f"\nOnyx Winner Counts:")
    print(df['onyx_winner'].value_counts())
    print(f"\nInstagram Winner Counts:")
    print(df['instagram_winner'].value_counts())
    print(f"\nAverage Pairwise Agreement: {df['pairwise_agreement'].mean():.4f}")

    # Show the table
    print("\n" + "="*80)
    print("DAILY SCORES TABLE")
    print("="*80)
    print(df.to_string(index=False))
