"""Step 5: the blind human review sheet.

  prepare  writes analysis/match_quality/sheet_<tab>.csv for each review tab. Rows are shuffled and
           show only the two flavors (never a model grade, the day, or who wrote it).
  ingest   reads the filled tabs back (exported to analysis/match_quality/filled_<tab>.csv) and
           writes human_labels.csv for evaluate.py.

Tabs: "Gold - Caitlin" (all gold pairs), "Overlap - Shervin" (50 of them), "Queue - Caitlin"
(the non-gold pairs the models disagreed or were unsure about, plus a 10% audit).

Run: .venv/bin/python -m experiments.match_quality.review prepare|ingest
"""
import random
import sys

import pandas as pd

from experiments.match_quality.evaluate import model_label_summary, review_queue
from experiments.match_quality.pairs import OUT, SEED

TABS = {"Gold - Caitlin": ("gold", "Caitlin"), "Overlap - Shervin": ("overlap", "Shervin"),
        "Queue - Caitlin": ("queue", "Caitlin")}
HEADER = ["pair_id", "Taster's flavor", "Onyx flavor", "Grade (1 / ½ / 0)", "Unsure", "Comment"]
GRADE_OF = {"1": "same", "½": "family", "0.5": "family", "1/2": "family", "0": "unrelated"}


def slug(tab):
    return tab.split(" - ")[0].lower()


def prepare():
    pairs = pd.read_csv(OUT / "pairs.csv")
    queue = review_queue(pairs, model_label_summary(pairs))
    ids = {"gold": pairs.pair_id[pairs.gold].tolist(), "overlap": pairs.pair_id[pairs.overlap].tolist(),
           "queue": queue.pair_id.tolist()}
    by_id = pairs.set_index("pair_id")
    for tab, (kind, _) in TABS.items():
        rows = ids[kind][:]
        random.Random(f"{SEED}-{kind}").shuffle(rows)
        out = pd.DataFrame([[pid, by_id.taster_flavor[pid], by_id.onyx_flavor[pid], "", False, ""] for pid in rows],
                           columns=HEADER)
        out.to_csv(OUT / f"sheet_{slug(tab)}.csv", index=False)
        print(f"{tab}: {len(out)} rows -> sheet_{slug(tab)}.csv")


INSTRUCTIONS = [
    "Grading flavor pairs",
    "",
    "Each row has two flavors: one a taster wrote, one from Onyx's official notes. Grade how well they match.",
    "You won't see what the computer said, on purpose. Grade each row on its own, and don't look anything up about the coffee.",
    "",
    "Use the flavor wheels to decide what's in the same family.",
    "First the Counter Culture wheel: https://counterculturecoffee.com/cdn/shop/files/flavor-wheel_1280x.png",
    "For words it doesn't have (sour, winey, fermented, papery...), the SCA wheel: https://notbadcoffee.com/flavor-wheel-en/",
    "If the two wheels disagree, go with Counter Culture.",
    "",
    "1 = Same flavor. The same entry on the wheel, a synonym, or that entry with an extra word that isn't its own entry: red cherry / cherry, raw honey / honey, cocoa / chocolate, tart / sour.",
    "½ = Same family. Two different entries in the same group (for fruit, the same fruit subgroup: Citrus, Berry, Stone Fruit, Tropical...): raspberry / strawberry, peach / plum, cherry / black cherry.",
    "    Also a group name and something in it (fruity / cherry, nutty / hazelnut), and a sour word with a tart fruit (tart / lemon).",
    "0 = No match. Different groups: raspberry / cherry (Berry vs Stone Fruit), chocolate / vanilla. Pairs that only share a word: cherry tomato / cherry, brown spice / brown sugar.",
    "    Texture words never match (juicy, silky, syrupy, crisp, creamy body), unless both sides are the same texture word: juicy / juicy is 1.",
    "",
    "If a word isn't on either wheel, put it where it obviously belongs (cranberry is a berry).",
    "If you're unsure, give your best guess and choose yes under Unsure. Use the comment box for anything odd.",
    "",
    "Tabs: Gold - Caitlin (151 pairs, the test set), Overlap - Shervin (50 of the same pairs, to measure how often two people agree), Queue - Caitlin (pairs the computers disagreed or were unsure about).",
]


def workbook():
    """Build review_sheet.xlsx (Instructions + the three tabs) for upload to Google Drive."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = Workbook()
    ins = wb.active
    ins.title = "Instructions"
    for i, line in enumerate(INSTRUCTIONS, 1):
        ins.cell(i, 1, line)
    ins["A1"].font = Font(bold=True, size=14)
    ins.column_dimensions["A"].width = 160
    for tab in TABS:
        df = pd.read_csv(OUT / f"sheet_{slug(tab)}.csv")
        ws = wb.create_sheet(tab)
        ws.append(HEADER)
        for r in df.itertuples(index=False):
            ws.append([r[0], r[1], r[2], None, None, None])
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="DDE6F0")
        n = len(df) + 1
        grade = DataValidation(type="list", formula1='"1,½,0"', allow_blank=True)
        unsure = DataValidation(type="list", formula1='"yes"', allow_blank=True)
        ws.add_data_validation(grade); ws.add_data_validation(unsure)
        grade.add(f"D2:D{n}"); unsure.add(f"E2:E{n}")
        ws.freeze_panes = "B2"
        for col, w in zip("ABCDEF", (9, 32, 32, 18, 10, 40)):
            ws.column_dimensions[col].width = w
    path = OUT / "review_sheet.xlsx"
    wb.save(path)
    print(path)


def ingest():
    rows = []
    for tab, (kind, reviewer) in TABS.items():
        path = OUT / f"filled_{slug(tab)}.csv"
        if not path.exists():
            continue
        df = pd.read_csv(path, dtype=str).fillna("")
        for r in df.itertuples(index=False):
            grade = GRADE_OF.get(str(r[3]).strip())
            if grade:
                rows.append({"pair_id": r[0], "reviewer": reviewer, "grade": grade, "sheet": kind,
                             "unsure": str(r[4]).strip().lower() in ("yes", "true"), "comment": r[5]})
    out = pd.DataFrame(rows, columns=["pair_id", "reviewer", "grade", "sheet", "unsure", "comment"])
    out.to_csv(OUT / "human_labels.csv", index=False)
    print(out.groupby(["sheet", "reviewer"]).size().to_string() if len(out) else "no grades yet")


if __name__ == "__main__":
    {"prepare": prepare, "workbook": workbook, "ingest": ingest}[sys.argv[1]]()
