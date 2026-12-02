"""Step 2: build the (taster flavor, Onyx flavor) pairs for 2024 and 2025.

Extraction and embeddings go through the season pipeline's cached calls (Opus 5.5 low effort,
text-embedding-3-large), so this matches how days are scored and re-runs are free.

Writes to analysis/match_quality/ (gitignored):
  occurrences.csv  one row per (season, day, taster, taster flavor, Onyx flavor) with closeness
  pairs.csv        one row per unique (taster flavor, Onyx flavor), with candidate flag

Run: .venv/bin/python -m experiments.match_quality.pairs
"""
import importlib.util
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from load_csv_notes import load_notes_from_csv
from openai_stuff import extract_tasting_notes, get_embeddings

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "analysis" / "match_quality"
NOTES_2024 = ROOT.parent / "CoffeeAdvent" / "daily_notes.py"   # Ben's original repo, 2024 notes
CSV_2025 = ROOT / "data" / "onyx_advent_2025.csv"
TASTERS_2025 = ["shervin", "caitlin", "ash", "kelly"]
CANDIDATE_MIN = 0.35
BELOW_SAMPLE = 100
SEED = 2026


def norm(text):
    return " ".join(str(text).lower().split())


def season_notes():
    """{(season, day): {name: text}} with 'Onyx' as the official notes."""
    spec = importlib.util.spec_from_file_location("daily_notes_2024", NOTES_2024)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    days = {}
    for day, entries in mod.get_manual_notes().items():
        entries = {k: v for k, v in entries.items() if str(v).strip()}
        if "Onyx" in entries and len(entries) > 1:
            days[(2024, day)] = entries
    for day, entries in load_notes_from_csv(CSV_2025, participants=TASTERS_2025).items():
        entries = {k: v for k, v in entries.items() if k != "Instagram"}
        if "Onyx" in entries and len(entries) > 1:
            days[(2025, int(day))] = entries
    return days


def extract_all(days):
    texts = sorted({t for entries in days.values() for t in entries.values()})
    with ThreadPoolExecutor(8) as pool:
        found = dict(zip(texts, pool.map(lambda t: [n for n in extract_tasting_notes(t).notes if n.strip()], texts)))
    return found


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    days = season_notes()
    descriptors = extract_all(days)
    all_notes = sorted({n for ns in descriptors.values() for n in ns})
    emb = dict(zip(all_notes, get_embeddings(all_notes)))

    rows = []
    for (season, day), entries in sorted(days.items()):
        onyx = descriptors[entries["Onyx"]]
        for taster, text in entries.items():
            if taster == "Onyx":
                continue
            for mine in descriptors[text]:
                for ref in onyx:
                    a, b = np.asarray(emb[mine]), np.asarray(emb[ref])
                    rows.append({"season": season, "day": day, "taster": taster,
                                 "taster_flavor": mine, "onyx_flavor": ref,
                                 "closeness": float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))})
    occ = pd.DataFrame(rows)
    occ["pair_key"] = occ.taster_flavor.map(norm) + " || " + occ.onyx_flavor.map(norm)
    occ.to_csv(OUT / "occurrences.csv", index=False)

    pairs = (occ.groupby("pair_key")
             .agg(taster_flavor=("taster_flavor", lambda s: norm(s.iloc[0])),
                  onyx_flavor=("onyx_flavor", lambda s: norm(s.iloc[0])),
                  closeness=("closeness", "max"),
                  n_occurrences=("closeness", "size"),
                  seasons=("season", lambda s: ",".join(map(str, sorted(set(s))))))
             .reset_index())
    pairs["season"] = pairs.seasons.map(lambda s: int(s.split(",")[0]))
    above = pairs.closeness >= CANDIDATE_MIN
    below = pairs.index[~above].tolist()
    sample = set(random.Random(SEED).sample(below, min(BELOW_SAMPLE, len(below))))
    pairs["candidate"] = above | pairs.index.isin(sample)
    pairs["below_sample"] = pairs.index.isin(sample)
    pairs["pair_id"] = [f"p{i:04d}" for i in range(len(pairs))]
    pairs.to_csv(OUT / "pairs.csv", index=False)

    n_notes = {s: sum(len(e) - 1 for (ss, _), e in days.items() if ss == s) for s in (2024, 2025)}
    n_days = {s: sum(1 for (ss, _) in days if ss == s) for s in (2024, 2025)}
    print(f"days: {n_days}  taster notes: {n_notes}")
    print(f"occurrences: {len(occ)}  unique pairs: {len(pairs)}  "
          f">= {CANDIDATE_MIN}: {int(above.sum())}  candidates: {int(pairs.candidate.sum())}")
    print(occ.groupby("season").size().rename("occurrences").to_string())
    return occ, pairs


if __name__ == "__main__":
    build()
