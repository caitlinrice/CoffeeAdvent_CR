"""The grading rubric given to every model (labelers and judges). Mirrors the 'What counts as a
match' section of docs/experiments/match-quality.md. Changing this text changes cache keys, so
every model label is re-run."""
import json
from pathlib import Path

WHEEL = json.loads((Path(__file__).resolve().parents[2] / "data" / "counter_culture_flavor_wheel.json").read_text())

RUBRIC = """You grade pairs of coffee flavor descriptors for a blind coffee-tasting game. Each pair is two
flavor words or phrases, A and B. Grade how well they match as coffee flavors, using the
flavor wheels below to decide groups.

GRADES
- same (full credit): the same wheel entry. A synonym, or the entry plus a qualifier that is not
  its own entry. Examples: red cherry / cherry, raw honey / honey, lime zest / lime,
  rosewater / rose, cocoa / chocolate, tart / sour.
- family (half credit): two different entries in the same innermost wheel group; or a group name
  and one of its entries; or a sour word and a tart fruit. Examples: raspberry / strawberry,
  peach / plum, pineapple / mango, walnut / almond, black tea / green tea, cherry / black cherry,
  orange / blood orange, fruity / cherry, nutty / hazelnut, tart / lemon, citric acid / malic acid.
- unrelated (no credit): different groups, pairs that only share a word, and texture words.
  Examples: cherry tomato / cherry, brown spice / brown sugar, chocolate / vanilla,
  raspberry / cherry (Berry vs Stone Fruit), pineapple / strawberry, juicy / peach.

RULES
- Groups come from the Counter Culture wheel ("groups" in the JSON). Fruit is the only group with
  subgroups (Citrus, Apple/Pear, Melon, Grape, Tropical Fruit, Stone Fruit, Berry, Dried Fruit);
  two fruits are family only if they share a subgroup. The other groups have no subgroups.
- For terms Counter Culture lacks, use the SCA wheel additions ("sca_additions"). When both wheels
  have a term, Counter Culture's group wins (black tea is Vegetal, Earthy, Herb).
- General vs specific is family, not same: fruity / cherry, nutty / hazelnut, stone fruit / peach,
  chocolate / dark chocolate.
- Two separate wheel entries are family even if they share a word: cherry / black cherry,
  orange / blood orange, milk chocolate / dark chocolate. A qualifier that is not its own entry
  (red cherry, ripe peach, juicy peach) is still the same flavor as the entry.
- Terms on neither wheel go in the group they obviously belong to: cranberry is a Berry, oolong
  sits with the teas in Vegetal, Earthy, Herb. If the group is genuinely unclear, say so in your
  reason and use low confidence.
- Acidity words are flavors (the Sour group). Sour, tart, acidic and bright acidity are synonyms
  (same). A named acid vs a general sour word is family, as are two different acids. A sour word
  vs a tart fruit is family: any Citrus, green apple, currant, cranberry, sour cherry, tamarind,
  passion fruit, kiwi, pomegranate, rhubarb, or another clearly tart fruit.
- Textures never match anything: juicy, silky, syrupy, round, crisp, smooth, creamy body,
  mouthfeel words. Judge from the phrase: "cream" is a Sweet & Sugary flavor, "creamy body" is a
  texture. A phrase mixing a texture and a flavor ("crisp apple") is graded on its flavor part.
- Grade only the flavors. The order of A and B does not matter.

FLAVOR WHEELS (JSON)
""" + json.dumps(WHEEL, indent=1)

GRADES = ["same", "family", "unrelated"]
CREDIT = {"same": 1.0, "family": 0.5, "unrelated": 0.0}
