"""Steps 6-7: run every method, score it against the gold labels and by re-scoring 2024 and 2025,
and write the ablation-style report.

Gold labels come from people (analysis/match_quality/human_labels.csv, pulled from the review
sheet by review.py). Until those exist, the report is PROVISIONAL: gold pairs fall back to the
labelers' majority grade, which favors the model judges.

Run: .venv/bin/python -m experiments.match_quality.evaluate
"""
import json
import random
from collections import Counter

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import scoring
from experiments.match_quality import methods
from experiments.match_quality.labels import KNOWN_BAD, PRICES
from experiments.match_quality.pairs import OUT, SEED, norm
from experiments.match_quality.rubric import CREDIT, GRADES

RANK = {"unrelated": 0, "family": 1, "same": 2}
EXPECTED_KNOWN = {k: {"unrelated"} for k in KNOWN_BAD}
EXPECTED_KNOWN[("crisp tart", "crisp apple")] = {"unrelated", "family"}
AUDIT_SHARE = 0.10


# ---------------------------------------------------------------- labels

def model_label_summary(pairs):
    ml = pd.read_csv(OUT / "model_labels.csv")
    ml["col"] = ml.labeler + "_" + ml.order
    g = ml.pivot_table(index="pair_id", columns="col", values="grade", aggfunc="first")
    c = ml.pivot_table(index="pair_id", columns="col", values="confidence", aggfunc="first")
    cols = ["claude_ab", "claude_ba", "openai_ab", "openai_ba"]
    s = g[cols].copy()
    s["all_agree"] = s[cols].nunique(axis=1).eq(1) & s[cols].notna().all(axis=1)
    s["all_high"] = c[cols].eq("high").all(axis=1)
    s["claude_consistent"] = s.claude_ab == s.claude_ba
    s["openai_consistent"] = s.openai_ab == s.openai_ba
    s["models_agree"] = (s.claude_ab == s.openai_ab)

    def majority(row):
        votes = Counter(row[cols].dropna())
        top = votes.most_common()
        if len(top) > 1 and top[0][1] == top[1][1]:          # 2-2 split: take the lower credit
            return min((gr for gr, n in top if n == top[0][1]), key=RANK.get)
        return top[0][0]

    s["majority"] = s.apply(majority, axis=1)
    s["auto"] = s.all_agree & s.all_high
    return s.reset_index()


def review_queue(pairs, summary):
    """Pairs a person must review (excluding gold, which people label in full)."""
    s = summary.merge(pairs[["pair_id", "gold"]], on="pair_id")
    s = s[~s.gold]
    auto = sorted(s.pair_id[s.auto])
    audit = set(random.Random(SEED).sample(auto, round(AUDIT_SHARE * len(auto))))
    s["reason"] = np.select(
        [~s.models_agree, ~(s.claude_consistent & s.openai_consistent), ~s.all_high, s.pair_id.isin(audit)],
        ["models disagree", "order changed the grade", "not high confidence", "audit"], default="")
    return s[s.reason != ""]


def human_labels():
    path = OUT / "human_labels.csv"
    return pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["pair_id", "reviewer", "grade", "sheet"])


def reference(pairs, summary, humans):
    """One reference grade per pair, and where it came from."""
    ref = pairs[["pair_id", "pair_key", "candidate", "gold", "season"]].merge(
        summary[["pair_id", "majority", "auto"]], on="pair_id", how="left")
    main = humans[humans.reviewer == "Caitlin"].drop_duplicates("pair_id", keep="last").set_index("pair_id").grade
    src, grade = [], []
    for r in ref.itertuples():
        if r.pair_id in main.index:
            src.append("human"); grade.append(main[r.pair_id])
        elif isinstance(r.majority, str) and r.auto:
            src.append("models agree"); grade.append(r.majority)
        elif isinstance(r.majority, str):
            src.append("model majority (provisional)"); grade.append(r.majority)
        else:
            src.append("below 0.35, assumed unrelated"); grade.append("unrelated")
    ref["source"], ref["grade"] = src, grade
    ref["credit"] = ref.grade.map(CREDIT)
    return ref


def identical_ids(pairs):
    """Pairs whose two descriptors are the same text. Decided 2026-12-02: an exact match counts as
    'same' even for a texture word (Onyx's "juicy" vs a taster's "juicy"). Applied as a fixed rule
    on top of every method and label source, so no model needs re-running."""
    return set(pairs.pair_id[pairs.taster_flavor.map(norm) == pairs.onyx_flavor.map(norm)])


def exact_rule(df, ids):
    df = df.copy()
    hit = df.pair_id.isin(ids)
    df.loc[hit, "grade"] = "same"
    df.loc[hit, "credit"] = 1.0
    for g in GRADES:
        if f"p_{g}" in df:
            df.loc[hit, f"p_{g}"] = 1.0 if g == "same" else 0.0
    return df


# ---------------------------------------------------------------- metrics

def macro_f1(y, p):
    f1s = []
    for g in GRADES:
        tp = sum((a == g) & (b == g) for a, b in zip(y, p))
        fp = sum((a != g) & (b == g) for a, b in zip(y, p))
        fn = sum((a == g) & (b != g) for a, b in zip(y, p))
        f1s.append(2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 1.0)
    return float(np.mean(f1s))


def pair_metrics(ref, pred):
    """ref: pair_id, grade, credit. pred: pair_id, grade, credit, optional p_same/p_family/p_unrelated."""
    m = ref.merge(pred, on="pair_id", suffixes=("_ref", ""))
    y, p = m.grade_ref.tolist(), m.grade.tolist()
    match_ref, match_pred = m.grade_ref != "unrelated", m.grade != "unrelated"
    tp = (match_ref & match_pred).sum()
    out = {"n": len(m), "accuracy": float(np.mean([a == b for a, b in zip(y, p)])), "macro_f1": macro_f1(y, p),
           "precision": tp / match_pred.sum() if match_pred.sum() else float("nan"),
           "recall": tp / match_ref.sum() if match_ref.sum() else float("nan"), "brier": float("nan")}
    if "p_same" in m:
        P = m[[f"p_{g}" for g in GRADES]].to_numpy()
        Y = np.array([[1.0 if a == g else 0.0 for g in GRADES] for a in y])
        out["brier"] = float(((P - Y) ** 2).sum(axis=1).mean())
    return out


def known_bad(pairs, pred):
    m = pairs[pairs.known_bad][["pair_id", "taster_flavor", "onyx_flavor"]].merge(pred, on="pair_id")
    return sum(r.grade in EXPECTED_KNOWN[(r.taster_flavor, r.onyx_flavor)] for r in m.itertuples()), len(m)


def cohen_kappa(a, b):
    n = len(a)
    if not n:
        return float("nan")
    po = np.mean([x == y for x, y in zip(a, b)])
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[g] * cb[g] for g in GRADES) / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


# ---------------------------------------------------------------- season re-scoring

def season_scores(occ, credit_of, threshold=0.0):
    """credit_of(row) -> credit for one occurrence. Returns {(season, day): {taster: (score, closest)}}."""
    occ = occ.assign(credit=[credit_of(r) for r in occ.itertuples()])
    out = {}
    for (season, day), d in occ.groupby(["season", "day"]):
        onyx = list(dict.fromkeys(d.onyx_flavor))
        res = {}
        for taster, t in d.groupby("taster"):
            mine = list(dict.fromkeys(t.taster_flavor))
            M = np.zeros((len(mine), len(onyx)))
            for r in t.itertuples():
                M[mine.index(r.taster_flavor), onyx.index(r.onyx_flavor)] = r.credit
            res[taster] = (scoring.score(M, "soft_f2", threshold=threshold), scoring.closest_note(M))
        out[(season, day)] = res
    return out


def season_metrics(scores, ref_scores):
    agree, rhos, by_season = 0, [], Counter()
    for key, res in ref_scores.items():
        w_ref, w = scoring.pick_winner(res), scoring.pick_winner(scores[key])
        if w == w_ref:
            agree += 1
            by_season[key[0]] += 1
        a = [res[t][0] for t in res]
        b = [scores[key][t][0] for t in res]
        if len(set(a)) > 1 and len(set(b)) > 1:
            rhos.append(spearmanr(a, b).statistic)
    return {"winners": agree, "days": len(ref_scores), "rho": float(np.mean(rhos)) if rhos else float("nan"),
            "winners_by_season": dict(by_season)}


# ---------------------------------------------------------------- method A

def run_logistic(sig, ref, pairs):
    from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold
    train_mask = pairs.candidate & ~pairs.gold & (pairs.season < 2026)
    train = sig.merge(ref[["pair_id", "grade", "season"]], on="pair_id")
    train = train[train.pair_id.isin(pairs.pair_id[train_mask])].reset_index(drop=True)
    strata = train.season.astype(str) + train.grade
    folds = 5 if (train.grade == "same").sum() >= 50 else 3   # design doc: 3 folds if "same" < ~50
    results = {}
    for name, feats in methods.ABLATION.items():
        X, y = train[feats].to_numpy(), train.grade.to_numpy()
        cv = [macro_f1(y[te], methods.logistic().fit(X[tr], y[tr]).predict(X[te]))
              for tr, te in RepeatedStratifiedKFold(n_splits=folds, n_repeats=5, random_state=SEED).split(X, strata)]
        oof = np.zeros((len(train), 3))
        for tr, te in StratifiedKFold(folds, shuffle=True, random_state=SEED).split(X, strata):
            mdl = methods.logistic().fit(X[tr], y[tr])
            oof[te] = mdl.predict_proba(X[te])[:, [list(mdl.classes_).index(g) for g in GRADES]]
        final = methods.logistic().fit(X, y)
        rest = sig[~sig.pair_id.isin(train.pair_id)]
        P_rest = final.predict_proba(rest[feats].to_numpy())[:, [list(final.classes_).index(g) for g in GRADES]]
        probs = pd.DataFrame(np.vstack([oof, P_rest]), columns=[f"p_{g}" for g in GRADES])
        probs.insert(0, "pair_id", list(train.pair_id) + list(rest.pair_id))
        probs["grade"] = probs[[f"p_{g}" for g in GRADES]].idxmax(axis=1).str[2:]
        probs["credit"] = methods.gated_credit(probs)
        coef = final[-1].coef_
        results[name] = {"pred": probs, "cv_mean": float(np.mean(cv)), "cv_sd": float(np.std(cv)),
                         "n_train": len(train), "folds": folds, "train_counts": dict(Counter(y)),
                         "coef": {cls: dict(zip(feats, map(float, row))) for cls, row in zip(final.classes_, coef)}}
    return results


# ---------------------------------------------------------------- report

def fmt(x, d=2):
    return "" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def main():
    pairs = pd.read_csv(OUT / "pairs.csv")
    occ = pd.read_csv(OUT / "occurrences.csv")
    summary = model_label_summary(pairs)
    humans = human_labels()
    same_ids = identical_ids(pairs)
    ref = exact_rule(reference(pairs, summary, humans), same_ids)
    gold_ref = ref[ref.pair_id.isin(pairs.pair_id[pairs.gold])][["pair_id", "grade", "credit", "source", "season"]]
    provisional = (gold_ref.source != "human").any()
    queue = review_queue(pairs, summary)
    queue.to_csv(OUT / "review_queue.csv", index=False)

    print("signals..."); sig = methods.signals(pairs); sig.to_csv(OUT / "signals.csv", index=False)
    print("method A..."); A = run_logistic(sig, ref, pairs)
    print("method B..."); B = methods.decisions(pairs)
    print("method C...")
    extra = []
    day1 = OUT.parent / "season_2026" / "days" / "day_01.json"
    if day1.exists():
        d = json.loads(day1.read_text())
        for taster, notes in d["extracted"].items():   # the taster-day that wrote "cherry tomato"
            if taster != "Onyx" and any(norm(x) == "cherry tomato" for x in notes):
                extra.append((2026, 1, taster, notes, d["extracted"]["Onyx"]))
    C_occ, C_pair, C_usage = methods.claude_judge(occ, extra)
    C = pairs[["pair_id", "pair_key"]].merge(C_pair, on="pair_key")[["pair_id", "grade", "credit"]]
    same_text = C_occ.taster_flavor.map(norm) == C_occ.onyx_flavor.map(norm)
    C_occ.loc[same_text, "grade"], C_occ.loc[same_text, "credit"] = "same", 1.0
    base = methods.baseline(pairs)

    preds = {"0 · Embedding closeness > 0.5 (today)": base,
             "A1 · closeness only": A["A1"]["pred"], "A2 · + main-word closeness": A["A2"]["pred"],
             "A3 · + shared-word overlap": A["A3"]["pred"], "A4 · + same wheel group": A["A4"]["pred"],
             "A5 · + coffee-context closeness (full A)": A["A5"]["pred"],
             "A6 · pruned: closeness, wheel group, coffee context": A["A6"]["pred"],
             "A7 · pruned: wheel group, coffee context": A["A7"]["pred"],
             "B · OpenAI Decisions (gpt-6-luna)": B, "C · Claude judge (Opus 5.5, low)": C}
    preds = {k: exact_rule(v, same_ids) for k, v in preds.items()}

    # labeler rows (each labeler's A/B-order grade)
    labelers = {}
    for lab in ("claude", "openai"):
        p = summary[["pair_id", f"{lab}_ab"]].rename(columns={f"{lab}_ab": "grade"}).dropna()
        p["credit"] = p.grade.map(CREDIT)
        labelers[lab] = exact_rule(p, same_ids)

    # season-level
    key_credit = ref.set_index("pair_key").credit.to_dict()
    ref_scores = season_scores(occ, lambda r: key_credit.get(r.pair_key, 0.0))
    nohalf = ref.assign(credit=ref.grade.map({"same": 1.0, "family": 0.0, "unrelated": 0.0})).set_index("pair_key").credit.to_dict()
    pid_of = pairs.set_index("pair_key").pair_id.to_dict()
    season = {}
    for name, pr in preds.items():
        if name.startswith("0"):
            sc = season_scores(occ, lambda r: r.closeness, threshold=0.5)
        elif name.startswith("C"):
            cc = C_occ.set_index(["season", "day", "taster", "taster_flavor", "onyx_flavor"]).credit.to_dict()
            sc = season_scores(occ, lambda r: cc.get((r.season, r.day, r.taster, r.taster_flavor, r.onyx_flavor), 0.0))
        else:
            cm = pr.set_index("pair_id").credit.to_dict()
            sc = season_scores(occ, lambda r: cm.get(pid_of[r.pair_key], 0.0))
        season[name] = season_metrics(sc, ref_scores)
    season["Reference judge without half credit"] = season_metrics(
        season_scores(occ, lambda r: nohalf.get(r.pair_key, 0.0)), ref_scores)

    # costs
    n_days = len(ref_scores)
    c_in, c_out, c_cached = PRICES["claude-opus-5-5"]
    c_cost = (C_usage.input_tokens * c_in + C_usage.cached_tokens * c_cached + C_usage.output_tokens * c_out).sum() / 1e6
    b_cost = B.attrs.get("input_tokens", 0) * 0.10 / 1e6
    cost = {"0": 0.0, "A": 0.0, "B": b_cost / n_days, "C": c_cost / len(C_usage) * 5}  # C: 5 tasters a day in 2026

    # pair-level rows
    rows = []
    over = humans[humans.reviewer == "Shervin"].merge(humans[humans.reviewer == "Caitlin"], on="pair_id")
    kappa = cohen_kappa(over.grade_x.tolist(), over.grade_y.tolist()) if len(over) else float("nan")
    rows.append(("Human vs human (ceiling, 50-pair overlap)",
                 {"macro_f1": macro_f1(over.grade_y.tolist(), over.grade_x.tolist()) if len(over) else float("nan")},
                 None, None, None, f"kappa {fmt(kappa)}" if len(over) else "waiting for labels"))
    for lab, name in (("claude", "Claude labeler (Opus 5.5, high)"), ("openai", "OpenAI labeler (GPT-6.2 Astra, high)")):
        rows.append((name, pair_metrics(gold_ref, labelers[lab]), known_bad(pairs, labelers[lab]), None, None, ""))
    for name, pr in preds.items():
        key = name.split(" ")[0]
        rows.append((name, pair_metrics(gold_ref, pr), known_bad(pairs, pr), season[name],
                     cost["A" if key.startswith("A") else key], ""))
    rows.append(("Reference judge without half credit", {}, None, season["Reference judge without half credit"], None, ""))

    # write report
    L = []
    L.append("# Flavor-match quality: results\n")
    if provisional:
        n_h = (gold_ref.source == "human").sum()
        L.append(f"> **PROVISIONAL.** {n_h} of {len(gold_ref)} gold pairs have a human grade. The rest use the "
                 "labelers' majority grade, which flatters methods B and C (same kind of model as the labelers). "
                 "Re-run after the review sheet is filled in.\n")
    L.append(f"Gold set: {len(gold_ref)} pairs ({dict(Counter(gold_ref.grade))}). Re-scored days: {n_days} "
             f"(2024: {sum(1 for k in ref_scores if k[0] == 2024)}, 2025: {sum(1 for k in ref_scores if k[0] == 2025)}).\n")
    L.append("| Row | Macro-F1 | Match precision | Match recall | Brier | Known bad pairs | Winners agreeing | Rank corr. | Cost/day |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for name, pm, kb, sm, c, note in rows:
        L.append(f"| {name} | {fmt(pm.get('macro_f1'))} | {fmt(pm.get('precision'))} | {fmt(pm.get('recall'))} | "
                 f"{fmt(pm.get('brier'))} | {f'{kb[0]} of {kb[1]}' if kb else ''} | "
                 f"{f'{sm["winners"]} of {sm["days"]}' if sm else ''} | "
                 f"{fmt(sm['rho']) if sm else ''} | {'' if c is None else ('~$0' if c < 0.001 else f'${c:.3f}')}{(' ' + note) if note else ''} |")
    L.append("\nKnown bad pairs: how many of the six known bad matches a method grades as the rubric says "
             "(crisp tart / crisp apple may be family or unrelated). Winners agreeing: daily winners that match the "
             "reference judge (gold and agreed labels). Rank corr.: mean per-day Spearman correlation of tasters' scores "
             "with the reference judge's.\n")

    L.append("## By season\n")
    L.append("| Row | Macro-F1 2024 | Macro-F1 2025 | Winners 2024 | Winners 2025 |")
    L.append("|---|---|---|---|---|")
    n24, n25 = (sum(1 for k in ref_scores if k[0] == s) for s in (2024, 2025))
    for name, pr in preds.items():
        f = [pair_metrics(gold_ref[gold_ref.season == s], pr)["macro_f1"] for s in (2024, 2025)]
        w = season[name]["winners_by_season"]
        L.append(f"| {name} | {fmt(f[0])} | {fmt(f[1])} | {w.get(2024, 0)} of {n24} | {w.get(2025, 0)} of {n25} |")

    L.append("\n## Method A: cross-validation and weights\n")
    L.append(f"Repeated {A['A1']['folds']}-fold cross-validation (5 repeats) on the non-gold labeled pairs, split by unique pair and "
             f"balanced by season and grade. Training pairs: {A['A1']['n_train']} ({A['A1']['train_counts']}).\n")
    L.append("| Variant | CV macro-F1 (mean ± sd) |")
    L.append("|---|---|")
    for name, r in A.items():
        L.append(f"| {name} | {r['cv_mean']:.3f} ± {r['cv_sd']:.3f} |")
    L.append("\nFull-model weights (standardized signals), per grade:\n")
    L.append("```\n" + json.dumps(A["A5"]["coef"], indent=1) + "\n```\n")

    L.append("## Labels\n")
    L.append(f"- Candidates labeled by both models in both orders: {len(summary)}.")
    L.append(f"- All four grades agree with high confidence (auto-labeled): {int(summary.auto.sum())}.")
    L.append(f"- Claude's two orders agree: {summary.claude_consistent.mean():.0%}; OpenAI's: {summary.openai_consistent.mean():.0%}; "
             f"the two models agree (A/B order): {summary.models_agree.mean():.0%}.")
    L.append(f"- Review queue (non-gold): {len(queue)} pairs: {dict(Counter(queue.reason))}.")
    L.append(f"- Gold grades by source: {dict(Counter(gold_ref.source))}.\n")

    L.append("## Examples of misses on the gold set\n")
    g = gold_ref.merge(pairs[["pair_id", "taster_flavor", "onyx_flavor", "closeness"]], on="pair_id")
    for name, pr in preds.items():
        m = g.merge(pr[["pair_id", "grade"]], on="pair_id", suffixes=("", "_pred"))
        wrong = m[m.grade != m.grade_pred].sort_values("closeness", ascending=False).head(4)
        if len(wrong):
            L.append(f"**{name}:** " + "; ".join(
                f"{r.taster_flavor} / {r.onyx_flavor} ({r.closeness:.2f}): said {r.grade_pred}, gold {r.grade}"
                for r in wrong.itertuples()))
            L.append("")
    (OUT / "report.md").write_text("\n".join(L))
    print("\n".join(L[:20]))


if __name__ == "__main__":
    main()
