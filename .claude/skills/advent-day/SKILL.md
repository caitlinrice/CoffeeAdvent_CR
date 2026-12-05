---
name: advent-day
description: Record and score a day of the Coffee Advent. Use when Caitlin pastes the morning's Signal messages, asks to score a day, asks who's missing or who's winning, asks to fill in Onyx/Instagram notes or coffee details, or says new taster tabs were added. Examples: "here are today's notes", "score day 5", "who's winning?", "is Kelly in yet?", "add the Onyx notes for day 3", "register the new tabs".
---

# Record and score an advent day

2026 tasters: Shervin, Caitlin (the user), Ash, Kelly, Ben and Steve. Notes live in the Google Sheet
**"Onyx Coffee 2026"**
(https://docs.google.com/spreadsheets/d/1bmFtorIKrFUDjDeZV_OIPkRN5jK317Do5SEzLbuLjfY/edit),
one tab per taster:
- each taster's tab has `Day`, `<Name> Notes` and `<Name> Rating`, plus guess columns
- the **Main Sheet** tab holds `onyx_notes` and the coffee details (2026 scores against Onyx only;
  its `instagram_notes` column is ignored)
- don't touch **Brew Guides** and **Links - after tasting**

The scorer downloads the sheet through the publish-to-web link in `.env` and each tab's gid in
`config.py`. Run everything from the repo root with `.venv/bin/python`. Before any Google Sheets
connector call, load the Sheets tools and read the `anthropic-skills:google-workspace` skill.

## Register new taster tabs
When tabs are added (Ash, Kelly and Ben were added 2026-12-01, Steve on 2026-12-02; all six are registered):
1. Read the sheet's tab list with `get_spreadsheet` (`fields: ["sheets.properties"]`).
2. Check each new tab's row 1 has `Day`, a header containing "Notes" and one containing "Rating".
3. Add each tab's `sheetId` to `config.TASTER_TAB_GIDS` under the lowercase taster name.
4. Run `.venv/bin/python season_sheet.py`. It should no longer list them under "No tab registered".
If a tab name doesn't match a taster in `config.PARTICIPANTS`, ask before guessing.

## If Caitlin pastes Signal messages
Put each person's message into **their own tab**.
1. **Work out the day.** If she doesn't say, ask. Don't guess from the date, because people often
   taste late. The day's row is `day + 1`, and column A holds the day number. Check it.
2. **Columns.** Read row 1 of the tab to find its Notes and Rating columns; don't assume positions.
3. **Notes go in verbatim**, apart from greetings or chatter clearly not about the coffee. Don't
   summarize, fix spelling, or pull out descriptors.
4. **Ratings go in as a number**, e.g. "7.5/10" becomes `7.5`. Leave it blank if they didn't give one.
5. Read the cells first, and never overwrite a non-empty cell without asking. Write with
   `update_values`, read back, and show her what went in. If the author or day is ambiguous, ask.
6. Official notes and coffee details go in the Main Sheet row for that day: `onyx_notes`,
   `instagram_notes`, bean, origin, process, varietal, prices, cup_score, agtron.

## Score a day
1. Run `.venv/bin/python score_day.py <day>`. It downloads the sheet and scores the day once all
   six tasters and an official source are in, then rebuilds `analysis/season_2026/results.html`,
   `leaderboard.md`, and the Signal outputs `share/day_NN.png` (the day's result and standings),
   `share/day_NN_season.png` (rarest notes and recent ratings) and `share/day_NN.txt` (text to paste). Re-running is free, since everything is cached.
2. If it notes a taster has "no sheet tab registered", do "Register new taster tabs" first.
3. If it says "waiting for ...", tell her who's missing. If someone isn't going to post, offer
   `score_day.py <day> --now`, which scores with whoever's in (needs 2+ tasters and Onyx's notes).
   If late notes arrive afterwards, re-running re-scores the day.
4. **Report in a few lines:**
   - the winner against Onyx with the ranking
   - the standings line
   - the most in-sync pair
   - the rarest note
   - anyone who was missing
   - any match or extraction that looks off

   The detail is in `analysis/season_2026/days/day_NN.json`. Send her both PNGs (images read
   best in Signal) and show the `share/day_NN.txt` text ready to paste. Offer `results.html` too.
5. Onyx's site returns HTTP 429 to scripts. To look a coffee up, read the page in her browser,
   and only when she asks for that day.

## Don't
- Don't edit `data/onyx_advent_2026.csv` or `data/sheet_tabs_2026/`. They're overwritten from the
  sheet on every run.
- Don't change `config.py` scoring settings (model, prompt, rule, threshold). They're locked for the season.
- Don't commit `data/onyx_advent_2026.csv`, `data/sheet_tabs_*/`, `data/form_responses_*.csv` or
  `analysis/season_*/`. They hold everyone's notes, and the GitHub fork is public.
