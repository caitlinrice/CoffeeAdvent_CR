"""
Extract tasting notes from all 2025 data and save to CSV for manual inspection.
"""
import pandas as pd
from load_csv_notes import load_notes_from_csv
from openai_stuff import extract_tasting_notes

def extract_all_notes():
    """Extract tasting notes for Caitlin, Shervin, and Instagram notes, save to CSV."""

    # Load the raw notes from CSV
    db = load_notes_from_csv(participants=['shervin', 'caitlin'])

    # Also load the full CSV to get instagram_notes column
    csv_df = pd.read_csv('./data/onyx_advent_2025.csv')

    results = []

    for day in sorted(db.keys()):
        print(f"Processing Day {day}...")

        row_data = {'day': day}

        # Extract Onyx official notes
        if 'Onyx' in db[day]:
            onyx_raw = db[day]['Onyx']
            onyx_extracted = extract_tasting_notes(onyx_raw)
            row_data['onyx_raw'] = onyx_raw
            row_data['onyx_extracted'] = ', '.join(onyx_extracted.notes)
        else:
            row_data['onyx_raw'] = ''
            row_data['onyx_extracted'] = ''

        # Extract Shervin's notes
        if 'Shervin' in db[day]:
            shervin_raw = db[day]['Shervin']
            shervin_extracted = extract_tasting_notes(shervin_raw)
            row_data['shervin_raw'] = shervin_raw
            row_data['shervin_extracted'] = ', '.join(shervin_extracted.notes)
        else:
            row_data['shervin_raw'] = ''
            row_data['shervin_extracted'] = ''

        # Extract Caitlin's notes
        if 'Caitlin' in db[day]:
            caitlin_raw = db[day]['Caitlin']
            caitlin_extracted = extract_tasting_notes(caitlin_raw)
            row_data['caitlin_raw'] = caitlin_raw
            row_data['caitlin_extracted'] = ', '.join(caitlin_extracted.notes)
        else:
            row_data['caitlin_raw'] = ''
            row_data['caitlin_extracted'] = ''

        # Extract Instagram notes
        instagram_row = csv_df[csv_df['Day'] == day]
        if not instagram_row.empty and pd.notna(instagram_row.iloc[0]['instagram_notes']):
            instagram_raw = str(instagram_row.iloc[0]['instagram_notes'])
            if instagram_raw.strip() and instagram_raw.lower() != 'n/a':
                instagram_extracted = extract_tasting_notes(instagram_raw)
                row_data['instagram_raw'] = instagram_raw
                row_data['instagram_extracted'] = ', '.join(instagram_extracted.notes)
            else:
                row_data['instagram_raw'] = instagram_raw
                row_data['instagram_extracted'] = ''
        else:
            row_data['instagram_raw'] = ''
            row_data['instagram_extracted'] = ''

        results.append(row_data)
        print(f"  Onyx: {row_data['onyx_extracted']}")
        print(f"  Instagram: {row_data['instagram_extracted']}")
        print(f"  Shervin: {row_data['shervin_extracted']}")
        print(f"  Caitlin: {row_data['caitlin_extracted']}")
        print()

    # Create DataFrame and save to CSV
    df = pd.DataFrame(results)
    output_path = './analysis/extracted_notes_inspection.csv'
    df.to_csv(output_path, index=False)
    print(f"Saved extraction results to {output_path}")
    print(f"Total days processed: {len(results)}")

    return df

if __name__ == '__main__':
    df = extract_all_notes()
