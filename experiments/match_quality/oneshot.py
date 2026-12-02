"""Method D: the one-shot judge. One Claude call per taster-day, straight from the raw note, with no
extraction step. Compared with today's matching and the Claude judge (C) on:

  1. day level: daily winners vs the answer key, and how closely taster-day scores track it
  2. known bad pairs: does D give the Onyx flavor zero credit from the bad phrase
  3. extraction drift: D's flavor list vs today's extraction

Writes analysis/match_quality/report_oneshot.md (gitignored). All calls cached.
Run: .venv/bin/python -m experiments.match_quality.oneshot
"""
import json
from collections import Counter

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import scoring
from experiments.match_quality import methods
from experiments.match_quality.evaluate import (EXPECTED_KNOWN, exact_rule, human_labels, identical_ids,
                                                model_label_summary, reference, season_metrics, season_scores)
from experiments.match_quality.labels import KNOWN_BAD, PRICES
from experiments.match_quality.pairs import OUT, norm, season_notes


def oneshot_scores(cells, keys):
    """{(season, day): {taster: (score, closest)}} from D's per-cell credits; a taster with no flavors scores 0."""
    out = {}
    for (season, day), tasters in keys.items():
        res = {}
        for taster in tasters:
            t = cells[(cells.season == season) & (cells.day == day) & (cells.taster == taster)]
            if t.empty:
                res[taster] = (0.0, 0.0)
                continue
            rows, cols = list(dict.fromkeys(t.i)), list(dict.fromkeys(t.onyx_flavor))
            M = np.zeros((len(rows), len(cols)))
            for r in t.itertuples():
                M[rows.index(r.i), cols.index(r.onyx_flavor)] = r.credit
            res[taster] = (scoring.score(M, "soft_f2", threshold=0), scoring.closest_note(M))
        out[(season, day)] = res
    return out


def score_fit(scores, ref_scores):
    a = [ref_scores[k][t][0] for k in ref_scores for t in ref_scores[k]]
    b = [scores[k][t][0] for k in ref_scores for t in ref_scores[k]]
    return float(np.mean(np.abs(np.subtract(a, b)))), float(spearmanr(a, b).statistic)


def known_bad_d(flavors, cells, occ, extra_keys):
    """For each known bad pair, the taster-days that wrote it; D is right if no flavor of its built
    from that phrase gets credit for that Onyx flavor beyond what the rubric allows."""
    hits = []
    for t, o in KNOWN_BAD:
        days = occ[(occ.taster_flavor.map(norm) == t) & (occ.onyx_flavor.map(norm) == o)][["season", "day", "taster"]]
        days = days.drop_duplicates().itertuples(index=False)
        for season, day, taster in list(days) + [k for k in extra_keys if (t, o) == ("cherry tomato", "cherry")]:
            f = flavors[(flavors.season == season) & (flavors.day == day) & (flavors.taster == taster)]
            mine = f[[t in norm(x) or norm(x) in t for x in f.flavor]]
            c = cells.merge(mine[["season", "day", "taster", "i"]])
            c = c[c.onyx_flavor.map(norm) == o]
            worst = c.credit.max() if len(c) else 0.0
            ok = {"unrelated": 0.0, "family": 0.5}
            allowed = max(ok[g] for g in EXPECTED_KNOWN[(t, o)])
            hits.append({"pair": f"{t} / {o}", "season": season, "day": day, "d_phrases": "; ".join(mine.flavor),
                         "credit": worst, "right": worst <= allowed})
    return pd.DataFrame(hits)


def main():
    pairs = pd.read_csv(OUT / "pairs.csv")
    occ = pd.read_csv(OUT / "occurrences.csv")
    summary = model_label_summary(pairs)
    ref = exact_rule(reference(pairs, summary, human_labels()), identical_ids(pairs))
    key_credit = ref.set_index("pair_key").credit.to_dict()
    ref_scores = season_scores(occ, lambda r: key_credit.get(r.pair_key, 0.0))

    # D's input: every scored taster-day's raw note, and the same Onyx flavor list the other methods use
    raw = season_notes()
    days, keys = [], {}
    for (season, day), d in occ.groupby(["season", "day"], sort=True):
        onyx = list(dict.fromkeys(d.onyx_flavor))
        keys[(season, day)] = sorted(set(d.taster))
        for taster in keys[(season, day)]:
            days.append((season, day, taster, raw[(season, day)][taster], onyx))
    extra_keys = []
    day1 = OUT.parent / "season_2026" / "days" / "day_01.json"
    if day1.exists():   # the 2026 taster-day that wrote "cherry tomato"
        d = json.loads(day1.read_text())
        for taster, notes in d["extracted"].items():
            if taster != "Onyx" and any(norm(x) == "cherry tomato" for x in notes):
                days.append((2026, 1, taster, d["raw"][taster], d["extracted"]["Onyx"]))
                extra_keys.append((2026, 1, taster))

    print(f"method D: {len(days)} taster-days...")
    flavors, cells, usage = methods.oneshot_judge(days)
    flavors.to_csv(OUT / "oneshot_flavors.csv", index=False)
    D_scores = oneshot_scores(cells, keys)

    print("method C (cached)...")
    C_occ, _, C_usage = methods.claude_judge(occ)
    same_text = C_occ.taster_flavor.map(norm) == C_occ.onyx_flavor.map(norm)
    C_occ.loc[same_text, "credit"] = 1.0
    cc = C_occ.set_index(["season", "day", "taster", "taster_flavor", "onyx_flavor"]).credit.to_dict()
    C_scores = season_scores(occ, lambda r: cc.get((r.season, r.day, r.taster, r.taster_flavor, r.onyx_flavor), 0.0))
    base_scores = season_scores(occ, lambda r: r.closeness, threshold=0.5)

    c_in, c_out, c_cached = PRICES["claude-opus-5-5"]

    def per_taster_day(u):
        return (u.input_tokens * c_in + u.cached_tokens * c_cached + u.output_tokens * c_out).sum() / 1e6 / len(u)

    rows = []
    for name, sc, cost in (("Today's matching", base_scores, 0.0),
                           ("Claude as judge (C)", C_scores, per_taster_day(C_usage) * 5),
                           ("One-shot judge (D)", D_scores, per_taster_day(usage) * 5)):
        sm = season_metrics(sc, ref_scores)
        mae, rho = score_fit(sc, ref_scores)
        rows.append((name, sm, mae, rho, cost))

    kb = known_bad_d(flavors, cells, occ, extra_keys)

    # extraction drift, on the 2024-25 taster-days
    ext = occ.groupby(["season", "day", "taster"]).taster_flavor.agg(lambda s: {norm(x) for x in s})
    drift = []
    for (season, day, taster), mine in ext.items():
        f = flavors[(flavors.season == season) & (flavors.day == day) & (flavors.taster == taster)]
        dset = {norm(x) for x in f.flavor}
        drift.append({"n_ext": len(mine), "n_d": len(dset), "shared": len(mine & dset),
                      "only_ext": sorted(mine - dset), "only_d": sorted(dset - mine)})
    drift = pd.DataFrame(drift)
    only_ext = Counter(x for xs in drift.only_ext for x in xs)
    only_d = Counter(x for xs in drift.only_d for x in xs)

    # disagreements on winners, D vs key
    flips = []
    for k, res in ref_scores.items():
        w_ref, w_d, w_c = (scoring.pick_winner(x) for x in (res, D_scores[k], C_scores[k]))
        if w_d != w_ref:
            flips.append(f"{k[0]} day {k[1]}: key {w_ref}, D {w_d}, C {w_c}")

    L = ["# Method D, the one-shot judge: results\n",
         "> **PROVISIONAL.** The answer key is built on today's extracted flavors and mostly model labels, "
         "which favors C (it grades exactly those flavors). D picks its own flavors, so some disagreement with "
         "the key is extraction, not grading.\n",
         "## Day level\n",
         "| Method | Daily winners matching | Mean score gap | Score correlation | Cost per day |",
         "|---|---|---|---|---|"]
    for name, sm, mae, rho, cost in rows:
        L.append(f"| {name} | {sm['winners']} of {sm['days']} | {mae:.3f} | {rho:.2f} | "
                 f"{'~$0' if cost < 0.001 else f'${cost:.3f}'} |")
    L.append("\nScore gap: mean absolute difference from the answer key's soft-F2 score per taster-day (0-1). "
             "Score correlation: Spearman across all taster-days. Cost per day assumes 5 tasters.\n")
    L.append("Days where D's winner differs from the key's:\n")
    L += [f"- {x}" for x in flips] or ["- none"]

    L.append(f"\n## Known bad pairs\n\nRight: {int(kb.right.sum())} of {len(kb)} taster-days.\n")
    L.append("| Pair | Season | Day | D's phrase(s) | Credit to the Onyx flavor | Right |")
    L.append("|---|---|---|---|---|---|")
    for r in kb.itertuples():
        L.append(f"| {r.pair} | {r.season} | {r.day} | {r.d_phrases or "(none)"} | {r.credit:g} | {'yes' if r.right else 'no'} |")

    L.append("\n## Extraction drift (2024-25)\n")
    L.append(f"- Taster-days: {len(drift)}. Flavors per taster-day: today's extraction {drift.n_ext.mean():.1f}, "
             f"D {drift.n_d.mean():.1f}.")
    L.append(f"- Exact-text overlap: {drift.shared.sum()} of {drift.n_ext.sum()} extracted flavors "
             f"({drift.shared.sum() / drift.n_ext.sum():.0%}) also appear in D's list.")
    L.append(f"- D's quotes found word for word in the note: {flavors.quote_found.mean():.0%} "
             f"({int((~flavors.quote_found).sum())} not found).")
    L.append(f"- Most common in extraction but not D: {', '.join(f'{k} ({v})' for k, v in only_ext.most_common(12))}.")
    L.append(f"- Most common in D but not extraction: {', '.join(f'{k} ({v})' for k, v in only_d.most_common(12))}.")
    nf = flavors[~flavors.quote_found].head(8)
    if len(nf):
        L.append("- Quotes not found: " + "; ".join(f"{r.flavor} ← \"{r.quote}\"" for r in nf.itertuples()) + ".")
    (OUT / "report_oneshot.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
