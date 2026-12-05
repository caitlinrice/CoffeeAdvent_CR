# Roadmap: prioritized improvements

Written 2026-11-18, which leaves about two weeks before day 1. Effort estimates assume pairing with Claude.

## Season setup

- [x] Google Sheet [Onyx Coffee 2026](https://docs.google.com/spreadsheets/d/1bmFtorIKrFUDjDeZV_OIPkRN5jK317Do5SEzLbuLjfY/edit), one tab per taster.
- [ ] Publish the **entire document** as CSV and add the link to `.env` as
      `SEASON_SHEET_PUBLISHED_URL` (README, Daily workflow).
- [x] Ash, Kelly and Ben tabs added and registered in `config.TASTER_TAB_GIDS` (2026-12-01).
- [ ] Day 1: run `.venv/bin/python score_day.py 1` and check the results page.

## During the season (ideas)

- **Better flavor matching.** Matching by embedding closeness counts some pairs that only share a
  word (cherry tomato → cherry). An experiment comparing a decision model, a Claude judge and a
  logistic regression against human-checked labels is designed in
  [experiments/match-quality.md](experiments/match-quality.md).

- **Share results with the group.** `results.html` is a single file. Send it, or publish it as a
  private Claude artifact that updates each day.
- **Score the region and process guesses.** The taster tabs have guess columns, such as
  Caitlin's "Guess of Region" and "Process (natural, washed, honey)". A guessing leaderboard could
  compare them with the Main Sheet's origin and process.
- **Refresh the 2025 data in the repo.** `data/onyx_advent_2025.csv` stops at day 21, but last
  year's Google Sheet has days 22–24.

## P2: after the season, or nice to have

5. **Generalize the end-of-season analysis scripts to five tasters.** `correlation_analysis.py`,
   `categorical_analysis.py` and `save_scores_to_csv.py`'s pairwise columns still assume Shervin
   and Caitlin. Needed before the end-of-season analysis.

6. **Year-over-year analysis.** Normalize the 2024, 2025, and 2026 data into one long table. Who's
   improving? Does anyone reliably match Onyx better on naturals? Does price predict ratings across
   years?
7. **Embeddings.** If you want one fewer vendor or free, offline runs, swap OpenAI embeddings for
   a local open model (sentence-transformers) or Voyage AI. Re-embed the flavor wheel and
   recalibrate the 0.5 threshold on 2025 data. Only change this between seasons.
8. **Packaging.** Move to `pyproject.toml` + `uv` and a `src/advent/` package with a CLI
    (`advent score 5`, `advent leaderboard`). Fixes the NumPy/SciPy version warning and the
    run-from-root path fragility.
9. **Cleanup.** Move legacy one-offs (`extract_tasting_notes_2024.py`, `test-coffee-rankings.py`,
    the Hoffmann survey script) into `legacy/`. Remove `.idea/` from git. Compute rarity once per
    participant instead of twice in `process_tasting_notes`.
10. **Housekeeping on the key.** The 2024 README (now `archive/2024/README.md`, and in git history)
    shows a prefix of an OpenAI key. It's only a prefix, but if that key is still live, rotating it
    is cheap insurance.
11. **Rarity norms from Onyx's own words.** The 🎯 Best catch award (added 2026-12-05) uses our
    rarity score for the taster's note (distance from the flavor wheel, uncommon phrasing). Better:
    how often Onyx lists that flavor, or its wheel group, across 2024-2026, so catching "rubber"
    beats catching "cherry". Then try weighting matched credit by it (capped at about 2x) and
    re-score past seasons to see how often the winner changes.
12. **Comparison-based answer key for matching.** Rank pairs by "which is the better match?"
    (decision model, both orders, Bradley-Terry with clearly good and bad anchor pairs) instead of
    three bins, and a hard-pair test set (word traps, qualifiers, near misses) to run before any
    rubric edit.

## Long-term goal: AdventCompanion app

Turn this into a shared tool other people can use, filed 2026-11-18. Nothing here is for 2026.

- **What it is:** a blind tasting league. Groups taste the same calendar, write free-text notes,
  and get scored against the reference notes and each other. Onyx's advent is the first use, but
  any coffee, tea, whisky or wine calendar, or a one-off cupping, has the same shape.
- **The differentiator is the scoring.** Joining with a code, locked-until-everyone-submits, and
  leaderboards are common in existing apps (CupWise, Tasting Bro, MaltIQ, Vinote). What none of
  them do is match notes against the reference by meaning. Also unusual: one shared calendar
  whose reference notes every group scores against, and "crowd vs. roaster" views. The closest
  existing product is Wine with Seth, which gives AI letter grades for blind notes at $4.99/month.
- **Architecture sketch:**
  - a separate subdomain, e.g. `advent.caitlinannrice.com`
  - Cloudflare Pages with a form function and a D1 database
  - invite links instead of accounts
  - scoring ported to TypeScript on Workers, or the Python hosted as an API
  - per-group rate limits and a monthly spending cap
  - shared reference notes extracted once, not once per group
- **Business model options:**
  - a one-time season pass per group (not a monthly subscription, since the advent is seasonal)
  - a free tier with a cap
  - most interesting: partner with a calendar maker as their official advent companion
- **Trust:**
  - a generic name and a "not affiliated with Onyx" note unless there's a partnership
  - a privacy note: notes are sent to the AI providers
  - data deletion
  - admins enter reference notes, so nothing is scraped and republished
- **Phasing:**
  - 2026: just us two, but structured for more (one row per person per day, reference notes
    separate from submissions, a group id on everything)
  - 2027: invite-only for a few friends' groups
  - after that, public

## Done
- 2026 workspace: `config.py`, a clean `data/onyx_advent_2026.csv` template, prior outputs moved to
  `archive/`, scripts driven by config, `requirements.txt`.
- `CLAUDE.md` and the `.claude/skills/advent-day` skill for the daily record-and-score routine.
- 2026 grew to five tasters on 2026-11-30 (Shervin, Caitlin, Ash, Kelly, Ben), with notes coming in
  through Signal:
  - The group's Google Sheet has one tab per taster. `season_sheet.py` downloads the Main Sheet
    plus each registered tab, and tab notes win over the Main Sheet.
  - `score_day.py --now` scores days where someone is missing.
  - The results page is rebuilt for N tasters: score heatmap, five-line race, taste twins.
  - `day_info.py` is retired, since coffee details go in the sheet.
- **Scoring locked for 2026 (2026-11-18), after rescoring 2025 with 3 models × 3 rules**
  (`compare_models.py`, `analysis/model_comparison_2025/report.html`, ~$0.45 total):
  - Extraction moved to `claude-opus-5-5` at low effort. It keeps specifics that gpt-4o-mini
    dropped ("blueberry muffin", "Lipton tea") and splits alternatives. Haiku 5.5 kept
    commentary as flavors.
  - The prompt now skips quality judgments, bare intensity words and brewing comments.
  - The rule is now `soft_f1` (0–1). Ties go to the single closest note.
  - Changed on 2026-12-01, after day 1: the rule became `soft_f2`, so catching Onyx's notes counts
    about twice as much as avoiding extra ones. Instagram was dropped as a source. Re-scoring 2025
    under F2 changed 2 of 21 daily winners, both from a short-list answer to the stronger matcher.
  - 2025 under the new setup: Caitlin wins Onyx 12–9, same tally as the original. Only days 4 and
    13 swap, both decided by the tiebreak.
  - Finding: more descriptors meant slightly *lower* scores under every rule, so the old rule's
    real problem was its scale, not that it rewarded writing more notes.
- API cache (`api_cache.py`) for extractions, embeddings and n-gram lookups. Re-runs are free and
  identical.
- Python 3.12 project environment (`.venv`, managed by uv).
- **Season tooling (2026-11-18):**
  - Google Form submission (`form/`, `form_responses.py`), where the latest entry wins and it's
    blind until scored.
  - `score_day.py` as the one daily command.
  - Per-day JSON plus `leaderboard.md` and `results.html`: charts, matched-note cards, table view,
    light/dark, phone-friendly.
  - `day_info.py` for coffee details.
  - An offline pytest suite (23 tests).
  - The 2025 season dry-runs end to end (`ADVENT_YEAR=2025`) and gives the same 12–9.
  - Auto-scraping Onyx was dropped because their site returns HTTP 429 to scripts.
  - Form snapshots and season outputs are gitignored because the fork is public.
