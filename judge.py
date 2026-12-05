"""Flavor matching by Claude (config.MATCHING = "judge"), used from 2026 day 1 (decided 2026-12-02).

Claude grades every (taster flavor, Onyx flavor) pair for one taster-day in one call:
same = 1, family = ½, unrelated = 0, using the rubric below and the coffee flavor wheels. It
replaces embedding closeness above 0.5, which counted pairs like "cherry tomato" / "cherry".
The rubric is the one tested in docs/experiments/match-quality.md, with one change: every plain
chocolate word is the same flavor (cocoa / dark chocolate is a full match).

Calls are cached (api_cache kind "judge"), so re-scoring a day is free and gives the same grades.
"""
import json

import api_cache
import config
from openai_stuff import _anthropic

WHEEL = json.loads((config.ROOT / "data" / "counter_culture_flavor_wheel.json").read_text())

RUBRIC = """You grade pairs of coffee flavor descriptors for a blind coffee-tasting game. Each pair is two
flavor words or phrases, A and B. Grade how well they match as coffee flavors, using the
flavor wheels below to decide groups.

GRADES
- same (full credit): the same wheel entry. A synonym, or the entry plus a qualifier that is not
  its own entry. Examples: red cherry / cherry, tart cherry / cherry, sour cherry / cherry,
  grilled peach / peach, baked apple / apple, dried apricot / apricot, raw honey / honey,
  lime zest / lime,
  rosewater / rose, cocoa / chocolate, cocoa / dark chocolate, tart / sour.
- family (half credit): two different entries in the same innermost wheel group; or a group name
  and one of its entries; or a sour word and a tart fruit. Examples: raspberry / strawberry,
  peach / plum, pineapple / mango, walnut / almond, black tea / green tea, cherry / black cherry,
  orange / blood orange, berries / raspberry, stone fruit / peach, dried stone fruit / apricot,
  nutty / hazelnut, tart / lemon, citric acid / malic acid, hot chocolate / dark chocolate.
- unrelated (no credit): different groups, pairs that only share a word, and texture words.
  Examples: cherry tomato / cherry, brown spice / brown sugar, chocolate / vanilla,
  raspberry / cherry (Berry vs Stone Fruit), pineapple / strawberry, juicy / peach,
  fruity / cherry, sweet fruit / berries, Earl Grey tea / chamomile.

RULES
- Groups come from the Counter Culture wheel ("groups" in the JSON). Fruit is the only group with
  subgroups (Citrus, Apple/Pear, Melon, Grape, Tropical Fruit, Stone Fruit, Berry, Dried Fruit);
  two fruits are family only if they share a subgroup. The other groups have no subgroups.
- For terms Counter Culture lacks, use the SCA wheel additions ("sca_additions"). When both wheels
  have a term, Counter Culture's group wins (black tea is Vegetal, Earthy, Herb).
- A wheel group or subgroup name vs one of its entries is family, not same: nutty / hazelnut,
  stone fruit / peach, berries / raspberry, citrus / lemon.
- VAGUE FRUIT: a fruit word that names no subgroup or fruit (fruit, fruity, fruit bomb, sweet
  fruit, acidic fruit, bright fruit, fruit-forward) is same as another vague fruit word and
  unrelated to everything else, including a fruit subgroup (berries, stone fruit, citrus) and any
  specific fruit. The same goes for floral / flowery vs a specific flower: unrelated.
- Two separate wheel entries are family even if they share a word: cherry / black cherry,
  orange / blood orange. A qualifier that is not its own entry (red cherry, ripe peach,
  juicy peach) is still the same flavor as the entry.
- CHOCOLATE: every plain chocolate word is the same flavor as every other: chocolate, cocoa,
  cocoa powder, cacao, cacao nibs, dark, milk, bittersweet, semisweet and baker's chocolate,
  rich chocolate, fudge. A chocolate dish or a chocolate-coated thing (hot chocolate, chocolate
  cake, chocolate icing, brownie, chocolate-covered strawberries, chocolate orange) is family with
  a plain chocolate word. White chocolate is family with the others, not same.
- Terms on neither wheel go in the group they obviously belong to: cranberry is a Berry, oolong
  sits with the teas in Vegetal, Earthy, Herb.
- TEAS: only drinks made from the tea plant are teas: black, green, white and oolong tea, Earl
  Grey, chai, matcha. Two of these are family. An herbal "tea" is graded as the plant it is made
  from, not as a tea: chamomile, hibiscus and lavender are Floral, rooibos and mint are herbs.
  So Earl Grey tea / chamomile and black tea / hibiscus tea are unrelated.
- Acidity words are flavors (the Sour group). An acidity word is sour, tart, acidic, bright
  acidity, or a named acid (citric, malic, acetic...), alone or with a qualifier ("sour acidity",
  "bright tart finish"). Sour, tart, acidic and bright acidity are synonyms (same). A named acid vs
  a general acidity word is family, as are two different acids. An acidity word vs a tart fruit is
  family: any Citrus, green apple, currant, cranberry, sour cherry, tamarind, passion fruit, kiwi,
  pomegranate, rhubarb, rose hip, or another clearly tart fruit.
- A food or off-flavor with "sour" or "tart" in its name is not an acidity word. Grade it as that
  food: sour milk and sour cream are dairy, sourdough is bread, sour beer is fermented, tart crust
  is pastry. Sour or tart cherry is still cherry (same).
- A taste or cooking word on a fruit (tart, sweet, ripe, grilled, roasted, baked, stewed,
  poached, caramelized, dried) is a qualifier: grilled peach / peach and dried apricot / apricot
  are same. A dried subgroup name vs a fresh fruit in it is family: dried stone fruit / apricot,
  dried berries / blueberry.
- Textures never match anything: juicy, silky, syrupy, round, crisp, smooth, creamy body,
  mouthfeel words. Judge from the phrase: "cream" is a Sweet & Sugary flavor, "creamy body" is a
  texture. A phrase mixing a texture and a flavor ("crisp apple") is graded on its flavor part.
- Grade only the flavors. The order of A and B does not matter.

FLAVOR WHEELS (JSON)
""" + json.dumps(WHEEL, indent=1)

GRADES = ["same", "family", "unrelated"]
CREDIT = {"same": 1.0, "family": 0.5, "unrelated": 0.0}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["grades"], "properties": {
    "grades": {"type": "array", "items": {"type": "object", "additionalProperties": False,
               "required": ["id", "grade"], "properties": {
                   "id": {"type": "string"},
                   "grade": {"type": "string", "enum": GRADES}}}}}}


def _norm(text):
    return " ".join(str(text).lower().split())


def _call(text):
    resp = _anthropic().beta.messages.create(
        model=config.JUDGE_MODEL, max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        system=[{"type": "text", "text": RUBRIC, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": text}],
        output_config={"effort": config.JUDGE_EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}})
    if resp.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"flavor judge stopped with {resp.stop_reason}")
    grades = json.loads(next(b.text for b in resp.content if b.type == "text"))["grades"]
    return {"grades": grades, "served_by": getattr(resp, "model", config.JUDGE_MODEL)}


def grade(mine, theirs):
    """Credit matrix (len(mine) x len(theirs)) of 1 / 0.5 / 0. Identical text is always 1, even for
    a texture word (a taster's "juicy" vs Onyx's "juicy")."""
    if not mine or not theirs:
        return [[0.0] * len(theirs) for _ in mine]
    ids = [(f"t{i}o{j}", a, b) for i, a in enumerate(mine) for j, b in enumerate(theirs)]
    text = ("A taster's flavors and Onyx's official flavors for one coffee. Grade every pair (A is the "
            "taster's flavor, B is Onyx's). Return one entry per id.\n\n"
            + "\n".join(f"{i}: A = {a!r} | B = {b!r}" for i, a, b in ids))
    key = api_cache.make_key(config.JUDGE_MODEL, config.JUDGE_EFFORT, RUBRIC, text)
    res = api_cache.cached("judge", key, lambda: _call(text))
    by_id = {g["id"]: g["grade"] for g in res["grades"]}
    return [[1.0 if _norm(a) == _norm(b) else CREDIT[by_id.get(f"t{i}o{j}", "unrelated")]
             for j, b in enumerate(theirs)] for i, a in enumerate(mine)]
