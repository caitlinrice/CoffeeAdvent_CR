# Experiment: better flavor matching

Status: **steps 2–6 run; waiting on human labels** · Written 2026-12-02 · Owner: Caitlin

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

Which way of grading a pair of flavors agrees best with a careful human, at acceptable cost and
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
  oolong → the teas in Vegetal/Earthy/Herb. If the group isn't obvious, a person decides.
- **Acidity words are flavors** (the SCA Sour group):
  - General sour words are synonyms of each other: sour, tart, acidic, bright acidity.
  - A named acid against a general sour word is *family* (citric acid / tart), and so are two
    different acids (citric / malic).
  - **A sour word with no sour match is *family* with a tart fruit:** any Citrus, green apple,
    currant, cranberry, sour cherry, tamarind, passion fruit, kiwi, pomegranate or rhubarb. The
    list is in the JSON, and reviewers can judge other clearly tart fruits.
- **Textures never match, except an exact match to Onyx's own texture word** (decided later on
  2026-12-02): a taster's "juicy" against Onyx's "juicy" is *same*; "juicy" against "silky" or
  "peach" is 0. Textures: juicy, silky, syrupy, round, crisp, and creamy *body*. Judge from
  context. "Cream" as a flavor is a Sweet & Sugary entry, but "creamy mouthfeel" is a texture.

**To watch:** Vegetal/Earthy/Herb is one big slice on Counter Culture, with no subgroups. Taken
strictly, soil / mint or tomato / black tea would be *family*. Keep it as the wheel has it for now,
and look at the gold-set disagreements in that group before deciding whether to split it.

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

## Labels: two models first, people for the hard cases

1. **Two models label every candidate pair:** Claude (Opus 5.5, high effort) and an OpenAI
   reasoning model (its strongest at the time; record the exact id in the report). Both get the
   rubric, the decisions above and the wheel JSON. Each returns a grade, a confidence
   (high / medium / low) and a one-line reason. Each pair is asked in both orders, to catch
   inconsistency. Cost: a few dollars in total.
   - **Why two:** the judges we test come from both companies (B is OpenAI, C is Claude). Labels
     from one company would favor that company's judge. Two different model families agreeing is
     also stronger evidence than one model's confidence.
2. **Auto-label or send to a person.** A pair is auto-labeled when both models give the same grade,
   in both orders, with high confidence. Everything else goes to the human queue, which includes:
   - every pair the two models disagree on
   - every pair where one model's two orders disagree
   - every low- or medium-confidence pair
   - a random 10% of the auto-labeled pairs, to estimate how often the agreed labels are wrong
3. **People label blind.** Reviewers see only the two flavors and the instructions below, never a
   model's grade, so the models can't anchor them. The review sheet is a new private Google Sheet,
   not the group's sheet. Pairs are shuffled, and nothing shows the day or who wrote them.
4. **The gold test set** is 150 unique pairs drawn from both seasons, spread across closeness
   levels. **Every one is labeled by a person**, blind.
   - Caitlin and Shervin both label the same 50, to measure how often two people agree
     (Cohen's kappa). That agreement is the ceiling for any method.
   - Gold pairs are never used for training or tuning.

**Circularity:** both judges under test are related to a labeler. So every method is scored only
against the human gold set, never against the model labels. The report also lists each labeler's
own accuracy on the gold set.

### Reviewer instructions

Paste these at the top of the review sheet.

> **Grading flavor pairs**
>
> Each row has two flavors: one a taster wrote, one from Onyx's official notes. Grade how well
> they match. You won't see what the computer said, on purpose. Grade each row on its own, and
> don't look anything up about the coffee.
>
> **Use the flavor wheels to decide what's in the same family.**
> - First the Counter Culture wheel:
>   https://counterculturecoffee.com/cdn/shop/files/flavor-wheel_1280x.png
> - For words it doesn't have (sour, winey, fermented, papery...), the SCA wheel:
>   https://notbadcoffee.com/flavor-wheel-en/
>
> If the two wheels disagree, go with Counter Culture.
>
> - **1 = Same flavor.** The same entry on the wheel, a synonym, or that entry with an extra word
>   that isn't its own entry: red cherry / cherry, raw honey / honey, cocoa / chocolate, tart / sour.
> - **½ = Same family.**
>   - Two different entries in the same group. For fruit, that means the same fruit subgroup
>     (Citrus, Berry, Stone Fruit, Tropical...): raspberry / strawberry, peach / plum,
>     cherry / black cherry.
>   - A group name and something in it: fruity / cherry, nutty / hazelnut.
>   - A sour word and a tart fruit: tart / lemon.
> - **0 = No match.**
>   - Different groups: raspberry / cherry (Berry vs Stone Fruit), chocolate / vanilla.
>   - Pairs that only share a word: cherry tomato / cherry, brown spice / brown sugar.
>   - Texture words never match (juicy, silky, syrupy, crisp, creamy body), unless both sides are
>     the same texture word: juicy / juicy is 1.
>
> If a word isn't on either wheel, put it where it obviously belongs (cranberry is a berry). If
> you're unsure, give your best guess and tick **Unsure**. Use the comment box for anything odd.

Sheet columns: `pair_id`, `taster_flavor`, `onyx_flavor`, `grade` (1 / ½ / 0, dropdown),
`unsure` (checkbox), `comment`.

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
as the step-by-step build-up. Re-check A6 against A7 (no plain closeness) by cross-validation once
the human grades are in.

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
4. *Later, with people:* about 30 taster-days where a person reads the raw note and grades each
   Onyx flavor directly (1, ½, 0). It doesn't depend on any extraction, so it is the fair test of
   C against D. Plus a second, uncached run of D on those days to check its grades are stable.

First results (provisional, 2026-12-02): D matched the key's winner on 30 of 38 days (C: 34), got
all 7 known-bad taster-days right, and cost about a third of C. 80% of today's extracted flavors
appear word for word in D's list, and every quote was found in its note. Three of D's eight winner
misses are exact ties: with only three credit levels, two tasters can tie on score and on closest
note. Any graded method needs a tiebreak other than closeness before it is used for scoring.

## How we measure

**Splits.** Pool 2024 and 2025, rather than training on one season and testing on the other. The
seasons differ: different tasters, and the 2025 group was more experienced. A season split would
test "does it carry over to a new group", which isn't our question. Mixing gives the model both
writing styles to learn from.
- The **gold set** (150 pairs, both seasons) is held out from everything.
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
  non-gold pairs, and report it on the gold set.
- **For re-scoring whole seasons,** every pair needs a credit from a model that never saw it.
  Non-gold pairs use their out-of-fold prediction, and gold pairs use the final model.
- **Report results per season too** (2024 vs 2025), to check whether the experience gap matters
  rather than assume it.
- **2026 as a later check:** around day 12, label a blind sample of 2026 pairs and confirm the
  chosen method holds up.

**Pair-level** (against the gold labels):
- Accuracy and macro-F1 over the three grades.
- For "counts as a match" (credit > 0): precision and recall.
- **Brier score**, for A and B, which give probabilities. It's the average squared gap between the
  probability a method gave each grade and what the gold label was (1 for the right grade, 0 for
  the others). 0 is perfect. Always guessing a third for each grade gives about 0.67. It matters
  here because credit is computed from the probabilities: a method that says "90% same" but is
  right only half the time inflates scores.
- **Known bad pairs:** how many of the six above each method grades as the rubric says (N of 6).

**Season-level:** re-score 2024 and 2025 (38 days) with each method, and with the gold labels as a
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
| Human vs human (ceiling, 50-pair overlap) | | | | | | | |
| Claude labeler vs gold | | | | | | | |
| OpenAI labeler vs gold | | | | | | | |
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
3. ~~Draw the gold set~~ Done (`labels.py`): 151 pairs (145 by closeness band, plus the six known
   bad pairs; cherry tomato / cherry comes from 2026 day 1). 50 of them are the overlap.
4. ~~Model labels~~ Done (`labels.py`, $15.50): Claude Opus 5.5 and GPT-6.2 Astra, both at high
   effort, both orders. 1,200 pairs auto-labeled; 394 non-gold pairs in the review queue.
5. **Human labeling, blind.** The private sheet "Coffee Advent flavor-pair review" has the
   instructions and three tabs. When grades are in, export each tab to
   `analysis/match_quality/filled_<gold|overlap|queue>.csv` (or ask Claude to pull them) and run
   `python -m experiments.match_quality.review ingest`.
6. ~~Run every method~~ Done (`evaluate.py`; Claude judge ~$8, Decisions ~$0.07).
7. ~~Run method D~~ Done (`oneshot.py`, about $1). Steps 1–3 above; the 30-day human tab is still to build.
8. Re-run `python -m experiments.match_quality.evaluate` after step 5. It writes
   `analysis/match_quality/report.md`; it says PROVISIONAL until every gold pair has a human grade.
   Re-run `oneshot.py` too. Then copy the final report to `docs/experiments/match-quality-report.md` and decide.

## Risks

- **A small gold set.** With ~150 pairs, small differences between methods are noise. Treat
  differences under ~0.05 as ties.
- **Partial credit is subjective.** The *family* grade is where people will disagree most. The
  two-person overlap measures that, and Vegetal/Earthy/Herb is the group to watch.
- **The labelers can share blind spots.** Two models agreeing isn't proof. The 10% audit of
  auto-labels measures how often agreed labels are wrong.
- **The seasons differ.** Different tasters and experience levels. The per-season table shows
  whether that matters.
- **New products.** The decision APIs are weeks old, and their published accuracy figures come
  from the vendors themselves.
