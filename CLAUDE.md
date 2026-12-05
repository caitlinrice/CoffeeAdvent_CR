# CLAUDE.md

This is a hobby project. Each December we taste the Onyx Coffee advent calendar blind, and this code
scores whose tasting notes best match the official ones. In 2026 there are six tasters: Shervin, Caitlin
(the repo owner), Ash, Kelly, Ben and Steve (added 2026-12-02). Notes go into the Google Sheet "Onyx Coffee 2026" (https://docs.google.com/spreadsheets/d/1bmFtorIKrFUDjDeZV_OIPkRN5jK317Do5SEzLbuLjfY/edit),
one tab per taster. That sheet is the source of truth. Prefer simple
solutions over production engineering. See `README.md` for the human-facing workflow
and `docs/ROADMAP.md` for planned work.

## Environment

- Run with `.venv/bin/python` from the **repo root**. That's a uv-managed Python 3.12 environment
  (`uv pip install --python .venv -r requirements.txt` to refresh it), on pandas 3. The anaconda
  `python3` (3.9) can't run the Anthropic SDK, so don't use it.
  `rarity_metrics.py` uses relative `./data/...` paths.
- `.env` holds `OPENAI_API_KEY` and `ANTHROPIC_API_KEY`. Never print them, commit them, or paste
  them anywhere.

## Things that are not obvious

- **Imports have side effects.** Importing `openai_stuff` loads `.env` and creates an OpenAI client.
  Importing `rarity_metrics` loads `data/flavor_wheel_embeddings.npz`, and if that file is missing it
  makes about 120 embedding calls to rebuild it. Importing `app` does both, and also creates a SQLite DB.
- **API calls are cached** in `data/cache/api_cache.sqlite` (gitignored, see `api_cache.py`):
  extractions keyed on model + effort + prompt + text, embeddings on model + text, and n-gram
  lookups. Re-runs are free and give identical descriptors, which is what makes scores
  reproducible (current Claude models reject `temperature`). Changing the extraction prompt or
  model creates new cache entries rather than overwriting. Don't delete the cache casually,
  because it's the record of what was scored.
- **Extraction models.** `openai_stuff.extract_tasting_notes(text, model=...)` sends any
  `claude-*` id to Anthropic, with structured output and `config.EXTRACTION_EFFORT`. Other ids go
  to OpenAI. Opus/Sonnet calls enable the server-side refusal fallback, and the serving model is
  recorded per extraction (`served_by`). Embeddings are always OpenAI `text-embedding-3-large`.
- `scoring.py` holds the scoring rules as pure functions (`current`, `mean_iou`, `soft_f1`, `soft_f2`).
  `compare_models.py` re-runs a past season across models and rules and writes a report to
  `analysis/model_comparison_<year>/`. `app.py` and `save_scores_to_csv.py` score through
  `scoring.py` with `config.SCORING_RULE`, and `process_tasting_notes` returns
  `(scores_to_official, pairwise_scores, winners)`.
- **Locked for the 2026 season:** Opus 5.5 extraction at low effort, the current extraction
  prompt, Claude judge matching (`config.MATCHING = "judge"`, `judge.py`, Opus 5.5 at low effort,
  with its rubric), the closeness tiebreak, Onyx as the only official source, and the `soft_f2`
  rule (0-1) vs Onyx (`config.SCORING_RULE`). Agreement between two tasters uses
  `soft_f1` (`config.AGREEMENT_RULE`), because F2 isn't symmetric.
  - These were decided 2026-11-18. The rule moved from `soft_f1` to `soft_f2` and Instagram was
    dropped on 2026-12-01, after day 1, when Caitlin felt one-note answers were favored too much.
    Re-scoring 2025 changed 2 of 21 daily winners.
  - Matching moved from embedding closeness above 0.5 to the Claude judge on 2026-12-02, after
    day 1 counted "cherry tomato" as "cherry" (see `docs/experiments/match-quality.md`). Claude
    grades each taster × Onyx pair same (1) / family (½) / unrelated (0) against the flavor wheels,
    with chocolate loosened (cocoa / dark chocolate is a full match). Ties go to the higher total
    embedding closeness of the credited pairs, else the single closest note. Day 1 was re-scored;
    its winner didn't change. Past seasons (`ADVENT_YEAR=2025`) still use embedding matching, so
    re-running them stays free. Taster-vs-taster agreement still uses embeddings.
  - Rubric edits on 2026-12-05, after Caitlin flagged misses; days 1–2 re-graded, winners unchanged.
    The sour rule covers acidity words only (sour milk is dairy). Cooking, taste and dried words on
    a fruit are qualifiers (tart cherry, grilled peach, dried apricot are same). Vague fruit words
    (fruity, fruit bomb, sweet fruit) only match each other. Herbal teas are graded as their plant,
    so Earl Grey / chamomile is unrelated. The report says plain "no match" with no closest pair.
  - Any change to these changes every score. Don't change them mid-season without asking, and
    call out explicitly any change that would.
- **Data format.** `data/onyx_advent_<YEAR>.csv` is wide: one row per day, with `<name>_notes` and
  `<name>_rating` columns. The 2025 sheet has duplicate `Day`/`day` columns, Median/Mean footer rows,
  `Filter type`, and `grind_size_µm`. `load_csv_notes._read_season_csv` / `load_season_sheet` normalize
  all of that, so always go through them rather than calling `pd.read_csv` on the sheet directly.
- **Season settings live only in `config.py`.** Participants, official sources, year, and models
  belong there. Don't hardcode names like `shervin`/`caitlin` in new code. The two analysis scripts
  still assume exactly those two people. That's fine for 2026, but it would break if someone else joins.
- **Name casing.** Participant names are lowercase in CSV columns and config, and `.capitalize()`d as
  dict keys in results (`'Caitlin'`). Official sources are keyed by their config name (`'Onyx'`).
- A day is scored only if it has at least one official source and at least two participants
  (pairwise agreement needs a pair). Otherwise `run_local_demo` prints a skip message and returns
  `(None, None)`.
- **The Flask app is broken.** `templates/results.html` expects a flat `{participant: score}`, but
  `process_tasting_notes` now returns `{source: {participant: score}}`. Submissions also have no day
  field. Treat the web app as a prototype, not working code.
- **Source of truth is the Google Sheet.** It has one tab per taster (`Day`, `<Name> Notes`,
  `<Name> Rating`, plus guess columns we don't score) and a **Main Sheet** tab (`onyx_notes`,
  `instagram_notes`, coffee details; same columns as 2025).
  - `season_sheet.refresh()` downloads the Main Sheet to `data/onyx_advent_2026.csv` and each taster
    tab to `data/sheet_tabs_2026/<name>.csv` on every `score_day.py` run. It uses the publish-to-web
    link (`SEASON_SHEET_PUBLISHED_URL` in `.env`) plus each tab's gid from `config.SHEET_MAIN_GID` and
    `config.TASTER_TAB_GIDS`, so never hand-edit those files.
  - The loader overlays tab notes and ratings on the Main Sheet, and a tab wins. Columns are found by
    header ("Day", first header containing "note", first containing "rating"), not by position.
  - **A taster missing from `TASTER_TAB_GIDS` is invisible to the scorer.** When a new tab is added,
    read the sheet's tab IDs with the Google Sheets connector and add it.
  - The Google Form path (`form_responses.py`) still works as an optional overlay but isn't used.
- **When a day is scored.** It's scored automatically once every taster in
  `config.SCORED_PARTICIPANTS` and an official source are in. `score_day.py --now` scores it with
  whoever's in (at least `config.MIN_TASTERS_TO_SCORE`). A past season (`config.SEASON_OVER`) is
  always scored that way, with its own tasters from `config.SEASON_PARTICIPANTS`, and a missing
  rating is skipped. Day JSON records `tasters` and `missing`,
  and reports must handle tasters missing from a day: use `season_report.score()`, not
  `d["vs"][s][t]`. Before a day can be scored, print names only, never notes.
- **N tasters.** Colors follow `config.PARTICIPANTS` order (`season_report.SERIES`, validated for up
  to 5 in both modes). Pairwise agreement covers every pair (15 for six people). The results
  page uses a tasters × days heatmap for scores, because grouped bars don't fit five or six people.
- **Paths resolve at call time.** `config.DATA_CSV`, `FORM_SNAPSHOT` and `SEASON_DIR` are read when
  functions run, not as default arguments, so tests can monkeypatch them. Keep new code the same way.
  `ADVENT_YEAR=2025` re-runs an old season.
- **The GitHub fork (`origin`) is public.** `data/onyx_advent_2026.csv`, `data/sheet_tabs_*/`, form snapshots and `analysis/season_*/` are gitignored
  because they hold both people's notes. Don't commit them unless asked. The 2025 notes were
  already committed earlier.
- **Blind tasting.** Never surface official notes, or another person's notes for a day, to someone
  who hasn't submitted yet. This matters for any submission or form feature.

## Files

- **Daily path:** Google Sheet → `season_sheet.py` (Main Sheet to `data/onyx_advent_<YEAR>.csv`, taster
  tabs to `data/sheet_tabs_<YEAR>/`) → `load_csv_notes.py` → `score_day.py` → `pipeline.py` (`score_entries`: extract, embed, match,
  winners, rarest, every note's rarity) → `analysis/season_<YEAR>/days/day_NN.json` →
  `season_report.py` (`results.html`, `leaderboard.md`, and for Signal `share/day_NN.png` (today
  plus standings), `share/day_NN_season.png` (rarity plus the last 7 days of ratings) and
  `share/day_NN.txt`).
- **The report is read on phones in a Signal thread.**
  - Anything important must be visible text, never hover-only.
  - Check layout at 375px width, with no sideways scrolling.
  - The PNG comes from headless Chrome (`season_report.render_png`) at 500px, Chrome's minimum
    width. `ADVENT_NO_IMAGE=1` skips it, and the tests set that.
  - The share text is plain text: Signal doesn't render markdown.
- Supporting pieces:
  - `scoring.py`: rules and tiebreak, pure math (`score_credits` for judge grades).
  - `judge.py`: the Claude flavor judge and its rubric. Editing the rubric changes cache keys, so
    every day would be re-graded (and re-billed, about $0.07 a day).
  - `api_cache.py`.
  - `openai_stuff.py`: extraction for both providers, plus embeddings.
  - `rarity_metrics.py`.
- `app.py` still works as a single-day runner (`app.py 5`) through the same pipeline. Its Flask
  routes are an unused prototype.
- Batch and analysis: `run_all_days.py`, `save_scores_to_csv.py`, `extract_and_inspect.py`,
  `correlation_analysis.py`, `categorical_analysis.py`, `compare_models.py`.
- Legacy one-offs, so don't build on them:
  - `extract_tasting_notes_2024.py` (scraped 2024 HTML)
  - `test-coffee-rankings.py` (not a test; it parses `archive/2024/output_results_day1-12.txt`)
  - `extract_notes_from_coffee_survey.py` (James Hoffmann survey data → `data/hoffman_*`)
- `archive/<year>/` holds frozen earlier-season outputs. Don't edit it.

## Checking changes

```bash
.venv/bin/python -m pytest -q            # offline: fake extraction/embeddings, temp season folders
.venv/bin/python -m py_compile *.py
ADVENT_YEAR=2025 .venv/bin/python score_day.py --no-fetch   # full real season, all cached, so free
```

Tests must never call real APIs. Use the `fake_models` and `season` fixtures in `tests/conftest.py`
(`fake_models` also fakes the judge: identical text is 1, a shared word is ½).
`compare_models.py` re-runs a past season across models and rules; it's cached after the first run.

## Git

- `origin` = `caitlinrice/CoffeeAdvent_CR` (Caitlin's fork, **public**). `upstream` =
  `beneckart/CoffeeAdvent` (the original). Never push to upstream; its push URL is deliberately
  set to `DISABLED-do-not-push-to-beneckart` in every local folder.
- `master` is the current season. Each finished season is marked with a tag (`season-2025`,
  `season-2026`...) rather than a long-lived branch. Commit or push only when asked.
