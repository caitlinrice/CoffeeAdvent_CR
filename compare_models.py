"""
Compare extraction models and scoring rules on a past season (default: 2025).

    .venv/bin/python compare_models.py                 # 2025, Shervin vs Caitlin
    .venv/bin/python compare_models.py data/onyx_advent_2025.csv

For every note (each participant + each official source, every day) it extracts descriptors with
each model in MODELS, embeds them, scores every participant against every official source under
each rule in scoring.RULES, and writes to analysis/model_comparison_<year>/:
    extractions.csv   raw text next to each model's descriptors
    scores.csv        one row per day x model x rule x source x participant
    report.html       side-by-side view + winner grid
All API calls go through api_cache, so re-running is free and gives identical results.
"""
import html
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

import config
import scoring
from load_csv_notes import load_notes_from_csv, split_official_and_participants
from openai_stuff import extract_tasting_notes_detailed, get_embeddings

MODELS = {
    "gpt-4o-mini": "gpt-4o-mini-2024-07-18",
    "haiku-5.5": "claude-haiku-5-5",
    "opus-5.5": "claude-opus-5-5",
}
# USD per million tokens (input, output), for the cost line in the report.
PRICES = {
    "gpt-4o-mini-2024-07-18": (0.15, 0.60),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-opus-5-5": (4.00, 20.00),
}
PARTICIPANTS = ["shervin", "caitlin"]


def extract_all(db):
    jobs = [(day, who, text, label, model)
            for day, entries in db.items() for who, text in entries.items()
            for label, model in MODELS.items()]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda j: extract_tasting_notes_detailed(j[2], j[4]), jobs))
    rows = []
    for (day, who, text, label, model), r in zip(jobs, results):
        rows.append({"day": day, "who": who, "raw": text, "model": label, "model_id": model,
                     "notes": [n for n in r["notes"] if n.strip()], "served_by": r["served_by"],
                     "input_tokens": r["input_tokens"], "output_tokens": r["output_tokens"]})
    return pd.DataFrame(rows)


def score_all(ex):
    all_notes = sorted({n for notes in ex["notes"] for n in notes})
    emb = dict(zip([n.lower() for n in all_notes], get_embeddings(all_notes)))
    lookup = {(r.day, r.who, r.model): r.notes for r in ex.itertuples()}

    rows = []
    for day in sorted(ex["day"].unique()):
        entries = {who: None for who in ex.loc[ex.day == day, "who"]}
        official, people = split_official_and_participants(entries)
        if len(people) < 2:
            continue
        for label in MODELS:
            a, b = sorted(people)[:2]
            pairs = [(p, s) for s in official for p in people] + [(a, b)]
            for who, ref in pairs:
                n1, n2 = lookup[(day, who, label)], lookup[(day, ref, label)]
                if not n1 or not n2:
                    continue
                sim = scoring.similarity_matrix([emb[n.lower()] for n in n1], [emb[n.lower()] for n in n2])
                for rule in scoring.RULES:
                    rows.append({"day": day, "model": label, "rule": rule,
                                 "reference": ref if ref in official else "pairwise",
                                 "participant": who, "score": scoring.score(sim, rule),
                                 "closest_note": scoring.closest_note(sim)})
    return pd.DataFrame(rows)


def winners(scores):
    """One row per day x model x rule x reference with the winner. Ties on score are broken by
    the closest single note (scoring.pick_winner); 'tie' only if that is equal too."""
    s = scores[scores.reference != "pairwise"]
    out = []
    for (day, model, rule, ref), g in s.groupby(["day", "model", "rule", "reference"]):
        if len(g) < 2:
            continue
        results = {r.participant: (r.score, r.closest_note) for r in g.itertuples()}
        out.append({"day": day, "model": model, "rule": rule, "reference": ref,
                    "winner": scoring.pick_winner(results),
                    "tiebreak_used": bool(g.score.nunique() == 1),
                    "margin": float(g.score.max() - g.score.min())})
    return pd.DataFrame(out)


def original_winners(year):
    path = config.ROOT / "archive" / str(year) / "analysis" / "daily_scores.csv"
    if not path.exists():
        return {}
    df = pd.read_csv(path)
    return {(int(r.day), src): getattr(r, f"{src.lower()}_winner")
            for r in df.itertuples() for src in config.OFFICIAL_SOURCES
            if isinstance(getattr(r, f"{src.lower()}_winner", None), str)}


# ---------------------------------------------------------------- report

CSS = """
:root { --bg:#fbfaf7; --fg:#22201c; --muted:#6b665d; --line:#e4e0d6; --card:#ffffff;
  --cait:#b4572e; --sherv:#2e6fb4; --tie:#8a8577; --hl:#fff3d6; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg:#1b1a17; --fg:#ece8df;
  --muted:#a39e92; --line:#38352f; --card:#24221e; --cait:#e58a5f; --sherv:#6aa6e8; --tie:#8a8577; --hl:#3a3220; } }
* { box-sizing:border-box } body { margin:0; background:var(--bg); color:var(--fg);
  font:15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
main { max-width:1100px; margin:0 auto; padding:24px 16px 64px }
h1 { font-size:26px; margin:0 0 4px } h2 { font-size:19px; margin:36px 0 8px } h3 { font-size:16px; margin:20px 0 6px }
p.lede, .muted { color:var(--muted) } .scroll { overflow-x:auto }
table { border-collapse:collapse; width:100%; margin:8px 0 } th, td { border-bottom:1px solid var(--line);
  padding:5px 8px; text-align:left; vertical-align:top } th { font-weight:600; font-size:13px; color:var(--muted) }
td.num { text-align:right; font-variant-numeric:tabular-nums }
.Caitlin { color:var(--cait); font-weight:600 } .Shervin { color:var(--sherv); font-weight:600 } .tie { color:var(--tie) }
td.changed { background:var(--hl) }
details { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:8px 12px; margin:8px 0 }
summary { cursor:pointer; font-weight:600 } .raw { font-style:italic; color:var(--muted) }
.chips span { display:inline-block; border:1px solid var(--line); border-radius:10px; padding:0 7px; margin:1px 2px; font-size:13px }
"""


def _who(name):
    return f'<span class="{html.escape(name)}">{html.escape(name)}</span>'


def build_report(ex, scores, win, orig, year, cost_lines):
    models, rules = list(MODELS), list(scoring.RULES)
    sources = list(config.OFFICIAL_SOURCES)
    parts = [f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' "
             f"content='width=device-width,initial-scale=1'><title>Model comparison {year}</title>"
             f"<style>{CSS}</style></head><body><main>",
             f"<h1>Extraction models × scoring rules, {year}</h1>",
             "<p class='lede'>Every note re-extracted by each model, then scored three ways. "
             "Highlighted cells disagree with the original result. Equal scores are broken by the "
             "single closest note. Extraction prompt: current version in openai_stuff.py "
             "(skips quality judgments and brewing comments).</p>"]

    # Summary table
    parts.append("<h2>Season totals</h2><div class='scroll'><table><tr><th>Model</th><th>Rule</th>")
    for src in sources:
        parts.append(f"<th>{src}: Caitlin–Shervin (ties)</th><th>days changed vs original</th>")
    parts.append("</tr>")
    parts.append(f"<tr><td>original {year}</td><td>current</td>")
    for src in sources:
        o = [v for (d, s), v in orig.items() if s == src]
        parts.append(f"<td class='num'>{o.count('Caitlin')}–{o.count('Shervin')}</td><td></td>")
    parts.append("</tr>")
    for m in models:
        for r in rules:
            parts.append(f"<tr><td>{m}</td><td>{r}</td>")
            for src in sources:
                w = win[(win.model == m) & (win.rule == r) & (win.reference == src)]
                c, s, t = (w.winner == "Caitlin").sum(), (w.winner == "Shervin").sum(), (w.winner == "tie").sum()
                changed = sum(1 for x in w.itertuples() if (x.day, src) in orig and orig[(x.day, src)] != x.winner)
                parts.append(f"<td class='num'>{c}–{s}" + (f" ({t})" if t else "") + f"</td><td class='num'>{changed}</td>")
            parts.append("</tr>")
    parts.append("</table></div>")

    # Descriptor counts
    ex = ex.assign(n=ex.notes.map(len))
    parts.append("<h2>How many descriptors each model pulls out</h2><table><tr><th>Model</th><th>Avg per note</th>"
                 "<th>Participants' notes</th><th>Official notes</th></tr>")
    for m in models:
        e = ex[ex.model == m]
        off = e[e.who.isin(sources)]
        ppl = e[~e.who.isin(sources)]
        parts.append(f"<tr><td>{m}</td><td class='num'>{e.n.mean():.1f}</td><td class='num'>{ppl.n.mean():.1f}</td>"
                     f"<td class='num'>{off.n.mean():.1f}</td></tr>")
    parts.append("</table>")
    parts.append("<p class='muted'>" + "<br>".join(cost_lines) + "</p>")

    # Winner grid per source
    for src in sources:
        parts.append(f"<h2>Daily winner vs {src}</h2><div class='scroll'><table><tr><th>Day</th><th>Original</th>")
        parts += [f"<th>{m}<br>{r}</th>" for m in models for r in rules]
        parts.append("</tr>")
        for day in sorted(win.day.unique()):
            o = orig.get((day, src), "")
            parts.append(f"<tr><td class='num'>{day}</td><td>{_who(o) if o else '–'}</td>")
            for m in models:
                for r in rules:
                    w = win[(win.day == day) & (win.model == m) & (win.rule == r) & (win.reference == src)]
                    if w.empty:
                        parts.append("<td>–</td>")
                        continue
                    name = w.winner.iloc[0]
                    cls = " class='changed'" if o and name != o else ""
                    parts.append(f"<td{cls}>{_who(name) if name != 'tie' else '<span class=tie>tie</span>'}</td>")
            parts.append("</tr>")
        parts.append("</table></div>")

    # Per-day detail
    parts.append("<h2>Day by day: what each model extracted</h2>")
    for day in sorted(ex.day.unique()):
        d = ex[ex.day == day]
        parts.append(f"<details><summary>Day {day}</summary>")
        for who in [w for w in ["Caitlin", "Shervin"] + sources if w in set(d.who)]:
            raw = d[d.who == who].raw.iloc[0]
            parts.append(f"<h3>{_who(who) if who in ('Caitlin','Shervin') else html.escape(who)}</h3>"
                         f"<p class='raw'>{html.escape(raw)}</p><table>")
            for m in models:
                notes = d[(d.who == who) & (d.model == m)].notes.iloc[0]
                chips = "".join(f"<span>{html.escape(n)}</span>" for n in notes)
                parts.append(f"<tr><th style='width:110px'>{m}</th><td class='chips'>{chips}</td></tr>")
            parts.append("</table>")
        sd = scores[(scores.day == day) & (scores.rule == "soft_f1")]
        if not sd.empty:
            parts.append("<p class='muted'>soft_f1 scores: " + "; ".join(
                f"{m}: " + ", ".join(f"{r.participant} vs {r.reference} {r.score:.2f}"
                                     for r in sd[sd.model == m].itertuples())
                for m in models) + "</p>")
        parts.append("</details>")
    parts.append("</main></body></html>")
    return "".join(parts)


def main(csv_path):
    year = int(re.search(r"(\d{4})", Path(csv_path).name).group(1))
    db = load_notes_from_csv(csv_path, participants=PARTICIPANTS)
    db = {d: e for d, e in db.items() if e}
    out_dir = config.ANALYSIS_DIR / f"model_comparison_{year}"
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Extracting {sum(len(e) for e in db.values())} notes x {len(MODELS)} models...")
    ex = extract_all(db)
    fallbacks = ex[ex.served_by.notna() & (ex.served_by != ex.model_id)]
    if not fallbacks.empty:
        print(f"WARNING: {len(fallbacks)} extractions were served by a different model:")
        print(fallbacks[["day", "who", "model_id", "served_by"]].to_string(index=False))

    cost_lines = []
    for label, model in MODELS.items():
        e = ex[ex.model == label]
        pin, pout = PRICES[model]
        usd = e.input_tokens.sum() / 1e6 * pin + e.output_tokens.sum() / 1e6 * pout
        cost_lines.append(f"{label}: {e.input_tokens.sum():,} in / {e.output_tokens.sum():,} out tokens "
                          f"≈ ${usd:.3f} for the whole season (first run; re-runs are cached and free)")
    print("\n".join(cost_lines))

    print("Embedding and scoring...")
    scores = score_all(ex)
    win = winners(scores)
    orig = original_winners(year)

    ex.assign(notes=ex.notes.map(", ".join)).pivot_table(
        index=["day", "who", "raw"], columns="model", values="notes", aggfunc="first"
    ).reset_index().to_csv(out_dir / "extractions.csv", index=False)
    scores.to_csv(out_dir / "scores.csv", index=False)
    win.to_csv(out_dir / "winners.csv", index=False)
    (out_dir / "report.html").write_text(build_report(ex, scores, win, orig, year, cost_lines))
    print(f"Wrote {out_dir}/report.html, extractions.csv, scores.csv, winners.csv")

    summary = win.groupby(["reference", "model", "rule"]).winner.value_counts().unstack(fill_value=0)
    print(summary.to_string())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else config.ROOT / "data" / "onyx_advent_2025.csv")
