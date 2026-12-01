"""
Google Form responses → the same {day: {Name: notes}} structure the rest of the pipeline uses.

    .venv/bin/python form_responses.py          # fetch, snapshot, and list what's in

The form (form/create_form.gs) writes one row per submission:
    Timestamp | Day | Who is submitting? | Tasting notes | Rating (0-10)
"Who" is a taster's name or "Official notes: Onyx" / "Official notes: Instagram". If the same
person submits twice for a day, the latest submission wins (that's how corrections work).
"""
import io
import os
import sys

import pandas as pd
import requests
from dotenv import load_dotenv

import config

load_dotenv(config.ROOT / ".env")

COLUMN_PREFIXES = {
    "timestamp": "timestamp",
    "day": "day",
    "who": "who",
    "notes": "tasting notes",
    "rating": "rating",
}


def source_url():
    return os.getenv("FORM_RESPONSES_CSV_URL", "").strip()


def refresh(url=None, snapshot=None):
    """Download the published responses CSV and save it as this season's snapshot.
    Returns the snapshot path, or None if no URL is configured. A local file path also works."""
    url = url or source_url()
    snapshot = snapshot or config.FORM_SNAPSHOT
    if not url:
        return None
    if url.startswith("http"):
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        text = response.content.decode("utf-8")
        if text.lstrip().lower().startswith("<!doctype html") or "<html" in text[:500].lower():
            raise RuntimeError("The form link returned a web page, not CSV. Use the 'Publish to web' "
                               "CSV link from form/README.md step 2.")
    else:
        text = open(url, encoding="utf-8").read()
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    snapshot.write_text(text, encoding="utf-8")
    return snapshot


def _canonical_who(value):
    v = str(value).strip()
    if v.lower().startswith("official notes:"):
        v = v.split(":", 1)[1].strip()
    for source in config.OFFICIAL_SOURCES:
        if v.lower() == source.lower():
            return source
    return v.capitalize()


def parse(text_or_path):
    """Parse a responses CSV into a tidy DataFrame (day, who, notes, rating, timestamp),
    keeping only the latest submission per (day, who)."""
    if isinstance(text_or_path, (str,)) and "\n" in text_or_path:
        df = pd.read_csv(io.StringIO(text_or_path))
    else:
        df = pd.read_csv(text_or_path)
    rename = {}
    for col in df.columns:
        low = str(col).strip().lower()
        for key, prefix in COLUMN_PREFIXES.items():
            if low.startswith(prefix) and key not in rename.values():
                rename[col] = key
                break
    df = df.rename(columns=rename)
    missing = {"day", "who", "notes"} - set(df.columns)
    if missing:
        raise ValueError(f"Form responses are missing columns {sorted(missing)}; found {list(df.columns)}")
    if "rating" not in df:
        df["rating"] = None
    if "timestamp" not in df:
        df["timestamp"] = None

    df = df[df["notes"].notna() & (df["notes"].astype(str).str.strip() != "")].copy()
    df["day"] = pd.to_numeric(df["day"], errors="coerce")
    df = df[df["day"].notna()]
    df["day"] = df["day"].astype(int)
    df["who"] = df["who"].map(_canonical_who)
    df["notes"] = df["notes"].astype(str).str.strip()
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    df["_order"] = range(len(df))
    df["_ts"] = pd.to_datetime(df["timestamp"], errors="coerce", dayfirst=False)
    df = df.sort_values(["_ts", "_order"], na_position="first")
    latest = df.groupby(["day", "who"], as_index=False).last()
    return latest[["day", "who", "notes", "rating", "timestamp"]].sort_values(["day", "who"]).reset_index(drop=True)


def load_snapshot(snapshot=None):
    """Tidy responses from the saved snapshot, or None if there isn't one."""
    snapshot = snapshot or config.FORM_SNAPSHOT
    if not snapshot.exists() or snapshot.stat().st_size == 0:
        return None
    return parse(snapshot)


if __name__ == "__main__":
    path = refresh()
    if path is None:
        print("FORM_RESPONSES_CSV_URL isn't set in .env, so showing the existing snapshot if there is one.")
    responses = load_snapshot()
    if responses is None or responses.empty:
        print("No form responses yet.")
        sys.exit(0)
    for day, g in responses.groupby("day"):
        print(f"Day {day}: " + ", ".join(
            f"{r.who}" + (f" ({r.rating:g})" if pd.notna(r.rating) else "") for r in g.itertuples()))
