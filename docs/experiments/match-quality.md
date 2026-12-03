# Experiment: better flavor matching

Status: **all steps run; scored against model labels** · Written 2026-12-02 · Owner: Caitlin

## Why

The score depends on deciding which of a taster's flavors "match" which of Onyx's. Today two
flavors match when their OpenAI embedding closeness (cosine similarity) is above 0.5. Embeddings
measure how related two phrases are in general language, not whether they taste alike. Day 1 of
2026 counted a taster's **cherry tomato → cherry** (0.65) as a match.

It isn't a one-off. Of 2025's ~73 counted matches, about 15 look wrong or doubtful:

| Closeness | Pair | Problem | Rubric grade |
|---|---|---|---|
| 0.74 | brown spice → brown sugar | shares a word | 0 (Spice vs Sweet) |
| 0.74 | crisp tart → crisp apple | shares a word | ½ if the apple is a tart one, else 0 ("crisp" is a texture) |
| 0.65 | cherry tomato → cherry | shares a word | 0 (Vegetal vs Stone Fruit) |
| 0.56 | pineapple → strawberry | both "fruit" | 0 (Tropical vs Berry) |
| 0.54 | chocolate → vanilla | both sweet things | 0 (Chocolate vs Sweet) |
| 0.50 | peanut butter → apple butter | shares a word | 0 (Nut vs Fruit) |

A cutoff can't fix this. Good and bad matches overlap in closeness: brown spice → brown sugar
(wrong) scores 0.74, while red cherry → cherry (right) scores 0.75 and black tea → sweet tea (right)
scores 0.64.

## Question

Which way of grading a pair of flavors agrees best with the rubric, at acceptable cost and
complexity? And does using it change who wins days?

## What counts as a match (the rubric)

Every (taster flavor, Onyx flavor) pair gets one of three grades.

**The wheels.** Groups come from the
[Counter Culture Taster's Flavor Wheel](https://counterculturecoffee.com/cdn/shop/files/flavor-wheel_1280x.png).
For terms it doesn't have, such as sour, winey and fermented, use the
[SCA/WCR Coffee Taster's Flavor Wheel](https://notbadcoffee.com/flavor-wheel-en/). Both are written
out in `data/counter_culture_flavor_wheel.json`.
- On Counter Culture, Fruit is split into subgroups: Citrus, Apple/Pear, Melon, Grape, Tropical
  Fruit, Stone Fruit, Berry and Dried Fruit. Its other groups have none: Floral, Chocolate,
  Sweet & Sugary, Nut, Grain & Cereal, Roast, Spice, Savory, and Vegetal/Earthy/Herb.
- The SCA wheel adds four groups: Sour, Alcohol/Fermented, Papery/Musty and Chemical. Its other
  extra terms fold into the matching Counter Culture group, e.g. hay-like → Vegetal,
  brown spice → Spice.
- When both wheels have a term, Counter Culture's group wins. For example, black tea is Vegetal on
  Counter Culture and Floral on SCA, so it's Vegetal.

| Grade | Credit | Meaning | Examples |
|---|---|---|---|
| **same** | 1 | The same wheel entry: a synonym, or the entry plus a qualifier that isn't its own entry | red cherry / cherry, raw honey / honey, lime zest / lime, rosewater / rose, cocoa / chocolate, tart / sour |
| **family** | ½ | Two different entries in the same innermost group; a group name and one of its entries; a sour word and a tart fruit | raspberry / strawberry, peach / plum, pineapple / mango, walnut / almond, black tea / green tea, cherry / black cherry, orange / blood orange, fruity / cherry, nutty / hazelnut, tart / lemon, citric acid / malic acid |
| **unrelated** | 0 | Different groups, pairs that only share a word, and texture words | cherry tomato / cherry, brown spice / brown sugar, chocolate / vanilla, raspberry / cherry (Berry vs Stone Fruit), pineapple / strawberry, juicy / peach |

**Decisions** (Caitlin, 2026-12-02):
- **General vs specific is family, not same:** fruity → cherry, nutty → hazelnut.
- **Fruits in the same wheel subgroup are family.** Use the wheel's real subgroups. Cherry is a
  Stone Fruit, not a Berry, so raspberry / cherry is unrelated. Pineapple / mango are both
  Tropical Fruit, so they're family.
- **Two separate wheel entries are family even if they share a word:** cherry / black cherry,
  orange / blood orange, milk / dark chocolate. A qualifier that isn't its own entry
  (red cherry, ripe peach) is still the same flavor.
- **Terms not on either wheel go in the group they obviously belong to:** cranberry → Berry,
  oolong → the teas in Vegetal/Earthy/Herb. If the group isn't obvious, the labelers say so.
- **Acidity words are flavors** (the SCA Sour group):
  - General sour words are synonyms of each other: sour, tart, acidic, bright acidity.
  - A named acid against a general sour word is *family* (citric acid / tart), and so are two
    different acids (citric / malic).
  - **A sour word with no sour match is *family* with a tart fruit:** any Citrus, green apple,
    currant, cranberry, sour cherry, tamarind, passion fruit, kiwi, pomegranate or rhubarb. The
    list is in the JSON, and labelers can judge other clearly tart fruits.
- **Textures never match, except an exact match to Onyx's own texture word** (decided later on
  2026-12-02): a taster's "juicy" against Onyx's "juicy" is *same*; "juicy" against "silky" or
  "peach" is 0. Textures: juicy, silky, syrupy, round, crisp, and creamy *body*. Judge from
  context. "Cream" as a flavor is a Sweet & Sugary entry, but "creamy mouthfeel" is a texture.

**To watch:** Vegetal/Earthy/Herb is one big slice on Counter Culture, with no subgroups. Taken
strictly, soil / mint or tomato / black tea would be *family*. Keep it as the wheel has it for now,
and look at the test-set disagreements in that group before deciding whether to split it.

## Data

All of this is already on disk, and 2025 is already run through Claude and cached.

| Season | Notes | Flavor pairs | Notes |
|---|---|---|---|
| 2024 | 136 notes, 11 tasters, 17 days with Onyx notes (`CoffeeAdvent/daily_notes.py`) | about 2,500–3,000 (est.) | Needs extraction with today's Claude setup (~$0.40) |
| 2025 | 66 notes, 4 tasters, 21 days | 1,340 (1,225 unique) | 67 counted as matches today, 93 pairs above 0.5, 205 in 0.40–0.50 |
| 2026 | grows ~5 notes a day | ~110 a day | Live, unseen data for a final check |

**The candidates to label** are pairs with closeness at least 0.35, plus a random sample of 100
pairs below 0.35. The sample checks that true matches really are rare down there. Count each
unique (flavor, flavor) pair once, after lowercasing and trimming.

## Labels: two models

1. **Two models label every candidate pair:** Claude (Opus 5.5, high effort) and GPT-6.2 Astra
   (high effort). Both get the rubric, the decisions above and the wheel JSON. Each returns a
   grade, a confidence (high / medium / low) and a one-line reason. Each pair is asked in both
   orders, to catch inconsistency.
   - **Why two:** the judges we test come from both companies (B is OpenAI, C and D are Claude).
     Labels from one company would favor that company's judge. Two different model families
     agreeing is also stronger evidence than one model's confidence.
2. **The answer key is the majority of the four grades** (two models, two orders). Pairs below
   0.35 closeness that weren't sampled are assumed unrelated.
3. **The test set** is 151 unique pairs drawn from both seasons, spread across closeness levels,
   plus the six known bad pairs. It is never used for training or tuning.

**No human grading (decided 2026-12-02).** The rubric is rule-based on the flavor wheels, so the
models can apply it consistently, and the experiment is scored against their labels. The private
review sheet ("Coffee Advent flavor-pair review") and `review.py` stay in place but aren't used.

**What this costs us:**
- **Circularity.** Both Claude judges are related to a labeler, so their scores are flattered.
  Read C's and D's lead over B with that in mind.
- **The rubric may be stricter than the group.** Before the decision, Caitlin graded 132 queue
  pairs. On 56 checked against the models, she differed from all four model grades on 17, and
  gave more credit on 15. The pattern: chocolate variants (cocoa / dark chocolate, fudge /
  dark chocolate) feel like full matches; the same fruit in another form (raisin / grape,
  raisins / wine), all teas, and broad fruit words (red, orchard, tropical fruit) feel like
  family. The rubric was left as it is. Loosening it means re-running the judges (about $4) and,
  for a fair regression, re-labeling the affected pairs (about $3).

## Methods compared

| | Method | How it decides | Cost per day |
|---|---|---|---|
| **0** | Baseline (today) | Embedding closeness above 0.5 counts, weighted by closeness | ~0 (already cached) |
| **A** | Logistic regression (or a shallow decision tree) | Learns from a few signals per pair: closeness; closeness of the main word (the last word, e.g. "tomato" in cherry tomato); shared-word overlap; same wheel group; closeness with coffee context ("a coffee that tastes like …") | ~0 after training |
| **B** | Decision model: OpenAI Decisions API (`gpt-6-luna`) | One `choice` question per pair (same / family / unrelated, with descriptions). Returns probabilities, used as credit = P(same) + ½ P(family) | under a cent per season |
| **C** | Claude as judge (Opus 5.5, low effort) | Structured output grading each pair, in one call per taster-day | a few cents |
| **D** | One-shot judge (Opus 5.5, low effort) | No extraction step: one call per taster-day takes the raw note and Onyx's flavor list, lists the taster's flavors (each with an exact quote from the note) and grades each against Onyx's | a few cents |
| *opt.* | Jev | Same question as B | unknown |

**Method A carried forward: A6** (closeness, same wheel group, coffee-context closeness; decided
2026-12-02). In the ablation, main-word closeness and shared-word overlap added nothing, and
dropping them changed macro-F1 by less than the cross-validation noise. A1–A5 stay in the report
as the step-by-step build-up. A7 (no plain closeness) scored within noise of A6 too.

Jev is optional: it means a new company sees the group's notes, and its access and price are
unclear. OpenAI already sees them for embeddings. The Strands Decider is out for now.

**How methods A–C are used in scoring:** grade every pair in the taster × Onyx grid, then pick the
best one-to-one pairing by credit, as today. Then apply the same F2 formula with the credit in
place of closeness. A pair with zero credit never counts.

**Method D (added 2026-12-02).** D replaces both extraction and matching, so its flavors don't
line up with the answer key's pairs and it gets no pair-level metrics. It is measured at the day
level instead (`oneshot.py`):

1. Daily winners against the answer key, plus how far each taster-day score is from the key's.
2. Known bad pairs: whether the flavor D builds from the bad phrase gets credit for that Onyx flavor.
3. Extraction drift: D's flavor list against today's extraction, and whether every quote is
   really in the note.
Not done: a test that doesn't depend on extraction, which would need a person to grade Onyx's
flavors against raw notes. So C and D are compared only through the answer key, which is built
on today's extracted flavors and favors C.

Results (2026-12-02): D matched the key's winner on 30 of 38 days (C: 34), got
all 7 known-bad taster-days right, and cost about a third of C. 80% of today's extracted flavors
appear word for word in D's list, and every quote was found in its note. Three of D's eight winner
misses are exact ties: with only three credit levels, two tasters can tie on score and on closest
note. Any graded method needs a tiebreak other than closeness before it is used for scoring.

## How we measure

**Splits.** Pool 2024 and 2025, rather than training on one season and testing on the other. The
seasons differ: different tasters, and the 2025 group was more experienced. A season split would
test "does it carry over to a new group", which isn't our question. Mixing gives the model both
writing styles to learn from.
- The **test set** (151 pairs, both seasons) is held out from everything.
- The remaining labeled pairs are split into **5 folds by unique pair**, so the same flavor pair
  (e.g. chocolate / dark chocolate, which recurs) is never in both training and testing. Folds are
  balanced by season and grade.
- **Only method A is trained,** so the folds exist only for A. Methods 0, B and C never see the
  labels.
- **Is there enough data?** Probably, but only for a small model. We expect about 700–1,200 unique
  candidate pairs, and about 60–120 of them graded *same*, the rarest grade. A rule of thumb is
  10–20 examples of the rarest grade per signal, so A's 5 signals need about 50–100. To keep the
  numbers steady, repeat the 5-fold split 5 times with different shuffles and average. Once the
  real counts are in (step 2): if *same* has fewer than ~50 pairs, use 3 folds, or train A as a
  yes/no "credit > 0" model.
- **Method A:** choose its signals and settings by 5-fold cross-validation. Then train on all
  non-test pairs, and report it on the test set.
- **For re-scoring whole seasons,** every pair needs a credit from a model that never saw it.
  Non-test pairs use their out-of-fold prediction, and test pairs use the final model.
- **Report results per season too** (2024 vs 2025), to check whether the experience gap matters
  rather than assume it.

**Pair-level** (against the test-set labels):
- Accuracy and macro-F1 over the three grades.
- For "counts as a match" (credit > 0): precision and recall.
- **Brier score**, for A and B, which give probabilities. It's the average squared gap between the
  probability a method gave each grade and what the label was (1 for the right grade, 0 for
  the others). 0 is perfect. Always guessing a third for each grade gives about 0.67. It matters
  here because credit is computed from the probabilities: a method that says "90% same" but is
  right only half the time inflates scores.
- **Known bad pairs:** how many of the six above each method grades as the rubric says (N of 6).

**Season-level:** re-score 2024 and 2025 (38 days) with each method, and with the answer key as a
perfect judge.
- How many daily winners match the perfect judge's (out of 38)?
- How well do daily scores line up (rank correlation)?
- One rubric check: the perfect judge with half credit vs without it (family = 0). How many
  winners does half credit change?

**Practical:** cost per day, speed, whether results are repeatable (all calls are cached anyway),
and how much code it adds.

## How we decide

Pick the **simplest method that is within 0.05 macro-F1 of the best one**, if it also picks the
same daily winner as the perfect judge on at least 90% of days and costs under $0.05 a day. If
nothing beats the baseline by a clear margin, keep the baseline. The labeled set still tells us how
wrong it is.

If a new method wins, unlock the scoring settings, re-score 2026 so far, and note the change in
`CLAUDE.md`.

## The write-up

The output is a **brief, ablation-style report** (`docs/experiments/match-quality-report.md`): one
results table, a short paragraph on what it shows, the decision, and a few example pairs each
method gets wrong.

| Row | Macro-F1 | Match precision | Match recall | Brier | Known bad pairs (of 6) | Winners agreeing (of 38) | Cost/day |
|---|---|---|---|---|---|---|---|
| 0 · Embedding closeness > 0.5 (today) | | | | | | | |
| A1 · closeness only | | | | | | | |
| A2 · + main-word closeness | | | | | | | |
| A3 · + shared-word overlap | | | | | | | |
| A4 · + same wheel group | | | | | | | |
| A5 · + coffee-context closeness (full A) | | | | | | | |
| B · OpenAI Decisions | | | | | | | |
| C · Claude judge | | | | | | | |
| D · One-shot judge (day-level columns only) | | | | | | | |
| Perfect judge without half credit | | | | | | | |

The A rows add one signal at a time, so the table shows what each signal buys. Results by season
go in a second, smaller table.

## Steps

Code is in `experiments/match_quality/`. Outputs go to `analysis/match_quality/` (gitignored).

1. ~~Settle the open rubric questions~~ Done 2026-12-02 (see Decisions above).
2. ~~Extract 2024 notes and build the candidate pairs~~ Done (`pairs.py`): 38 days, 4,380 pair
   occurrences, 3,781 unique pairs, 1,531 candidates.
3. ~~Draw the test set~~ Done (`labels.py`): 151 pairs (145 by closeness band, plus the six known
   bad pairs; cherry tomato / cherry comes from 2026 day 1).
4. ~~Model labels~~ Done (`labels.py`, $15.50): Claude Opus 5.5 and GPT-6.2 Astra, both at high
   effort, both orders. All four grades agree with high confidence on 1,200 pairs.
5. ~~Human labeling~~ Dropped 2026-12-02 (see Labels above).
6. ~~Run every method~~ Done (`evaluate.py`; Claude judge ~$3, Decisions ~$0.07).
7. ~~Run method D~~ Done (`oneshot.py`, about $1).
8. Decide. The results write-up is `docs/experiments/match-quality-blog.md`.

## Risks

- **A small test set.** With ~150 pairs, small differences between methods are noise. Treat
  differences under ~0.05 as ties.
- **Partial credit is subjective.** The *family* grade is where people disagree most, and with no
  human grading nothing measures it. Caitlin's spot grades suggest the rubric is stricter than
  the group. Vegetal/Earthy/Herb is the group to watch.
- **The labelers can share blind spots.** Two models agreeing isn't proof, and with no
  human audit nothing measures how often agreed labels are wrong.
- **The seasons differ.** Different tasters and experience levels. The per-season table shows
  whether that matters.
- **New products.** The decision APIs are weeks old, and their published accuracy figures come
  from the vendors themselves.
