# Cherry tomato is not cherry: grading flavor matches in a coffee tasting game

*December 2026 · Results are provisional until the human-graded test set is finished.*

Every December a group of us taste the Onyx Coffee advent calendar blind. Each morning we write
tasting notes, and a small program scores whose notes came closest to Onyx's official ones. On day
1 of this year, someone's "cherry tomato" was counted as a match for Onyx's "cherry". Everyone
could see that was wrong. This post is about why it happened, and what we found when we tried to
fix it properly.

## How the scoring works, and why it slips

The scorer uses a language model to pull flavor words out of each note ("earthy tomato soup with
an acidic finish" becomes *tomato soup*, *acidic*). It then turns every flavor into an embedding,
a list of numbers that places phrases with related meanings near each other. Two flavors "match"
when their embeddings are close enough: a cosine similarity above 0.5.

The trouble is that embeddings measure how related two phrases are in ordinary language, not
whether they taste alike. "Cherry tomato" and "cherry" share a word, so they sit close together
(0.65). Looking back at 2025, about 15 of the 73 counted matches looked wrong or doubtful:

| Closeness | Pair | Why it matched |
|---|---|---|
| 0.74 | brown spice → brown sugar | shares a word |
| 0.74 | crisp tart → crisp apple | shares a word |
| 0.65 | cherry tomato → cherry | shares a word |
| 0.56 | pineapple → strawberry | both fruit |
| 0.54 | chocolate → vanilla | both sweet |
| 0.50 | peanut butter → apple butter | shares a word |

A stricter cutoff doesn't help, because good and bad matches overlap. "Brown spice → brown sugar"
(wrong) scores 0.74, while "red cherry → cherry" (right) scores 0.75. To fix this we needed a
different kind of judgment, and a way to tell which fix was best.

## Step one: write down what a match is

Before comparing methods, we needed an answer key. We settled on three grades:

- **Same (full credit):** the same flavor, a synonym, or the flavor plus a qualifier. *Red cherry /
  cherry, raw honey / honey.*
- **Family (half credit):** different flavors in the same group on a coffee flavor wheel. *Raspberry
  / strawberry, peach / plum.*
- **Unrelated (no credit):** everything else, including pairs that only share a word.

"Same group" is where it gets subjective, so we tied it to a published reference: the
**Counter Culture Taster's Flavor Wheel**, with the **SCA/WCR wheel** filling gaps such as sour and
fermented flavors. A handful of decisions made the edges concrete:

- General versus specific is family, not same: *fruity / cherry, nutty / hazelnut*.
- Fruits are family only if they share the wheel's subgroup. Cherry is a stone fruit, not a berry,
  so *raspberry / cherry* is unrelated.
- Acidity words are flavors. *Tart* and *sour* are the same; a sour word against a tart fruit
  (*tart / lemon*) is family.
- Texture words (*juicy, silky, syrupy*) never match a flavor. One exception came up later: Onyx
  sometimes lists textures itself, so an exact match to Onyx's own word (*juicy / juicy*) counts.

## Step two: label a lot of pairs, cheaply and honestly

We used every past season with official notes: 17 days from 2024 and 21 from 2025, with 202
taster notes between them. Every taster flavor paired with every Onyx flavor gave 4,380 pairs,
3,781 of them unique. Most are obviously unrelated, so we kept the 1,531 with similarity of at
least 0.35, plus a random 100 below that to check nothing was hiding there.

Grading 1,531 pairs by hand is tedious, so models did the first pass. Two of them, from different
companies, labeled every pair: **Claude Opus 5.5** and **OpenAI's GPT-6.2 Astra**, both at high
effort, each given the rubric and the wheels. Every pair was asked twice, in both orders, to catch
inconsistency.

Using two labelers mattered for two reasons. The methods we wanted to test included both an
OpenAI model and a Claude model, and labels from one company would favor that company's judge.
And two different model families agreeing is better evidence than one model being confident.

The labelers were very consistent. Each gave the same grade in both orders 99% of the time, and
the two models agreed with each other on 98% of pairs. 1,200 pairs got the same high-confidence
grade from all four passes and were labeled automatically. The rest went into a review queue:

- 394 pairs where the models disagreed, changed their minds with the order, or weren't confident,
  plus a random 10% of the automatic labels as a spot check.
- A separate **gold test set** of 151 pairs, spread across similarity levels and including the six
  known bad pairs, to be graded entirely by people.

People grade blind: the review sheet shows only the two flavors and the rubric, never a model's
grade, so the models can't anchor them. Two of us grade the same 50 test pairs, which tells us how
often two careful humans agree. That agreement is the ceiling any method can reach.

## Step three: four ways to grade a pair

**Today's matching.** Embedding closeness above 0.5, as described above.

**A logistic regression.** A small, transparent model trained on the labeled pairs, using a few
signals per pair. We built it up one signal at a time to see what each one bought:

| Variant | Signal added | Macro-F1 |
|---|---|---|
| A1 | Embedding closeness | 0.72 |
| A2 | + closeness of the last word ("tomato" vs "cherry") | 0.68 |
| A3 | + share of words in common | 0.69 |
| A4 | + whether both land in the same flavor-wheel group | 0.82 |
| A5 | + closeness inside a sentence: "a coffee that tastes like …" | 0.83 |

The flavor-wheel group did most of the work. Putting phrases in a coffee sentence helped separate
"same" from everything else. The last-word and shared-word signals added nothing, so we dropped
them. The trimmed model, **A6** (closeness, wheel group, coffee context), scored within noise of
the full one with fewer moving parts.

**A decision model.** OpenAI's Decisions API is built for exactly this kind of question: you ask a
multiple-choice question and get back a probability for each answer. Each pair became one
question (same, family or unrelated), with up to 400 questions per call. A pair's credit is the
probability of "same" plus half the probability of "family".

**Claude as a judge.** Claude Opus 5.5 at low effort grades every pairing in one taster's day in a
single call, using the same rubric.

## Results

These numbers are **provisional**. Until the human grades are in, each test pair's answer comes
from the labeling models' majority vote, which flatters the two model-based judges.

| Method | Macro-F1 | Precision | Recall | Known bad pairs right | Daily winners matching | Cost per day |
|---|---|---|---|---|---|---|
| Today's matching | 0.39 | 0.65 | 0.80 | 0 of 6 | 23 of 38 | ~$0 |
| Best logistic regression (A6) | 0.84 | 0.90 | 0.83 | 5 of 6 | 28 of 38 | ~$0 |
| Decision model (OpenAI) | 0.91 | 0.94 | 0.91 | 6 of 6 | 27 of 38 | $0.002 |
| Claude as judge | 0.98 | 0.95 | 0.98 | 6 of 6 | 34 of 38 | $0.074 |

"Daily winners matching" re-scores all 38 past days with each method and counts how often it
crowns the same person as the answer key.

A few things stand out:

- **Today's matching picks a different winner on 15 of 38 days.** That's the scale of the problem
  this started from, and it gets every known bad pair wrong.
- **A small regression with a flavor wheel recovers most of the gap.** A6 costs nothing to run and
  fixes five of the six known bad pairs.
- **The decision model is the strongest option that's practically free.** It grades every known bad
  pair correctly for a fifth of a cent a day.
- **The Claude judge leads everywhere, but its lead is the least trustworthy number here,** since
  it's graded against labels Claude helped vote on. It's also about 35 times the decision model's
  cost.

Our decision rule, written before any results, picks the simplest method within 0.05 macro-F1 of
the best one, as long as it costs under $0.05 a day and matches the answer key's winner on at
least 90% of days. On today's provisional numbers no method clears the 90% bar, and the
decision model is the best of the affordable ones. That may well change once people have graded
the test set.

## What the misses look like

Each method fails in its own way:

- **Today's matching** can't tell *chocolate / dark chocolate* (family) from a full match, or
  *blueberry / mixed berries* from the same flavor.
- **The regression** still slips on *crisp tart / crisp apple*, where the shared word and a tart
  fruit pull in different directions.
- **The decision model** called *dried apricot / dried cherry* unrelated (both are dried fruit) and
  *black tea / sweet tea* unrelated.
- **The Claude judge** gave half credit to *fermented grapes / concord grape*, which the answer
  key calls unrelated.

Several of these are judgment calls a person might also make. That's what the two-person overlap
is for.

## What it cost

About $19 in total: $15.50 for the two labeling models, $3 for the Claude judge across 38 days,
$0.50 to re-extract the 2024 notes, and $0.07 for all of the decision model's calls together. Every API call
is cached, so re-running the analysis once the human grades are in costs nothing.

## What we learned

- **Write the rubric first.** Most of the hard thinking was deciding what "family" means. Tying it
  to a published flavor wheel turned arguments into lookups.
- **Two model labelers beat one.** Their agreement let us label 80% of pairs automatically and send
  people only the hard cases.
- **Simple models plus domain knowledge go a long way.** One signal from the flavor wheel did more
  than every word-level trick combined.
- **Be suspicious of your best number.** The method that looks best is the one most likely to be
  benefiting from how the answer key was built. Human grades are the only fix.

## What's next

People grade the 151 test pairs blind, and two of us grade the same 50 to measure agreement. Then
we re-run everything and replace these provisional numbers with real ones. If a new method wins,
we'll re-score this season with it and tell the group.
