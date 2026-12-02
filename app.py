from flask import Flask, render_template, request, redirect, url_for
import sys
from load_csv_notes import load_notes_from_csv, split_official_and_participants
import config
import scoring
from pipeline import prepare as _prepare  # shared with score_day.py
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///submissions.db'
db = SQLAlchemy(app)

class Submission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    participant = db.Column(db.String(250), nullable=False)
    message = db.Column(db.Text, nullable=False)

with app.app_context():
    db.create_all()

def display_matching(notes1, notes2, row_ind, col_ind, sim_matrix, rarity1, rarity2, closest_wheel1, closest_wheel2, similarity_threshold=0.5):
    matched_pairs = []
    unmatched_notes1 = set(range(len(notes1)))
    unmatched_notes2 = set(range(len(notes2)))

    for idx, (i, j) in enumerate(zip(row_ind, col_ind)):
        similarity = sim_matrix[i, j]
        is_above_threshold = similarity > similarity_threshold
        matched_pairs.append((notes1[i], notes2[j], similarity, is_above_threshold,
                              rarity1[i], rarity2[j], closest_wheel1[i], closest_wheel2[j]))
        unmatched_notes1.discard(i)
        unmatched_notes2.discard(j)

    # Display the matches
    print("Matched Notes:")
    for note1, note2, sim, is_in_intersection, r1, r2, w1, w2 in matched_pairs:
        status = "Included in Intersection" if is_in_intersection else "Not Included in Intersection"
        print(f" - '{note1}' matched with '{note2}' (Similarity: {sim:.4f}) [{status}]")

        if is_in_intersection and (r1 > 0.85 and r2 > 0.85):
            print()
            print(f"  *  RARE MATCH! '{note1}' closest to wheel note '{w1}' (rarity={r1:.4f}) and '{note2}' closest to '{w2}' (rarity={r2:.4f})")
            print()

    # Display unmatched notes
    if unmatched_notes1:
        print("\nUnmatched Notes from First Participant:")
        for idx in unmatched_notes1:
            print(f" - '{notes1[idx]}'")
    else:
        print("\nAll notes from the first participant were matched.")

    if unmatched_notes2:
        print("\nUnmatched Notes from Second Participant:")
        for idx in unmatched_notes2:
            print(f" - '{notes2[idx]}'")
    else:
        print("\nAll notes from the second participant were matched.")


def _compare(a, b, label, verbose, rule=None):
    """Score descriptor set a against b (default config.SCORING_RULE). Returns (score, closest_note)."""
    if not a["notes"] or not b["notes"]:
        return 0.0, 0.0
    sim = scoring.similarity_matrix(a["emb"], b["emb"])
    if verbose:
        rows, cols, _ = scoring.match(sim)
        print(f"\nMatches between {label}:")
        display_matching(a["notes"], b["notes"], rows, cols, sim, a["rarity"], b["rarity"],
                         a["wheel"], b["wheel"], similarity_threshold=config.SIMILARITY_THRESHOLD)
    return scoring.score(sim, rule or config.SCORING_RULE), scoring.closest_note(sim)


def process_tasting_notes(participants_messages, official_messages_dict, verbose=True):
    """
    Score participants against each official source and against each other.

    Args:
        participants_messages: {participant_name: free-text notes}
        official_messages_dict: {source_name: official notes}, e.g. {'Onyx': ..., 'Instagram': ...}
        verbose: print note-by-note matching and the rarest notes

    Returns:
        scores_to_official: {source: {participant: score}}  (config.SCORING_RULE, 0-1)
        pairwise_scores:    {(p1, p2): agreement score}
        winners:            {source: participant name, or 'tie'}; ties broken by closest single note
    """
    people = _prepare(participants_messages)
    official = _prepare(official_messages_dict)

    scores_to_official, winners = {}, {}
    for source, ref in official.items():
        results = {p: _compare(d, ref, f"{p} and {source} notes", verbose) for p, d in people.items()}
        scores_to_official[source] = {p: r[0] for p, r in results.items()}
        winners[source] = scoring.pick_winner(results)
        if verbose:
            print(f"The participant closest to the {source} notes is {winners[source]}.")

    sources = list(official)
    if len(sources) > 1 and verbose:
        print("\n" + "=" * 60 + "\nCOMPARING OFFICIAL SOURCES\n" + "=" * 60)
        for i in range(len(sources)):
            for j in range(i + 1, len(sources)):
                s, _ = _compare(official[sources[i]], official[sources[j]],
                                f"{sources[i]} and {sources[j]}", verbose)
                print(f"{sources[i]} vs {sources[j]} score: {s:.4f}")

    names = list(people)
    pairwise_scores = {}
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            pairwise_scores[(names[i], names[j])] = _compare(
                people[names[i]], people[names[j]], f"{names[i]} and {names[j]}", verbose, rule=config.AGREEMENT_RULE)[0]

    if verbose:
        all_notes = sorted(
            ({"participant": p, "note": n, "rarity_score": r, "closest_wheel_note": w, "distance": d}
             for p, data in people.items()
             for n, r, w, d in zip(data["notes"], data["rarity"], data["wheel"], data["dist"])),
            key=lambda x: x["rarity_score"], reverse=True)
        print("\nTop 3 rarest notes:")
        for i, e in enumerate(all_notes[:3]):
            print(f"{i + 1}. {e['participant']}: '{e['note']}' (rarity {e['rarity_score']:.4f}, "
                  f"closest wheel note '{e['closest_wheel_note']}', distance {e['distance']:.4f})")

    return scores_to_official, pairwise_scores, winners


@app.route('/', methods=['GET'])
def index():
    return render_template('index.html')

# Store submissions temporarily in a global variable (for demo purposes)
submissions = {}
official_messages_default = {
    "Onyx": "The coffee features tasting notes of dark chocolate, orange zest, and oolong tea."
}

@app.route('/submit_notes', methods=['POST'])
def submit_notes():
    participant = request.form['participant']
    message = request.form['message']
    submission = Submission(participant=participant, message=message)
    db.session.add(submission)
    db.session.commit()
    return redirect(url_for('results'))

@app.route('/results', methods=['GET'])
def results():
    submissions = {s.participant: s.message for s in Submission.query.all()}
    if not submissions:
        return "No submissions yet."

    # Process the tasting notes
    scores_to_official, pairwise_scores, _ = process_tasting_notes(submissions, official_messages_default)

    return render_template('results.html', scores_to_official=scores_to_official, pairwise_scores=pairwise_scores)

def run_app():
    app.run(debug=True)

def run_local_demo(day, verbose=True, participants=None):
    """Score one day from the season CSV (see config.py for year, participants and sources)."""
    db = load_notes_from_csv(participants=participants or config.SCORED_PARTICIPANTS)
    official_messages, participants_messages = split_official_and_participants(db.get(day, {}))
    if not official_messages or len(participants_messages) < 2:
        print(f"Day {day}: need at least one official source and two participants "
              f"(have {list(official_messages)} / {list(participants_messages)}); skipping.")
        return None, None, None

    # Process the tasting notes
    scores_to_official, pairwise_scores, winners = process_tasting_notes(participants_messages, official_messages, verbose=verbose)

    # Display the results
    print("\n" + "="*60)
    print(f"FINAL SCORES ({config.SCORING_RULE}, extraction: {config.EXTRACTION_MODEL})")
    print("="*60)

    for source_name in official_messages.keys():
        print(f"\nScores to {source_name} Notes:")
        for i, (participant, score) in enumerate(sorted(scores_to_official[source_name].items(), key=lambda x: x[1], reverse=True)):
            print(f"{i+1}. {participant}: {score:.4f}")
        print(f"Winner vs {source_name}: {winners[source_name]}")

    print("\nPairwise Agreement Scores:")
    for i, (pair, score) in enumerate(sorted(pairwise_scores.items(), key=lambda x: x[1], reverse=True)):
        print(f"{i+1}. {pair[0]} and {pair[1]}: {score:.4f}")

    return scores_to_official, pairwise_scores, winners

if __name__ == '__main__':

    if len(sys.argv) > 1:
        if sys.argv[1] == '--all':
            for day in range(1, config.NUM_DAYS + 1):
                print(f"\n{'='*80}")
                print(f"DAY {day}")
                print(f"{'='*80}")
                run_local_demo(day=day, verbose=False)
        else:
            day = int(sys.argv[1])  # Convert the argument to an integer
            run_local_demo(day=day, verbose=True)
    else:
        day = 1
        # just running all the functions with manually input notes from people's signal messages
        # so, no sqlite or anything, just all the day's data in a big dictionary
        run_local_demo(day=day, verbose=True)

    # run_app() # for running as a Flask web app with sqlite backend