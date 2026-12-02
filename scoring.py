"""Scoring rules for comparing two lists of descriptors (no API calls, pure math).

All rules start the same way: cosine-similarity matrix between the two descriptor lists, then
the Hungarian algorithm pairs descriptors 1-to-1 to maximise total similarity. A pair "counts"
as a match when its similarity is above the threshold (config.SIMILARITY_THRESHOLD, 0.5).

Rules
-----
current   The 2024/2025 rule: sum of all matched similarities x soft IoU, where IoU pretends there
          is always one extra match ((k+1) / (n1+n2+2-(k+1))). Unbounded (0.1-2.0 in 2025), so
          scores aren't comparable across days. Used until 2025.
mean_iou  Same idea, normalised: mean similarity of the matched pairs x plain IoU (k / (n1+n2-k)).
          Bounded 0-1.
soft_f1   Precision = (sum of similarities of counted matches) / your descriptor count;
          recall = same / reference descriptor count; score = their harmonic mean. Bounded 0-1.
          Padding your list lowers precision; missing their notes lowers recall.
          Equivalent to 2 * S / (your count + their count), S = summed similarity of counted matches.
soft_f2   Same, but recall (catching their notes) counts about twice as much as precision:
          5 * S / (4 * their count + your count). Padding still costs, just less.

Ties (e.g. neither person has any match above the threshold, so both score 0) are broken by
`closest_note`: the single highest similarity between any of your descriptors and any of theirs.
"""
import numpy as np
from scipy.optimize import linear_sum_assignment

import config

RULES = ("current", "mean_iou", "soft_f1", "soft_f2")


def similarity_matrix(emb1, emb2):
    a = np.asarray(emb1, dtype=float)
    b = np.asarray(emb2, dtype=float)
    a = a / np.clip(np.linalg.norm(a, axis=1, keepdims=True), 1e-12, None)
    b = b / np.clip(np.linalg.norm(b, axis=1, keepdims=True), 1e-12, None)
    return a @ b.T


def match(sim):
    """Optimal 1-to-1 pairing. Returns (rows, cols, matched_similarities)."""
    rows, cols = linear_sum_assignment(-sim)
    return rows, cols, sim[rows, cols]


def score(sim, rule, threshold=None):
    """Score one participant's descriptors (rows) against a reference list (cols)."""
    threshold = config.SIMILARITY_THRESHOLD if threshold is None else threshold
    n1, n2 = sim.shape
    if n1 == 0 or n2 == 0:
        return 0.0
    _, _, matched = match(sim)
    counted = matched[matched > threshold]
    k = len(counted)

    if rule == "current":
        iou = (k + 1) / (n1 + n2 + 2 - (k + 1))
        return float(matched.sum() * iou)
    if rule == "mean_iou":
        return float(matched.mean() * (k / (n1 + n2 - k))) if k else 0.0
    if rule in ("soft_f1", "soft_f2"):
        if not k:
            return 0.0
        beta = 1.0 if rule == "soft_f1" else 2.0
        precision = counted.sum() / n1
        recall = counted.sum() / n2
        return float((1 + beta ** 2) * precision * recall / (beta ** 2 * precision + recall))
    raise ValueError(f"unknown rule {rule!r}; choose from {RULES}")


def closest_note(sim):
    """Tiebreaker: similarity of the single closest descriptor pair, threshold or not."""
    return float(sim.max()) if sim.size else 0.0


def pick_winner(results):
    """results: {name: (score, closest_note)} -> winning name, or 'tie' if still exactly equal.
    Highest score wins; equal scores fall back to the closest single note."""
    if not results:
        return None
    ranked = sorted(results.items(), key=lambda kv: (round(kv[1][0], 9), round(kv[1][1], 9)), reverse=True)
    if len(ranked) > 1 and (round(ranked[0][1][0], 9), round(ranked[0][1][1], 9)) == \
            (round(ranked[1][1][0], 9), round(ranked[1][1][1], 9)):
        return "tie"
    return ranked[0][0]


def explain(notes1, notes2, sim, threshold=None):
    """Matched pairs for display: [(note1, note2, similarity, counted), ...] sorted by similarity."""
    threshold = config.SIMILARITY_THRESHOLD if threshold is None else threshold
    rows, cols, matched = match(sim)
    pairs = [(notes1[i], notes2[j], float(s), bool(s > threshold)) for i, j, s in zip(rows, cols, matched)]
    return sorted(pairs, key=lambda p: -p[2])
