# Submission form

Tasting notes come in through a Google Form instead of a shared spreadsheet. That way neither of you
sees the other's notes, or the official notes, while you're still tasting.

## One-time setup (about 5 minutes)

1. **Create the form.** Open https://script.google.com, start a new project, paste in
   `create_form.gs`, and run `createAdventForm`. Approve the permissions prompt. The log prints
   three links: the form to share, the form editor, and the responses spreadsheet.
2. **Publish the responses as CSV.** Open the responses spreadsheet, then go to
   **File → Share → Publish to web**. Choose the **Form Responses 1** tab and **Comma-separated
   values (.csv)**, then click **Publish** and copy the link.
3. **Point the scorer at it.** Add this line to `.env` (not `config.py`, so the link stays out of git):
   ```
   FORM_RESPONSES_CSV_URL=https://docs.google.com/spreadsheets/d/e/.../pub?gid=...&single=true&output=csv
   ```
4. **Share the form link** with Shervin. Bookmark it on both phones.

Check that it works: submit a test entry for day 1, run `.venv/bin/python form_responses.py`, and
you should see it listed. Then delete the test row from the responses sheet.

## How it's used

- `score_day.py` downloads the published CSV, saves a snapshot to `data/form_responses_<year>.csv`,
  and overlays it on `data/onyx_advent_<year>.csv`. Form entries win for notes and ratings. The
  season CSV still holds coffee details (origin, process, price...) and works as a fallback.
- **Latest entry wins.** To fix a typo, submit again for the same day and person.
- **Privacy:** anyone who has the published CSV link can read the responses. The link is long and
  unguessable, so keep it in `.env` and don't share it. Unpublish it after the season (same menu).
