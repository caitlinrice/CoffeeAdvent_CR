# Coffee Advent 2026

Every December we taste the Onyx Coffee advent calendar, write tasting notes and a rating, and
score whose notes came closest to Onyx's official notes. (2025 also scored against Onyx's
Instagram posts; 2026 is Onyx only, set in `config.OFFICIAL_SOURCES`.)
2026 tasters: Shervin, Caitlin, Ash, Kelly, and Ben.
This repo does that scoring with an LLM plus embeddings.

## Setup

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt
# .env needs OPENAI_API_KEY (embeddings) and ANTHROPIC_API_KEY (Claude extraction); never commit it
```

## Season settings

Everything that changes year to year lives in `config.py`: `YEAR`, `NUM_DAYS`, `PARTICIPANTS`,
`SCORED_PARTICIPANTS`, `OFFICIAL_SOURCES`, and the model names.

## Daily workflow

Notes live in the Google Sheet [Onyx Coffee 2026](https://docs.google.com/spreadsheets/d/1bmFtorIKrFUDjDeZV_OIPkRN5jK317Do5SEzLbuLjfY/edit). Each taster has their own tab with
`Day`, `<Name> Notes` and `<Name> Rating` columns. The **Main Sheet** tab holds `onyx_notes`,
`instagram_notes` and the coffee details. Brew Guides has the Fellow × Onyx recipes, and
"Links - after tasting" has spoilers.

**One-time setup:** in the sheet, go to **File → Share → Publish to web** and choose **Entire
document** and **Comma-separated values (.csv)**. Click **Publish**, then add the link to `.env`:
```
SEASON_SHEET_PUBLISHED_URL=https://docs.google.com/spreadsheets/d/e/.../pub?output=csv
```
Anyone with that link can read the sheet, so keep it in `.env` and unpublish it after the season.

**When a new taster tab is added**, put its ID (the `gid=` number in the tab's URL) in
`config.TASTER_TAB_GIDS`, or ask Claude to "register the new tabs". Until then the scorer
can't see that person's notes, and `score_day.py` says so.

1. **Notes go into each person's tab**, one row per day. Onyx's notes and the
   coffee details go in that day's row on the Main Sheet. You can also paste Signal messages to
   Claude ("here are day 5's notes") and it fills in the tabs. That's the `advent-day` skill.
2. **Score the day:**
   ```bash
   .venv/bin/python score_day.py 5          # download the sheet, score day 5, update results
   .venv/bin/python score_day.py 5 --now    # someone's not posting today: score whoever's in
   .venv/bin/python score_day.py            # (re)score every ready day; free, it's all cached
   ```
   A day is scored once all five tasters and Onyx's notes are in. Until then it just lists who's
   missing. With `--now` it scores whoever's in, and running it again after late notes re-scores
   the day. Results go to `analysis/season_2026/`:
   - **For the Signal thread:** two phone-sized images and a text version.
     - `share/day_NN.png`: the day's result and the standings
     - `share/day_NN_season.png`: rarest notes and the last week of ratings
     - `share/day_NN.txt`: plain text to paste
   - `results.html`: the full page, built to read on a phone. It has today's ranked results with
     what matched, standings, the race (from day 2), rarest notes, a ratings table, most in sync
     and taste twins, earlier days, and how scoring works
   - `leaderboard.md`
   - `days/day_NN.json`
3. **Or just ask Claude:** "score day 5".

End of season: `save_scores_to_csv.py`, `correlation_analysis.py`, `categorical_analysis.py`.
To preview the page with last year's data: `ADVENT_YEAR=2025 .venv/bin/python score_day.py --no-fetch --now`.

## How scoring works

Settings are locked for 2026 in `config.py`, chosen by rescoring 2025
(`analysis/model_comparison_2025/report.html`).

1. Claude Opus 5.5 extracts a clean list of flavor descriptors from each free-text note
   (`openai_stuff.py`). It skips quality judgments ("harmonious") and brewing comments.
2. Each descriptor is embedded with OpenAI `text-embedding-3-large`.
3. Your descriptors and Onyx's are paired 1-to-1 with the Hungarian algorithm on cosine similarity.
   A pair counts as a match when its similarity is above 0.5.
4. **Score = coverage-weighted F2, from 0 to 1** (`scoring.py`). It combines how much of Onyx's
   notes you caught (recall) with how much of what you wrote matched (precision), counting
   catching Onyx's notes about twice as much. Writing extra flavors that don't match still costs a
   little, so padding doesn't pay. In numbers: 5 × (summed closeness of your matches) ÷
   (4 × Onyx's count + your count). If two people score the same (usually 0, when nobody matched),
   the person with the single closest note wins. "Taste twins" agreement between two tasters uses
   plain soft F1, so it's the same in both directions.
5. Bonus: "rarest note", which combines distance from the SCA flavor wheel with n-gram word
   frequency (`rarity_metrics.py`).

All API results are cached in `data/cache/`, so re-scoring a day is free and gives the same answer.
2024 and 2025 used GPT-4o / gpt-4o-mini and an unbounded score (`scoring.py`'s `current` rule).

## Layout

| Path | What |
|---|---|
| `config.py` | Season settings |
| `score_day.py` | **The daily command:** download the sheet, score ready days, rebuild results |
| `season_sheet.py` | Downloads the Google Sheet: Main Sheet to `data/onyx_advent_2026.csv`, taster tabs to `data/sheet_tabs_2026/` |
| `pipeline.py` | Scores one day: extract, embed, match, pick winners |
| `season_report.py` | Builds `results.html`, `leaderboard.md` and the Signal image and text from the day files |
| `form_responses.py`, `form/` | Optional Google Form, if the group ever wants to submit directly instead of via Signal |
| `app.py` | Older single-day runner (`app.py 5`) plus an unused Flask prototype |
| `scoring.py` | Scoring rules and tiebreak (pure math, no API calls) |
| `api_cache.py` | On-disk cache for extraction, embedding and n-gram calls |
| `compare_models.py` | Re-runs a past season across models and rules |
| `load_csv_notes.py` | Reads the season CSV (works with both the 2025 and 2026 schemas) |
| `data/` | Season sheets, flavor-wheel embeddings, Hoffmann survey data |
| `analysis/` | Outputs for the current season |
| `archive/` | Earlier seasons' outputs and README |
| `tests/` | Offline test suite (`.venv/bin/python -m pytest`) |
| `docs/ROADMAP.md` | Prioritized improvement ideas |

Original idea and code: [beneckart/CoffeeAdvent](https://github.com/beneckart/CoffeeAdvent).
