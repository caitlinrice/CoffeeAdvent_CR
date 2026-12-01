/**
 * Creates the Coffee Advent submission form and its responses spreadsheet in your Google account.
 *
 * How to run (one time, ~2 minutes):
 *   1. Go to https://script.google.com and click "New project".
 *   2. Replace the editor contents with this file, then click Run (function: createAdventForm).
 *   3. Approve the permissions prompt (it needs to create a form and a spreadsheet in your Drive).
 *   4. Open View > Logs (or the Execution log) and copy the three links it prints.
 *   5. Follow form/README.md to publish the responses tab as CSV and put that link in .env.
 *
 * Re-running creates a second, separate form, so only run it once per season.
 */
function createAdventForm() {
  var YEAR = 2026;
  var DAYS = 24;
  var TASTERS = ['Shervin', 'Caitlin', 'Ash', 'Kelly', 'Ben'];

  var form = FormApp.create('Coffee Advent ' + YEAR);
  form.setDescription(
    'One entry per person per day. Made a mistake? Submit again for the same day; the latest entry counts.\n' +
    'Official notes: whoever finishes tasting second enters them, after both of you have submitted.');
  form.setCollectEmail(false);
  form.setPublishingSummary(false);      // respondents can't see other answers, so tasting stays blind
  form.setShowLinkToRespondAgain(true);
  form.setConfirmationMessage('Got it. The day gets scored once both tasters and the official notes are in.');

  var days = [];
  for (var d = 1; d <= DAYS; d++) days.push(String(d));
  form.addListItem().setTitle('Day').setChoiceValues(days).setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('Who is submitting?')
    .setChoiceValues(TASTERS.concat(['Official notes: Onyx', 'Official notes: Instagram']))
    .setRequired(true);

  form.addParagraphTextItem()
    .setTitle('Tasting notes')
    .setHelpText('Write it however you like. For official notes, paste them exactly as published.')
    .setRequired(true);

  form.addTextItem()
    .setTitle('Rating (0-10)')
    .setHelpText('Your overall rating. Leave blank for official notes.')
    .setValidation(FormApp.createTextValidation()
      .requireNumberBetween(0, 10)
      .setHelpText('A number from 0 to 10, e.g. 7.5')
      .build());

  var sheet = SpreadsheetApp.create('Coffee Advent ' + YEAR + ' responses');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());

  Logger.log('Form link to share with Shervin (and bookmark on your phone): ' + form.getPublishedUrl());
  Logger.log('Edit the form: ' + form.getEditUrl());
  Logger.log('Responses spreadsheet: ' + sheet.getUrl());
}
