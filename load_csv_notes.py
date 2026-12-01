import pandas as pd

import config


def _read_season_csv(csv_path):
    """Read a season sheet and normalise the day column.

    Older sheets (2025) have both `Day` and `day` columns plus Median/Mean summary rows;
    the 2026+ template has a single `day` column. Either way we return rows with an int `day`.
    """
    df = pd.read_csv(csv_path)
    day_col = 'Day' if 'Day' in df.columns else 'day'
    df['_day'] = pd.to_numeric(df[day_col], errors='coerce')
    return df[df['_day'].notna()].assign(_day=lambda d: d['_day'].astype(int))


LEGACY_COLUMN_NAMES = {'Filter type': 'filter_type', 'grind_size_µm': 'grind_size_um'}


def load_season_sheet(csv_path=None):
    """Season sheet as a DataFrame for analysis: one row per day with an int `day` column,
    2025-era column names mapped to the current template, and numeric price columns."""
    csv_path = csv_path or config.DATA_CSV
    df = _read_season_csv(csv_path).drop(columns=['Day', 'day'], errors='ignore')
    df = df.rename(columns={'_day': 'day', **LEGACY_COLUMN_NAMES})
    for col, new in [('onyx_box_price', 'box_price'), ('onyx_green_price', 'green_price')]:
        if col in df.columns:
            df[new] = pd.to_numeric(df[col].astype(str).str.replace('$', '', regex=False), errors='coerce')
    return df


def _has_text(value):
    return pd.notna(value) and str(value).strip() and str(value).strip().lower() != 'n/a'


def _form_overlay(csv_path, include_form):
    """Latest form responses for this season, if they apply to csv_path. None otherwise."""
    if include_form is None:
        include_form = str(csv_path) == str(config.DATA_CSV)
    if not include_form:
        return None
    import form_responses  # local import: only needed for the current season
    return form_responses.load_snapshot()


def _tab_overlay(csv_path, include_tabs):
    """{Taster: DataFrame(day, notes, rating)} from this season's per-taster tab snapshots, if they
    apply to csv_path. Empty dict otherwise."""
    if include_tabs is None:
        include_tabs = str(csv_path) == str(config.DATA_CSV)
    if not include_tabs:
        return {}
    import season_sheet  # local import: only needed for the current season
    return season_sheet.tab_snapshots()


def load_notes_from_csv(csv_path=None, participants=None, include_form=None):
    """
    Load tasting notes from the season CSV.

    Args:
        csv_path: Path to the CSV file (defaults to this season's sheet from config.py)
        participants: Lowercase participant names to include. Defaults to config.PARTICIPANTS.
        include_form: overlay this season's per-taster tab snapshots (config.SHEET_TABS_DIR) and
                      the optional Google Form snapshot. Defaults to True for the current
                      season's sheet, False for any other file. Tabs win over the Main Sheet.

    Returns:
        dict: db[day][Name] = notes_string, plus db[day][<official source>] for each
              entry in config.OFFICIAL_SOURCES that has notes (e.g. 'Onyx', 'Instagram').
              Days with no data at all are present with an empty dict.
    """
    csv_path = csv_path or config.DATA_CSV
    df = _read_season_csv(csv_path)
    participants = [p.lower() for p in (participants or config.PARTICIPANTS)]

    db = {}
    for _, row in df.iterrows():
        day = row['_day']
        db[day] = {}

        for participant in participants:
            notes_col = f'{participant}_notes'
            if notes_col in df.columns and _has_text(row[notes_col]):
                db[day][participant.capitalize()] = str(row[notes_col])

        for source_name, col in config.OFFICIAL_SOURCES.items():
            if col in df.columns and _has_text(row[col]):
                db[day][source_name] = str(row[col])

    names = {p.capitalize() for p in participants}
    for taster, tab in _tab_overlay(csv_path, include_form).items():
        if taster in names:
            for r in tab.itertuples():
                if r.notes and r.notes.lower() != "nan":
                    db.setdefault(r.day, {})[taster] = r.notes

    form = _form_overlay(csv_path, include_form)
    if form is not None:
        allowed = names | set(config.OFFICIAL_SOURCES)
        for r in form.itertuples():
            if r.who in allowed:
                db.setdefault(r.day, {})[r.who] = r.notes

    return db


def get_participant_ratings(csv_path=None, participants=None, include_form=None):
    """
    Load participant ratings from the season CSV.

    Returns:
        dict: ratings[day][Name] = rating (float)
    """
    csv_path = csv_path or config.DATA_CSV
    df = _read_season_csv(csv_path)
    participants = [p.lower() for p in (participants or config.PARTICIPANTS)]

    ratings = {}
    for _, row in df.iterrows():
        day = row['_day']
        ratings[day] = {}
        for participant in participants:
            rating_col = f'{participant}_rating'
            if rating_col in df.columns and pd.notna(row[rating_col]):
                ratings[day][participant.capitalize()] = float(row[rating_col])

    names = {p.capitalize() for p in participants}
    for taster, tab in _tab_overlay(csv_path, include_form).items():
        if taster in names:
            for r in tab.itertuples():
                if pd.notna(r.rating):
                    ratings.setdefault(r.day, {})[taster] = float(r.rating)

    form = _form_overlay(csv_path, include_form)
    if form is not None:
        for r in form.itertuples():
            if r.who in names and pd.notna(r.rating):
                ratings.setdefault(r.day, {})[r.who] = float(r.rating)

    return ratings


def split_official_and_participants(day_entries):
    """Split one day's db entry into (official_messages, participants_messages)."""
    official = {k: v for k, v in day_entries.items() if k in config.OFFICIAL_SOURCES}
    participants = {k: v for k, v in day_entries.items() if k not in config.OFFICIAL_SOURCES}
    return official, participants


if __name__ == '__main__':
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else config.DATA_CSV
    print(f"Loading {path}")
    db = load_notes_from_csv(path)
    filled = [d for d in sorted(db) if db[d]]
    print(f"{len(db)} day rows, {len(filled)} with any notes: {filled}")
    for day in filled[:3]:
        print(f"\nDay {day}:")
        for person, notes in db[day].items():
            print(f"  {person}: {notes[:60]}...")

    ratings = get_participant_ratings(path)
    for day in filled[:3]:
        print(f"\nDay {day} ratings: {ratings[day]}")
