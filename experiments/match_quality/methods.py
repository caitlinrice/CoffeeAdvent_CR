"""Step 6: the methods under test. Each returns, per unique pair, a credit in [0, 1] and (where it
has one) a probability for each grade.

  0  baseline     embedding closeness, counted above 0.5 (today's scoring)
  A  logistic     multinomial logistic regression on per-pair signals (signals.csv)
  B  decisions    OpenAI Decisions API, one `choice` question per pair (gpt-6-luna)
  C  claude_judge Claude Opus 5.5 at low effort, one call per taster-day grid

All API calls are cached in data/cache/api_cache.sqlite.
"""
import json
import re
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

import api_cache
from openai_stuff import _anthropic, _openai, get_embeddings
from experiments.match_quality.pairs import OUT, norm
from experiments.match_quality.rubric import CREDIT, GRADES, RUBRIC, WHEEL

# ---------------------------------------------------------------- signals for method A

STOP = {"a", "an", "the", "of", "and", "like", "with", "some", "hint", "notes", "note", "light", "very"}


def _cos(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def _words(text):
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP]


def _head(text):
    w = _words(text)
    return w[-1] if w else text.lower()


def wheel_entries():
    """[(term, innermost group, top group)] for every wheel entry and group name."""
    out = []
    for top, body in WHEEL["groups"].items():
        out.append((top, top, top))
        if isinstance(body, dict):
            for sub, terms in body.items():
                out.append((sub, sub, top))
                out += [(t, sub, top) for t in terms]
        else:
            out += [(t, top, top) for t in body]
    for g, terms in WHEEL["sca_additions"]["new_groups"].items():
        out.append((g, g, g))
        out += [(t, g, g) for t in terms]
    for g, terms in WHEEL["sca_additions"]["into_counter_culture_groups"].items():
        out += [(t, g, g) for t in terms]
    out += [("Cranberry", "Berry", "Fruit"), ("Sour Cherry", "Stone Fruit", "Fruit"), ("Tart Cherry", "Stone Fruit", "Fruit")]
    return out


def signals(pairs):
    """Per-pair signals: closeness, main-word closeness, shared words, same wheel group, coffee-context closeness."""
    phrases = sorted(set(pairs.taster_flavor) | set(pairs.onyx_flavor))
    heads = sorted({_head(p) for p in phrases})
    ctx = [f"a coffee that tastes like {p}" for p in phrases]
    entries = wheel_entries()
    terms = [t.lower() for t, _, _ in entries]
    emb = dict(zip(phrases, get_embeddings(phrases)))
    hemb = dict(zip(heads, get_embeddings(heads)))
    cemb = dict(zip(phrases, get_embeddings(ctx)))
    W = np.asarray(get_embeddings(terms))
    W = W / np.linalg.norm(W, axis=1, keepdims=True)

    def group(p):
        v = np.asarray(emb[p]); v = v / np.linalg.norm(v)
        i = int(np.argmax(W @ v))
        return entries[i][1], entries[i][2]

    groups = {p: group(p) for p in phrases}
    rows = []
    for r in pairs.itertuples():
        a, b = r.taster_flavor, r.onyx_flavor
        wa, wb = set(_words(a)), set(_words(b))
        ga, gb = groups[a], groups[b]
        rows.append({
            "pair_id": r.pair_id,
            "closeness": r.closeness,
            "head_closeness": _cos(hemb[_head(a)], hemb[_head(b)]),
            "word_overlap": len(wa & wb) / len(wa | wb) if wa | wb else 0.0,
            "same_group": 1.0 if ga[0] == gb[0] else (0.5 if ga[1] == gb[1] else 0.0),
            "coffee_closeness": _cos(cemb[a], cemb[b]),
            "group_a": ga[0], "group_b": gb[0],
        })
    return pd.DataFrame(rows)


ABLATION = {  # A1..A5: add one signal at a time
    "A1": ["closeness"],
    "A2": ["closeness", "head_closeness"],
    "A3": ["closeness", "head_closeness", "word_overlap"],
    "A4": ["closeness", "head_closeness", "word_overlap", "same_group"],
    "A5": ["closeness", "head_closeness", "word_overlap", "same_group", "coffee_closeness"],
    # pruned: drop the two signals that added nothing in A2/A3
    "A6": ["closeness", "same_group", "coffee_closeness"],
    "A7": ["same_group", "coffee_closeness"],
}


def logistic():
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0))


def gated_credit(df):
    """Credit = P(same) + 1/2 P(family), but zero when the most likely grade is unrelated, so a
    pair the method thinks is unrelated never counts (as in the rubric)."""
    return np.where(df.grade == "unrelated", 0.0, df.p_same + 0.5 * df.p_family)


# ---------------------------------------------------------------- method 0

def baseline(pairs):
    counted = pairs.closeness > 0.5
    return pd.DataFrame({"pair_id": pairs.pair_id,
                         "credit": np.where(counted, pairs.closeness, 0.0),
                         "grade": np.where(counted, "same", "unrelated")})


# ---------------------------------------------------------------- method B: OpenAI Decisions

DECISIONS_MODEL = "gpt-6-luna"
CHOICES = [
    {"value": "same", "description": "Same wheel entry: a synonym, or the entry plus a qualifier that is not its own entry."},
    {"value": "family", "description": "Different entries in the same innermost wheel group, a group name and one of its entries, or a sour word and a tart fruit."},
    {"value": "unrelated", "description": "Different wheel groups, pairs that only share a word, or any texture word."},
]


def _decide(chunk):
    questions = [{"type": "choice", "name": pid, "choices": CHOICES,
                  "instructions": f"Grade this pair of coffee flavors. A = {a!r}, B = {b!r}."}
                 for pid, a, b in chunk]
    key = api_cache.make_key("mq_decisions", DECISIONS_MODEL, RUBRIC, questions)

    def call():
        resp = _openai().decisions.create(model=DECISIONS_MODEL, input=RUBRIC, questions=questions)
        u = resp.usage
        return {"answers": [a.model_dump() for a in resp.answers], "input_tokens": u.input_tokens,
                "cached_tokens": u.input_tokens_details.cached_tokens}
    return api_cache.cached("mq_decisions", key, call)


def decisions(pairs):
    items = [(r.pair_id, r.taster_flavor, r.onyx_flavor) for r in pairs.itertuples()]
    chunks = [items[i:i + 400] for i in range(0, len(items), 400)]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(_decide, chunks))
    rows, tokens = [], 0
    for chunk, res in zip(chunks, results):
        tokens += res["input_tokens"]
        for (pid, _, _), ans in zip(chunk, res["answers"]):
            if ans["type"] != "choice":
                rows.append({"pair_id": pid, "p_same": 0.0, "p_family": 0.0, "p_unrelated": 1.0, "refused": True})
                continue
            p = {x["value"]: x["probability"] for x in ans["probabilities"]}
            rows.append({"pair_id": pid, **{f"p_{g}": p.get(g, 0.0) for g in GRADES}, "refused": False})
    out = pd.DataFrame(rows)
    out["grade"] = out[[f"p_{g}" for g in GRADES]].idxmax(axis=1).str[2:]
    out["credit"] = gated_credit(out)
    out.attrs["input_tokens"] = tokens
    return out


# ---------------------------------------------------------------- method C: Claude judge

JUDGE = {"model": "claude-opus-5-5", "effort": "low"}
JUDGE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["grades"], "properties": {
    "grades": {"type": "array", "items": {"type": "object", "additionalProperties": False,
               "required": ["id", "grade"], "properties": {
                   "id": {"type": "string"},
                   "grade": {"type": "string", "enum": GRADES}}}}}}


def _judge_day(taster_notes, onyx_notes):
    ids = [(f"t{i}o{j}", t, o) for i, t in enumerate(taster_notes) for j, o in enumerate(onyx_notes)]
    text = ("A taster's flavors and Onyx's official flavors for one coffee. Grade every pair (A is the "
            "taster's flavor, B is Onyx's). Return one entry per id.\n\n"
            + "\n".join(f"{i}: A = {a!r} | B = {b!r}" for i, a, b in ids))
    key = api_cache.make_key("mq_judge", JUDGE["model"], JUDGE["effort"], RUBRIC, text)

    def call():
        resp = _anthropic().beta.messages.create(
            model=JUDGE["model"], max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            system=[{"type": "text", "text": RUBRIC, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": text}],
            output_config={"effort": JUDGE["effort"], "format": {"type": "json_schema", "schema": JUDGE_SCHEMA}})
        if resp.stop_reason in ("refusal", "max_tokens"):
            raise RuntimeError(f"judge stopped with {resp.stop_reason}")
        u = resp.usage
        return {"grades": json.loads(next(b.text for b in resp.content if b.type == "text"))["grades"],
                "input_tokens": u.input_tokens + (u.cache_creation_input_tokens or 0),
                "cached_tokens": u.cache_read_input_tokens or 0, "output_tokens": u.output_tokens}
    res = api_cache.cached("mq_judge", key, call)
    by_id = {g["id"]: g["grade"] for g in res["grades"]}
    return [(t, o, by_id.get(i, "unrelated")) for i, t, o in ids], res


def claude_judge(occ, extra_days=()):
    """Grades every taster x Onyx pair, one call per taster-day. Returns (per-occurrence grades,
    per-pair majority grade, usage list)."""
    days = []
    for (season, day, taster), g in occ.groupby(["season", "day", "taster"], sort=True):
        onyx = list(dict.fromkeys(occ[(occ.season == season) & (occ.day == day)].onyx_flavor))
        days.append((season, day, taster, list(dict.fromkeys(g.taster_flavor)), onyx))
    days += list(extra_days)
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda d: _judge_day(d[3], d[4]), days))
    rows, usage = [], []
    for (season, day, taster, _, _), (graded, res) in zip(days, results):
        usage.append({"season": season, "day": day, **{k: res[k] for k in ("input_tokens", "cached_tokens", "output_tokens")}})
        rows += [{"season": season, "day": day, "taster": taster, "taster_flavor": t, "onyx_flavor": o,
                  "pair_key": norm(t) + " || " + norm(o), "grade": gr} for t, o, gr in graded]
    per_occ = pd.DataFrame(rows)
    per_occ["credit"] = per_occ.grade.map(CREDIT)
    majority = (per_occ.groupby("pair_key").grade
                .agg(lambda s: s.value_counts().index[0]).rename("grade").reset_index())
    majority["credit"] = majority.grade.map(CREDIT)
    return per_occ, majority, pd.DataFrame(usage)


# ---------------------------------------------------------------- method D: one-shot judge

ONESHOT = {"model": "claude-opus-5-5", "effort": "low"}
ONESHOT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["flavors"], "properties": {
    "flavors": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                "required": ["flavor", "quote", "matches"], "properties": {
                    "flavor": {"type": "string"},
                    "quote": {"type": "string"},
                    "matches": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                "required": ["onyx_id", "grade"], "properties": {
                                    "onyx_id": {"type": "string"},
                                    "grade": {"type": "string", "enum": ["same", "family"]}}}}}}}}}

ONESHOT_TASK = """TASK
You get one taster's raw tasting note for a coffee and Onyx's official flavors for it.
1. List the flavor descriptors the taster names, one entry each. Keep mouthfeel and acidity
   descriptors (silky, juicy, tart, bright acidity). Leave out judgments of quality or balance
   (harmonious, well balanced, interesting), bare intensity words (faint, strong) and comments
   about brewing. Never add a flavor the note doesn't clearly contain. For an abstract phrase
   ("tastes like mowing the lawn") give the descriptor it plainly means (grassy).
   - flavor: the descriptor, in the taster's words where possible (e.g. "red cherry").
   - quote: the exact words from the note it comes from, copied character for character.
2. For each flavor, list every Onyx flavor it matches as same or family under the rubric above,
   by id. Leave out unrelated ones. An identical texture word on both sides (juicy / juicy) is same."""


def _oneshot_day(note, onyx_notes):
    onyx = "\n".join(f"o{j}: {o}" for j, o in enumerate(onyx_notes))
    text = f"TASTER'S NOTE\n{note}\n\nONYX FLAVORS\n{onyx}"
    system = RUBRIC + "\n\n" + ONESHOT_TASK
    key = api_cache.make_key("mq_oneshot", ONESHOT["model"], ONESHOT["effort"], system, text)

    def call():
        resp = _anthropic().beta.messages.create(
            model=ONESHOT["model"], max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": text}],
            output_config={"effort": ONESHOT["effort"], "format": {"type": "json_schema", "schema": ONESHOT_SCHEMA}})
        if resp.stop_reason in ("refusal", "max_tokens"):
            raise RuntimeError(f"one-shot judge stopped with {resp.stop_reason}")
        u = resp.usage
        return {"flavors": json.loads(next(b.text for b in resp.content if b.type == "text"))["flavors"],
                "input_tokens": u.input_tokens + (u.cache_creation_input_tokens or 0),
                "cached_tokens": u.cache_read_input_tokens or 0, "output_tokens": u.output_tokens}
    return api_cache.cached("mq_oneshot", key, call)


def oneshot_judge(days):
    """days: [(season, day, taster, raw note, [Onyx flavors])]. One call per taster-day, straight from
    the raw note (no extraction step). Returns (flavor rows, per-cell grades, usage)."""
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda d: _oneshot_day(d[3], d[4]), days))
    flavors, cells, usage = [], [], []
    for (season, day, taster, note, onyx), res in zip(days, results):
        usage.append({"season": season, "day": day, "taster": taster,
                      **{k: res[k] for k in ("input_tokens", "cached_tokens", "output_tokens")}})
        for i, f in enumerate(res["flavors"]):
            flavors.append({"season": season, "day": day, "taster": taster, "i": i, "flavor": f["flavor"],
                            "quote": f["quote"], "quote_found": norm(f["quote"]) in norm(note)})
            best = {}
            for m in f["matches"]:
                j = int(m["onyx_id"].lstrip("o")) if m["onyx_id"].lstrip("o").isdigit() else -1
                if 0 <= j < len(onyx):
                    best[j] = max(best.get(j, 0.0), CREDIT[m["grade"]])
            for j, o in enumerate(onyx):
                credit = 1.0 if norm(f["flavor"]) == norm(o) else best.get(j, 0.0)
                cells.append({"season": season, "day": day, "taster": taster, "i": i, "flavor": f["flavor"],
                              "onyx_flavor": o, "credit": credit})
    return pd.DataFrame(flavors), pd.DataFrame(cells), pd.DataFrame(usage)
