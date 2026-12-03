"""Score one day's notes: extract → embed → match (Claude's grades, or embedding closeness; see
config.MATCHING) → score → winners. Shared by app.py and
score_day.py. All API calls are cached (api_cache), so re-scoring a day is free."""
import config
import scoring
from judge import grade as judge_grade
from openai_stuff import extract_tasting_notes, get_embeddings
from rarity_metrics import get_rarity_scores


def prepare(messages):
    """Extract descriptors, embed them and rarity-score them for each {name: free text}."""
    prepared = {}
    for name, message in messages.items():
        notes = [n for n in extract_tasting_notes(message).notes if n.strip()]
        emb = get_embeddings(notes) if notes else []
        rarity, wheel, dist = get_rarity_scores(notes, emb) if notes else ([], [], [])
        prepared[name] = {"notes": notes, "emb": emb, "rarity": [float(x) for x in rarity],
                          "wheel": [str(w) for w in wheel], "dist": [float(x) for x in dist]}
    return prepared


def compare(a, b, rule=None):
    """Score prepared descriptor set a against b (default rule: config.SCORING_RULE), by embedding
    closeness above the threshold."""
    if not a["notes"] or not b["notes"]:
        return {"score": 0.0, "closest_note": 0.0, "pairs": []}
    sim = scoring.similarity_matrix(a["emb"], b["emb"])
    return {"score": scoring.score(sim, rule or config.SCORING_RULE),
            "closest_note": scoring.closest_note(sim),
            "pairs": [{"mine": n1, "theirs": n2, "similarity": round(s, 4), "counted": c}
                      for n1, n2, s, c in scoring.explain(a["notes"], b["notes"], sim)]}


def compare_judged(a, b):
    """Score a taster (a) against an official source (b) with Claude's same / family / unrelated
    grades (config.MATCHING = "judge"). Pairs carry their credit (1 or 0.5 when counted)."""
    if not a["notes"] or not b["notes"]:
        return {"score": 0.0, "closest_note": 0.0, "tiebreak": 0.0, "pairs": []}
    sim = scoring.similarity_matrix(a["emb"], b["emb"])
    credit = judge_grade(a["notes"], b["notes"])
    score, tiebreak, pairing = scoring.score_credits(credit, sim, config.SCORING_RULE)
    pairs = [{"mine": a["notes"][i], "theirs": b["notes"][j], "similarity": round(s, 4),
              "credit": c, "counted": c > 0} for i, j, c, s in pairing]
    return {"score": score, "closest_note": scoring.closest_note(sim), "tiebreak": tiebreak,
            "pairs": sorted(pairs, key=lambda p: (-p["credit"], -p["similarity"]))}


def vs_official(a, b):
    return compare_judged(a, b) if config.MATCHING == "judge" else compare(a, b)


def score_entries(people_messages, official_messages, top_rarest=3):
    """
    Returns a JSON-friendly dict:
        extracted: {name: [descriptors]} for tasters and official sources
        vs:        {source: {taster: {score, closest_note, pairs}}}
        winners:   {source: taster name or 'tie'}
        agreement: {"A & B": {score, pairs}}
        rarest:    [{taster, note, rarity, closest_wheel_note}] (top N across tasters)
        rarity:    {taster: [{note, rarity, closest_wheel_note}]} for every descriptor
    """
    people = prepare(people_messages)
    official = prepare(official_messages)

    vs, winners = {}, {}
    for source, ref in official.items():
        vs[source] = {p: vs_official(d, ref) for p, d in people.items()}
        winners[source] = scoring.pick_winner(
            {p: (v["score"], v.get("tiebreak", v["closest_note"])) for p, v in vs[source].items()})

    names = list(people)
    agreement = {}
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            c = compare(people[names[i]], people[names[j]], rule=config.AGREEMENT_RULE)
            agreement[f"{names[i]} & {names[j]}"] = {"score": c["score"], "pairs": c["pairs"]}

    rarest = sorted(
        ({"taster": p, "note": n, "rarity": round(r, 4), "closest_wheel_note": w}
         for p, d in people.items() for n, r, w in zip(d["notes"], d["rarity"], d["wheel"])),
        key=lambda x: -x["rarity"])[:top_rarest]

    rarity = {p: [{"note": n, "rarity": round(r, 4), "closest_wheel_note": w}
                  for n, r, w in zip(d["notes"], d["rarity"], d["wheel"])] for p, d in people.items()}

    return {"extracted": {n: d["notes"] for n, d in {**people, **official}.items()},
            "vs": vs, "winners": winners, "agreement": agreement, "rarest": rarest, "rarity": rarity}
