"""Steps 3-4: draw the gold set, then have Claude and an OpenAI model label every candidate pair,
each in both orders (A/B and B/A).

Writes to analysis/match_quality/:
  pairs.csv          adds gold / overlap / known_bad columns
  model_labels.csv   one row per (pair, labeler, order): grade, confidence, reason

Run:
  .venv/bin/python -m experiments.match_quality.labels --probe   # one batch per labeler, prints cost
  .venv/bin/python -m experiments.match_quality.labels           # everything (cached, resumable)
"""
import argparse
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
from pydantic import BaseModel
from typing import List, Literal

import api_cache
from openai_stuff import _anthropic, _openai
from experiments.match_quality.pairs import OUT, SEED
from experiments.match_quality.rubric import RUBRIC

CLAUDE = {"model": "claude-opus-5-5", "effort": "high"}
OPENAI = {"model": "gpt-6.2-astra", "effort": "high"}
PRICES = {"claude-opus-5-5": (4.0, 20.0, 0.20), "gpt-6.2-astra": (8.0, 40.0, 0.40)}  # $/1M in, out, cached in
BATCH = 30

GOLD_STRATA = [  # (low, high, n): closeness bands, both seasons mixed
    (-1.0, 0.35, 15), (0.35, 0.45, 45), (0.45, 0.50, 25), (0.50, 0.60, 30), (0.60, 0.70, 15), (0.70, 1.01, 15)]
KNOWN_BAD = [("brown spice", "brown sugar"), ("crisp tart", "crisp apple"), ("cherry tomato", "cherry"),
             ("pineapple", "strawberry"), ("chocolate", "vanilla"), ("peanut butter", "apple butter")]
OVERLAP = 50


class Grade(BaseModel):
    id: str
    grade: Literal["same", "family", "unrelated"]
    confidence: Literal["high", "medium", "low"]
    reason: str


class Grades(BaseModel):
    grades: List[Grade]


SCHEMA = {"type": "object", "additionalProperties": False, "required": ["grades"], "properties": {
    "grades": {"type": "array", "items": {"type": "object", "additionalProperties": False,
               "required": ["id", "grade", "confidence", "reason"], "properties": {
                   "id": {"type": "string"},
                   "grade": {"type": "string", "enum": ["same", "family", "unrelated"]},
                   "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                   "reason": {"type": "string"}}}}}}

INSTRUCTION = ("Grade every pair below. Return one entry per id, in the same order, with a one-line "
               "reason that names the wheel groups you used.\n\n")


def add_gold(pairs):
    """Mark the gold set (human-labeled test pairs) and the Caitlin/Shervin overlap. Idempotent."""
    rng = random.Random(SEED)
    pairs["known_bad"] = [(t, o) in KNOWN_BAD for t, o in zip(pairs.taster_flavor, pairs.onyx_flavor)]
    gold = set(pairs.index[pairs.known_bad])
    cand = pairs[pairs.candidate & ~pairs.known_bad]
    for lo, hi, n in GOLD_STRATA:
        band = cand[(cand.closeness > lo) & (cand.closeness <= hi)] if lo >= 0 else cand[cand.below_sample]
        gold |= set(rng.sample(sorted(band.index), min(n, len(band))))
    pairs["gold"] = pairs.index.isin(gold)
    overlap = rng.sample(sorted(gold), OVERLAP)
    pairs["overlap"] = pairs.index.isin(overlap)
    return pairs


def extra_known_pairs(pairs):
    """cherry tomato -> cherry is from 2026 day 1, so it isn't in the 2024/25 pairs. Add it as a
    gold-only pair so the known-bad count covers all six."""
    if ((pairs.taster_flavor == "cherry tomato") & (pairs.onyx_flavor == "cherry")).any():
        return pairs
    from openai_stuff import get_embeddings
    import numpy as np
    a, b = (np.asarray(e) for e in get_embeddings(["cherry tomato", "cherry"]))
    row = {"pair_key": "cherry tomato || cherry", "taster_flavor": "cherry tomato", "onyx_flavor": "cherry",
           "closeness": float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b))), "n_occurrences": 0,
           "seasons": "2026", "season": 2026, "candidate": True, "below_sample": False,
           "pair_id": f"p{len(pairs):04d}"}
    return pd.concat([pairs, pd.DataFrame([row])], ignore_index=True)


def batches(pairs, order, seed):
    """Shuffled batches of (id, A, B). order 'ab' = taster flavor first, 'ba' = Onyx flavor first."""
    items = [(r.pair_id, r.taster_flavor, r.onyx_flavor) if order == "ab" else (r.pair_id, r.onyx_flavor, r.taster_flavor)
             for r in pairs.itertuples()]
    random.Random(seed).shuffle(items)
    return [items[i:i + BATCH] for i in range(0, len(items), BATCH)]


def render(batch):
    return INSTRUCTION + "\n".join(f"{i}: A = {a!r} | B = {b!r}" for i, a, b in batch)


def _claude(text):
    client = _anthropic()
    with client.beta.messages.stream(
        model=CLAUDE["model"], max_tokens=64000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        system=[{"type": "text", "text": RUBRIC, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": text}],
        output_config={"effort": CLAUDE["effort"], "format": {"type": "json_schema", "schema": SCHEMA}},
    ) as stream:
        resp = stream.get_final_message()
    if resp.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"Claude stopped with {resp.stop_reason}")
    out = next(b.text for b in resp.content if b.type == "text")
    u = resp.usage
    return {"grades": Grades.model_validate_json(out).model_dump()["grades"], "served_by": resp.model,
            "input_tokens": u.input_tokens + (u.cache_creation_input_tokens or 0),
            "cached_tokens": u.cache_read_input_tokens or 0, "output_tokens": u.output_tokens}


def _gpt(text):
    resp = _openai().responses.parse(
        model=OPENAI["model"], instructions=RUBRIC, input=text,
        reasoning={"effort": OPENAI["effort"]}, text_format=Grades)
    u = resp.usage
    cached = getattr(u.input_tokens_details, "cached_tokens", 0) or 0
    return {"grades": resp.output_parsed.model_dump()["grades"], "served_by": resp.model,
            "input_tokens": u.input_tokens - cached, "cached_tokens": cached, "output_tokens": u.output_tokens}


LABELERS = {"claude": (CLAUDE, _claude), "openai": (OPENAI, _gpt)}


def label_batch(labeler, batch):
    cfg, fn = LABELERS[labeler]
    text = render(batch)
    key = api_cache.make_key("mq_label", cfg["model"], cfg["effort"], RUBRIC, text)
    result = api_cache.cached("mq_label", key, lambda: fn(text))
    want = {i for i, _, _ in batch}
    got = {g["id"] for g in result["grades"]}
    if want != got:
        print(f"  warning: {labeler} batch ids differ (missing {sorted(want - got)[:5]})", file=sys.stderr)
    return result


def cost(model, results):
    p_in, p_out, p_cached = PRICES[model]
    return sum(r["input_tokens"] * p_in + r["cached_tokens"] * p_cached + r["output_tokens"] * p_out
               for r in results) / 1e6


def run(probe=False):
    pairs = pd.read_csv(OUT / "pairs.csv")
    pairs = add_gold(extra_known_pairs(pairs))
    pairs.to_csv(OUT / "pairs.csv", index=False)
    cand = pairs[pairs.candidate]
    print(f"candidates: {len(cand)}  gold: {int(pairs.gold.sum())}  overlap: {int(pairs.overlap.sum())}")

    rows, totals = [], {}
    for labeler in LABELERS:
        cfg = LABELERS[labeler][0]
        jobs = [(order, b) for order, seed in (("ab", 1), ("ba", 2)) for b in batches(cand, order, seed)]
        if probe:
            jobs = jobs[:1]
        with ThreadPoolExecutor(10) as pool:
            results = list(pool.map(lambda j: label_batch(labeler, j[1]), jobs))
        totals[labeler] = (cost(cfg["model"], results), len(results), len(jobs if probe else jobs))
        for (order, _), res in zip(jobs, results):
            for g in res["grades"]:
                rows.append({"pair_id": g["id"], "labeler": labeler, "model": res["served_by"], "order": order,
                             "grade": g["grade"], "confidence": g["confidence"], "reason": g["reason"]})
    full_batches = 2 * -(-len(cand) // BATCH)
    for labeler, (c, n, _) in totals.items():
        per = c / n
        print(f"{labeler}: ${c:.2f} for {n} batch(es), ~${per * full_batches:.2f} for all {full_batches}")
    if not probe:
        pd.DataFrame(rows).to_csv(OUT / "model_labels.csv", index=False)
    else:
        for r in rows[:8]:
            print(r)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    run(**vars(ap.parse_args()))
