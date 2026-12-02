"""
Download the season's Google Sheet ("Onyx Coffee 2026") for scoring.

    .venv/bin/python season_sheet.py      # fetch, then show which days have notes from whom (names only)

Layout (see config.py): each taster has their own tab with Day / "<Name> Notes" / "<Name> Rating"
columns, and the "Main Sheet" tab holds onyx_notes, instagram_notes and coffee details.

Setup: in the sheet, File > Share > Publish to web > **Entire document**, **Comma-separated values
(.csv)** > Publish, then put the link in .env as SEASON_SHEET_PUBLISHED_URL. Any of the sheet's
publish links works; the tab is picked with gid=... from config.SHEET_MAIN_GID and
config.TASTER_TAB_GIDS. Anyone with the link can read the sheet, so keep it out of git.
"""
import io
import os
import re
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

import config

load_dotenv(config.ROOT / ".env")


def published_base():
    """The sheet's publish-to-web base URL (…/pub), or '' if not configured."""
    url = (os.getenv("SEASON_SHEET_PUBLISHED_URL") or os.getenv("SEASON_SHEET_CSV_URL") or "").strip()
    return url.split("?")[0] if url else ""


def tab_url(gid, base=None):
    base = base if base is not None else published_base()
    return f"{base}?gid={gid}&single=true&output=csv"


def _download(source):
    if re.match(r"https?://", source):
        response = requests.get(source, timeout=30)
        response.raise_for_status()
        text = response.content.decode("utf-8")
    else:
        text = open(source, encoding="utf-8").read()
    if "<html" in text[:1000].lower():
        raise RuntimeError("The sheet link returned a web page, not CSV. Publish the entire document as "
                           "'Comma-separated values (.csv)' (File > Share > Publish to web).")
    return text


def _columns(text):
    return [str(c).strip() for c in pd.read_csv(io.StringIO(text), nrows=0).columns]


def refresh(base=None, main_source=None, tab_sources=None):
    """Download the Main Sheet to config.DATA_CSV and each taster tab to config.SHEET_TABS_DIR.

    `main_source` / `tab_sources` ({taster: path or URL}) override the published link, for tests.
    Returns {"main": path, "tabs": {taster: path}}, or None if nothing is configured. Never
    overwrites a local snapshot with something that isn't the expected tab."""
    base = base if base is not None else published_base()
    if main_source is None and not base:
        return None
    main_source = main_source or tab_url(config.SHEET_MAIN_GID, base)
    if tab_sources is None:
        tab_sources = {t: tab_url(gid, base) for t, gid in config.TASTER_TAB_GIDS.items()}

    main_text = _download(main_source)
    lower = {c.lower() for c in _columns(main_text)}
    if "day" not in lower or "onyx_notes" not in lower:
        raise RuntimeError(f"Expected the 'Main Sheet' tab (gid {config.SHEET_MAIN_GID}) with day and onyx_notes "
                           "columns. Check config.SHEET_MAIN_GID.")

    tab_texts = {}
    for taster, source in tab_sources.items():
        text = _download(source)
        cols = [c.lower() for c in _columns(text)]
        if not any("note" in c for c in cols) or "day" not in cols:
            raise RuntimeError(f"The tab for {taster} doesn't have Day and Notes columns. "
                               f"Check its gid in config.TASTER_TAB_GIDS.")
        tab_texts[taster] = text

    config.DATA_CSV.parent.mkdir(parents=True, exist_ok=True)
    config.DATA_CSV.write_text(main_text, encoding="utf-8")
    config.SHEET_TABS_DIR.mkdir(parents=True, exist_ok=True)
    paths = {}
    for taster, text in tab_texts.items():
        path = config.SHEET_TABS_DIR / f"{taster.lower()}.csv"
        path.write_text(text, encoding="utf-8")
        paths[taster] = path
    return {"main": config.DATA_CSV, "tabs": paths}


def _note_label(header, taster):
    """'Shervin Notes Smell' -> 'Smell', 'Shervins Notes Taste' -> 'Taste', 'Ash Notes' -> ''."""
    name = taster.lower()
    words = [w for w in str(header).split()
             if "note" not in w.lower() and not w.lower().strip("'’").rstrip("s").startswith(name)
             and w.lower().strip("'’") not in (name, name + "s")]
    return " ".join(words).strip()


def read_tab(path, taster=None):
    """A taster tab snapshot as DataFrame(day, notes, rating), rows with a numeric day only.
    Columns are found by header: 'Day', every header containing 'note', and the first containing
    'rating'. Several notes columns (e.g. Shervin's "Notes Smell" / "Notes Taste") are combined as
    "Smell: ... Taste: ...", the format he used in 2025."""
    taster = taster or Path(path).stem
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    cols = {c: str(c).strip().lower() for c in df.columns}
    day = next((c for c, l in cols.items() if l == "day"), None)
    note_cols = [c for c, l in cols.items() if "note" in l]
    rating = next((c for c, l in cols.items() if "rating" in l), None)
    if day is None or not note_cols:
        return pd.DataFrame(columns=["day", "notes", "rating"])

    def combine(row):
        parts = [(_note_label(c, taster), str(row[c]).strip()) for c in note_cols]
        parts = [(label, text) for label, text in parts if text]
        if len(note_cols) == 1 or len(parts) <= 1 and not (parts and parts[0][0]):
            return parts[0][1] if parts else ""
        return " ".join(f"{label}: {text}" if label else text for label, text in parts)

    out = pd.DataFrame({
        "day": pd.to_numeric(df[day], errors="coerce"),
        "notes": df.apply(combine, axis=1) if len(df) else pd.Series(dtype=str),
        "rating": pd.to_numeric(df[rating], errors="coerce") if rating else None,
    })
    return out[out["day"].notna()].assign(day=lambda d: d["day"].astype(int))


def tab_snapshots():
    """{Taster name: tidy DataFrame} for every saved tab snapshot of this season."""
    folder = config.SHEET_TABS_DIR
    if not folder.exists():
        return {}
    return {p.stem.capitalize(): read_tab(p, p.stem) for p in sorted(folder.glob("*.csv"))}


def missing_tabs():
    """Scored tasters with no tab registered in config.TASTER_TAB_GIDS."""
    return [p.capitalize() for p in config.SCORED_PARTICIPANTS if p not in config.TASTER_TAB_GIDS]


if __name__ == "__main__":
    from load_csv_notes import load_notes_from_csv
    result = refresh()
    if result is None:
        print("SEASON_SHEET_PUBLISHED_URL isn't set in .env; using the local copies.")
    else:
        print(f"Fetched Main Sheet and tabs: {', '.join(result['tabs'])}")
    if missing_tabs():
        print(f"No tab registered yet for: {', '.join(missing_tabs())} (add their gid to config.TASTER_TAB_GIDS).")
    db = load_notes_from_csv()
    for day in sorted(d for d in db if db[d]):
        print(f"Day {day}: " + ", ".join(sorted(db[day])))
