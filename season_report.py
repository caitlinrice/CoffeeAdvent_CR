"""
Season leaderboard (markdown) and results page (self-contained HTML) from the scored-day JSON
files that score_day.py writes to config.SEASON_DIR/days/.

    .venv/bin/python season_report.py      # rebuild from existing day files (no API calls)

Works for any number of tasters (config.SCORED_PARTICIPANTS); a day may be missing some of them
(scored with --now). The page has no external dependencies and is built to be read on a phone:
everything important is visible text (hover tooltips are extras only). It only ever contains
scored days, so nothing un-tasted is spoiled.

For sharing in Signal it also writes share/day_NN.txt (plain-text summary to paste),
share/day_NN.png (phone-sized image: the day's result and standings) and share/day_NN_season.png
(the season's rarity results and the last week of ratings), both via headless Chrome.
"""
import html
import json

import config

# Categorical series colors (light, dark), fixed order = config.PARTICIPANTS order, validated with
# the dataviz palette script for 5 slots in both modes. Light-mode slots 3-5 sit under 3:1 contrast,
# so every chart also carries name labels and there's a table view.
SERIES = [("#2a78d6", "#3987e5"), ("#eb6834", "#d95926"), ("#1baf7a", "#199e70"),
          ("#eda100", "#c98500"), ("#e87ba4", "#d55181"), ("#6250d6", "#9085e9"),
          ("#008300", "#008300"), ("#e34948", "#e66767")]   # slot 6 (Steve) is purple: green would read like Ash
# Sequential blue ramp (steps 100..700) for the ratings table; reversed on dark surfaces so low
# ratings recede toward the background.
RAMP = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]


def load_days():
    folder = config.SEASON_DIR / "days"
    if not folder.exists():
        return []
    return sorted((json.loads(p.read_text()) for p in folder.glob("day_*.json")), key=lambda d: d["day"])


def tasters():
    return [p.capitalize() for p in config.SCORED_PARTICIPANTS]


def sources(days):
    seen = {s for d in days for s in d["vs"]}
    return [s for s in config.OFFICIAL_SOURCES if s in seen]


def score(d, source, t):
    """Taster t's score vs source on day d, or None if they weren't scored that day."""
    v = d["vs"].get(source, {}).get(t)
    return v["score"] if v else None


def record(days, source):
    wins = {t: 0 for t in tasters()}
    ties = 0
    for d in days:
        w = d["winners"].get(source)
        if w in wins:
            wins[w] += 1
        elif w == "tie":
            ties += 1
    return wins, ties


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def pair_agreement(days):
    """[(pair label, mean agreement, days together)] sorted most in sync first."""
    by_pair = {}
    for d in days:
        for pair, a in d["agreement"].items():
            by_pair.setdefault(pair, []).append(a["score"])
    rows = [(p, mean(v), len(v)) for p, v in by_pair.items()]
    return sorted(rows, key=lambda r: -r[1])


def ranked(wins):
    return sorted(wins.items(), key=lambda kv: (-kv[1], tasters().index(kv[0])))


def standings_line(days=None):
    days = load_days() if days is None else days
    if not days:
        return "No days scored yet."
    parts = []
    for s in sources(days):
        wins, ties = record(days, s)
        parts.append(f"vs {s}: " + ", ".join(f"{t} {n}" for t, n in ranked(wins)) + (f" ({ties} tied)" if ties else ""))
    return f"Standings after {len(days)} day(s): " + "; ".join(parts)


# ------------------------------------------------------------------ markdown

def build_markdown(days):
    ts, srcs = tasters(), sources(days)
    out = [f"# Coffee Advent {config.YEAR} leaderboard", ""]
    if not days:
        return "\n".join(out + ["No days scored yet."]) + "\n"
    s0 = days[-1]["settings"]
    out += [f"{len(days)} day(s) scored · rule `{s0['rule']}` · extraction `{s0['extraction_model']}`", "",
            "| | " + " | ".join(ts) + " |", "|---|" + "---|" * len(ts)]
    for s in srcs:
        wins, ties = record(days, s)
        out.append(f"| Wins vs {s}" + (f" ({ties} tied)" if ties else "") + " | " + " | ".join(str(wins[t]) for t in ts) + " |")
        out.append(f"| Avg score vs {s} | " + " | ".join(
            (f"{m:.2f}" if (m := mean([score(d, s, t) for d in days])) is not None else "–") for t in ts) + " |")
    out.append("| Avg rating | " + " | ".join(
        (f"{m:.1f}" if (m := mean([d['ratings'].get(t) for d in days])) is not None else "–") for t in ts) + " |")
    out.append("| Days scored | " + " | ".join(str(sum(t in d["vs"].get(srcs[0], {}) for d in days)) for t in ts) + " |")
    pairs = pair_agreement(days)
    if pairs:
        out += ["", "Most in sync: " + "; ".join(f"{p} {m:.2f}" for p, m, _ in pairs[:3])]
    main = srcs[0]
    out += ["", f"| Day | Coffee | Winner vs {main} | " + " | ".join(f"Winner vs {s}" for s in srcs[1:])
            + (" | " if srcs[1:] else "") + "Rarest note | Missing |",
            "|---|---|---|" + "---|" * len(srcs[1:]) + "---|---|"]
    for d in days:
        cells = [str(d["day"]), d["coffee"].get("bean", "")]
        for s in srcs:
            w = d["winners"].get(s, "–")
            sc = score(d, s, w)
            cells.append(f"{w} ({sc:.2f})" if sc is not None else str(w))
        cells.append(f"'{d['rarest'][0]['note']}' ({d['rarest'][0]['taster']})" if d["rarest"] else "–")
        cells.append(", ".join(d.get("missing", [])) or "–")
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"



# ------------------------------------------------------------------ html building blocks
#
# Everything a reader needs is visible as text: the page is shared in a Signal thread and mostly
# read on phones, where hover tooltips don't exist. Tooltips on the race chart are extras only.

W = 720
ML, MR = 34, 92


def _x(day, n_days, band=False):
    span = W - ML - MR
    step = span / n_days
    return ML + step * (day - 1) + (0 if band else step / 2), step


def _y(v, vmax, h, mt=14, mb=28):
    return mt + (h - mt - mb) * (1 - v / vmax)


def _day_ticks(n_days, y, x_of):
    return "".join(f"<text class='tick' x='{x_of(day):.1f}' y='{y}' text-anchor='middle'>{day}</text>"
                   for day in range(1, n_days + 1) if n_days <= 12 or day % 2 == 1 or day == n_days)


def _svg(title, body, h):
    return f"<svg viewBox='0 0 {W} {h}' role='img' aria-label='{html.escape(title)}'>{body}</svg>"


def _tip(text):
    return f"data-tip='{html.escape(text, quote=True)}'"


def _lines(series_points, vmax, n_days, label_fmt, h):
    """series_points: {taster index: [(day, value)]}."""
    g, ends = [], []
    ts = tasters()
    for i, pts in series_points.items():
        if not pts:
            continue
        coords = [(_x(d, n_days)[0], _y(v, vmax, h)) for d, v in pts]
        g.append(f"<polyline class='l{i}' points='{' '.join(f'{x:.1f},{y:.1f}' for x, y in coords)}'/>")
        g += [f"<circle class='m{i}' cx='{x:.1f}' cy='{y:.1f}' r='4'/>" for x, y in coords]
        ends.append([coords[-1][1], i, label_fmt(pts[-1][1])])
    ends.sort()
    for k in range(1, len(ends)):  # nudge end labels apart
        if ends[k][0] - ends[k - 1][0] < 14:
            ends[k][0] = ends[k - 1][0] + 14
    for y, i, val in ends:
        x = W - MR + 8
        g.append(f"<circle class='m{i}' cx='{x + 4}' cy='{y:.1f}' r='4'/>"
                 f"<text class='endlabel' x='{x + 12}' y='{y + 4:.1f}'>{html.escape(ts[i])} {val}</text>")
    return "".join(g)


def _axes(n_days, vmax, ticks, fmt, h):
    g = [f"<line class='grid' x1='{ML}' x2='{W - MR}' y1='{_y(t, vmax, h):.1f}' y2='{_y(t, vmax, h):.1f}'/>"
         f"<text class='tick' x='{ML - 6}' y='{_y(t, vmax, h) + 4:.1f}' text-anchor='end'>{fmt(t)}</text>" for t in ticks]
    g.append(_day_ticks(n_days, h - 8, lambda day: _x(day, n_days)[0]))
    g.append(f"<line class='baseline' x1='{ML}' x2='{W - MR}' y1='{_y(0, vmax, h):.1f}' y2='{_y(0, vmax, h):.1f}'/>")
    return "".join(g)


def _hover_columns(n_days, tips, h, mt=14, mb=28):
    g = []
    for day, text in tips.items():
        x0, step = _x(day, n_days, band=True)
        xc, _ = _x(day, n_days)
        g.append(f"<g class='hit' tabindex='0' {_tip(text)}>"
                 f"<line class='guide' x1='{xc:.1f}' x2='{xc:.1f}' y1='{mt}' y2='{h - mb}'/>"
                 f"<rect x='{x0:.1f}' y='{mt}' width='{step:.1f}' height='{h - mt - mb}'/></g>")
    return "".join(g)


def chart_cumulative_wins(days, source, n_days):
    ts, h = tasters(), 250
    totals = {t: 0 for t in ts}
    series = {i: [] for i in range(len(ts))}
    tips = {}
    for d in days:
        w = d["winners"].get(source)
        if w in totals:
            totals[w] += 1
        for i, t in enumerate(ts):
            series[i].append((d["day"], totals[t]))
        tips[d["day"]] = f"After day {d['day']}\n" + "\n".join(
            f"{t}: {n}" for t, n in ranked(totals)) + f"\nDay {d['day']} winner: {w}"
    vmax = max(4, max(totals.values()) + 1)
    step = 1 if vmax <= 6 else (2 if vmax <= 12 else 4)
    ticks = list(range(0, vmax + step, step))
    body = _axes(n_days, ticks[-1], ticks, str, h) + _lines(series, ticks[-1], n_days, str, h) + _hover_columns(n_days, tips, h)
    return _svg(f"Cumulative days won vs {source}", body, h)


def _swatch(i):
    return f"<span class='sw s{i}'></span>"


def _name(t):
    ts = tasters()
    return (_swatch(ts.index(t)) if t in ts else "") + html.escape(t)


def _e(x):
    return html.escape(str(x))


def onyx_notes_text(d, src):
    raw = d["raw"].get(src, "")
    parts = [p.strip() for p in raw.split("|")] if "|" in raw else [raw.strip()]
    return " · ".join(p for p in parts if p)


def day_rows(d, src):
    """[(taster, score, matched [(mine, theirs)], closest miss (mine, theirs) or None, rating)], best first."""
    rows = []
    for t, v in d["vs"].get(src, {}).items():
        hits = [(p["mine"], p["theirs"] + (" (½)" if p.get("credit") == 0.5 else "")) for p in v["pairs"] if p["counted"]]
        miss = next(((p["mine"], p["theirs"]) for p in v["pairs"] if not p["counted"]), None)
        rows.append((t, v["score"], hits, miss, d["ratings"].get(t)))
    w = d["winners"].get(src)
    return sorted(rows, key=lambda r: (r[0] != w, -r[1]))


def best_catch(d, src):
    """The rarest taster note that earned credit against src today: {taster, mine, theirs, credit,
    rarity}, or None. Rarity is our own score for the taster's note (rarity_metrics), not how often
    Onyx uses the flavor; norming by Onyx's own word frequency is on the roadmap."""
    best = None
    for t, v in d["vs"].get(src, {}).items():
        rar = {n["note"]: n["rarity"] for n in d.get("rarity", {}).get(t, [])}
        for p in v["pairs"]:
            if p["counted"] and p.get("credit", 1.0) > 0 and p["mine"] in rar:
                c = {"taster": t, "mine": p["mine"], "theirs": p["theirs"],
                     "credit": p.get("credit", 1.0), "rarity": rar[p["mine"]]}
                if best is None or (c["rarity"], c["credit"]) > (best["rarity"], best["credit"]):
                    best = c
    return best


def _catch_text(c):
    return f"{c['mine']} → {c['theirs']}" + (" (½)" if c["credit"] == 0.5 else "")


def most_in_sync_today(d):
    if not d["agreement"]:
        return None
    pair, a = max(d["agreement"].items(), key=lambda kv: kv[1]["score"])
    return pair, a["score"]


def day_block(d, src, show_title=True):
    """The day's result: coffee, Onyx's notes, ranked tasters with what matched, rarest note."""
    c = d["coffee"]
    title = f"Day {d['day']}" + (f" · {_e(c['bean'])}" if c.get("bean") else "")
    sub = " · ".join(_e(c[k]) for k in ("origin", "process", "varietal") if c.get(k))
    rows = day_rows(d, src)
    top = max([r[1] for r in rows] + [0.5])
    parts = [f"<h2>{title}</h2>"] if show_title else []
    if sub:
        parts.append(f"<p class='muted'>{sub}</p>")
    parts.append(f"<p class='onyx'><span class='label'>{_e(src)}:</span> {_e(onyx_notes_text(d, src))}</p><ol class='rank'>")
    w = d["winners"].get(src)
    for pos, (t, sc, hits, miss, rating) in enumerate(rows, 1):
        i = tasters().index(t) if t in tasters() else 0
        if hits:
            why = "matched " + ", ".join(f"{_e(m)} → {_e(o)}" for m, o in hits)
        elif miss:
            why = "no match"
        else:
            why = "no notes extracted"
        rated = f" · rated {rating:g}" if rating is not None else ""
        trophy = " 🏆" if t == w else ""
        parts.append(f"<li><div class='line'><span class='pos'>{pos}</span><span class='who'>{_name(t)}{trophy}</span>"
                     f"<span class='bar'><i class='s{i}' style='width:{100 * sc / top:.0f}%'></i></span>"
                     f"<span class='sc'>{sc:.2f}</span></div><div class='why'>{why}{rated}</div></li>")
    parts.append("</ol><ul class='facts'>")
    if d["rarest"]:
        r = d["rarest"][0]
        parts.append(f"<li><span class='label'>Rarest note</span> “{_e(r['note'])}” ({_name(r['taster'])})</li>")
    catch = best_catch(d, src)
    if catch:
        parts.append(f"<li><span class='label'>Best catch</span> {_e(_catch_text(catch))} ({_name(catch['taster'])})</li>")
    sync = most_in_sync_today(d)
    if sync:
        parts.append(f"<li><span class='label'>Most in sync</span> {_e(sync[0])} ({sync[1]:.2f})</li>")
    if w == "tie":
        parts.append("<li><span class='label'>Result</span> a tie</li>")
    if d.get("missing"):
        parts.append(f"<li><span class='label'>No notes</span> {', '.join(_e(m) for m in d['missing'])}</li>")
    parts.append("</ul>")
    return "".join(parts)


def standings_table(days, src):
    wins, ties = record(days, src)
    avg = {t: mean([score(d, src, t) for d in days]) for t in tasters()}
    tasted = {t: sum(t in d["vs"].get(src, {}) for d in days) for t in tasters()}
    order = sorted(tasters(), key=lambda t: (-wins[t], -(avg[t] or 0)))
    rows = "".join(f"<tr><td class='num'>{k}</td><td>{_name(t)}</td><td class='num'><b>{wins[t]}</b></td>"
                   f"<td class='num'>{(f'{avg[t]:.2f}' if avg[t] is not None else '–')}</td>"
                   f"<td class='num muted'>{tasted[t]}</td></tr>" for k, t in enumerate(order, 1))
    note = f"<p class='muted small'>{ties} day(s) tied.</p>" if ties else ""
    return (f"<table class='standings'><tr><th></th><th></th><th class='num'>Days won</th>"
            f"<th class='num'>Avg score</th><th class='num'>Days tasted</th></tr>{rows}</table>{note}")


def rarity_section(days):
    awards = {t: 0 for t in tasters()}
    for d in days:
        if d["rarest"] and d["rarest"][0]["taster"] in awards:
            awards[d["rarest"][0]["taster"]] += 1
    per_person = {t: [] for t in tasters()}
    season = []
    for d in days:
        for t, notes in d.get("rarity", {}).items():
            for n in notes:
                if t in per_person:
                    per_person[t].append(n["rarity"])
                season.append((n["rarity"], n["note"], t, d["day"], n["closest_wheel_note"]))
    if not season:  # day files from before per-taster rarity was recorded
        season = [(r["rarity"], r["note"], r["taster"], d["day"], r["closest_wheel_note"]) for d in days for r in d["rarest"]]
    season.sort(reverse=True)

    p = ["<h2>Rarest notes</h2><p class='muted'>How unusual a note is: far from the standard coffee flavor "
         "wheel and uncommon as a phrase. Each day's rarest note wins the award.</p><div class='cols'>"]
    order = sorted(tasters(), key=lambda t: -awards[t])
    p.append("<div class='card'><h3>Rare-note awards</h3><table>" + "".join(
        f"<tr><td>{_name(t)}</td><td class='num'><b>{awards[t]}</b></td></tr>" for t in order) + "</table></div>")
    avg = {t: mean(v) for t, v in per_person.items()}
    if any(v is not None for v in avg.values()):
        order = sorted((t for t in tasters() if avg[t] is not None), key=lambda t: -avg[t])
        p.append("<div class='card'><h3>Most adventurous palate</h3><p class='muted small'>Average rarity of all "
                 "your notes</p><table>" + "".join(
                     f"<tr><td>{_name(t)}</td><td class='num'>{avg[t]:.2f}</td></tr>" for t in order) + "</table></div>")
    p.append("</div><div class='card'><h3>Rarest notes of the season so far</h3><table>"
             "<tr><th>Note</th><th>Who</th><th class='num'>Day</th><th>Nearest flavor-wheel term</th></tr>" + "".join(
                 f"<tr><td>“{_e(n)}”</td><td>{_name(t)}</td><td class='num'>{day}</td><td class='muted'>{_e(w).lower()}</td></tr>"
                 for _, n, t, day, w in season[:5]) + "</table></div>")
    return "".join(p)


def ratings_section(days, recent=None):
    """Ratings table, newest day first. `recent` limits it to the last N days (for the share image)."""
    ts = tasters()
    if not any(v is not None for d in days for v in d["ratings"].values()):
        return ""

    def cell(v):
        if v is None:
            return "<td class='rt none'>–</td>"
        q = max(0, min(6, int(round((v - 3) / 7 * 6))))  # 3/10 or less = lightest, 10/10 = darkest
        return f"<td class='rt q{q}'>{v:g}</td>"

    head = "<tr><th>Day</th>" + "".join(f"<th class='rt'>{_swatch(i)}{_e(t)}</th>" for i, t in enumerate(ts)) + "<th class='rt'>Avg</th></tr>"
    body = []
    shown = list(reversed(days))[:recent] if recent else list(reversed(days))
    for d in shown:
        vals = [d["ratings"].get(t) for t in ts]
        avg = mean(vals)
        bean = _e(d["coffee"].get("bean", ""))
        body.append(f"<tr><td class='dayname'><b>{d['day']}</b> <span class='muted bean'>{bean}</span></td>" + "".join(cell(v) for v in vals)
                    + (f"<td class='rt avg'>{avg:.1f}</td>" if avg is not None else "<td class='rt none'>–</td>") + "</tr>")
    person_avg = [mean([d["ratings"].get(t) for d in days]) for t in ts]
    foot = "<tr class='foot'><td>Avg</td>" + "".join(
        f"<td class='rt avg'>{a:.1f}</td>" if a is not None else "<td class='rt none'>–</td>" for a in person_avg) + "<td></td></tr>"

    rated = [(mean(list(d["ratings"].values())), d) for d in days if len([v for v in d["ratings"].values() if v is not None]) >= 2]
    extra = ""
    if len(rated) >= 2:
        fav = sorted(rated, key=lambda x: -x[0])[:3]
        given = lambda d: {t: v for t, v in d["ratings"].items() if v is not None}   # skip unrated tasters
        spread = max(rated, key=lambda x: max(given(x[1]).values()) - min(given(x[1]).values()))
        hi = max(given(spread[1]).items(), key=lambda kv: kv[1])
        lo = min(given(spread[1]).items(), key=lambda kv: kv[1])
        extra = ("<ul class='facts'><li><span class='label'>Group favorites</span> " + "; ".join(
            f"day {d['day']} {_e(d['coffee'].get('bean', ''))} ({a:.1f})" for a, d in fav) + "</li>"
            f"<li><span class='label'>Most divisive</span> day {spread[1]['day']} — {_e(hi[0])} {hi[1]:g} vs {_e(lo[0])} {lo[1]:g}</li></ul>")
    scope = f" Last {len(shown)} of {len(days)} days; averages cover all of them." if len(shown) < len(days) else ""
    return (f"<h2>Ratings</h2><p class='muted'>Out of 10, darker = liked it more.{scope}</p>{extra}"
            f"<div class='scroll'><table class='ratings'>{head}{''.join(body)}{foot}</table></div>")


def sync_section(days):
    pairs = pair_agreement(days)
    if not pairs:
        return ""
    top = max(m for _, m, _ in pairs) or 1
    rows = "".join(f"<tr><td>{_e(p)}</td><td class='bar'><span style='width:{100 * m / top:.0f}%'></span></td>"
                   f"<td class='num'>{m:.2f}</td><td class='num muted'>{n}</td></tr>" for p, m, n in pairs)
    best = pairs[0]
    return (f"<h2>Most in sync</h2><p class='hero'>{_e(best[0])} <span class='muted'>· average agreement {best[1]:.2f}</span></p>"
            "<h3>Taste twins</h3><p class='muted'>How much each pair's notes agree with each other (0–1), "
            "most in sync first.</p><table class='twins'><tr><th>Pair</th><th></th>"
            f"<th class='num'>Agreement</th><th class='num'>Days</th></tr>{rows}</table>")


HOW_IT_WORKS = """<h2>How scoring works</h2><ul class='how'>
<li>Claude boils each person's note down to a list of flavors, then grades each of your flavors against
Onyx's using coffee flavor wheels: the same flavor is a full point ("cocoa" and "dark chocolate"), the same
family is half (½, "raspberry" and "strawberry"), and anything else is nothing ("cherry tomato" isn't "cherry").
Each of your flavors pairs with at most one of Onyx's.</li>
<li>Your score (0–1) mostly rewards catching Onyx's notes. Flavors you list that don't match cost a little,
so padding doesn't pay. Real scores are low: around 0.3 is a good day. Ties go to whoever's matches were closest in meaning.</li>
<li>Rarity rewards unusual notes: far from the standard coffee flavor wheel and uncommon as a phrase.
Taste twins compares two people's notes with each other the same way.</li></ul>"""


def table_view(days, src):
    ts = tasters()
    head = "<tr><th>Day</th>" + "".join(f"<th>{_e(t)}</th>" for t in ts) + "<th>Winner</th>" + \
           "".join(f"<th>{_e(t)} rating</th>" for t in ts) + "</tr>"
    rows = []
    for d in days:
        cells = "".join(f"<td class='num'>{v:.2f}</td>" if (v := score(d, src, t)) is not None else "<td>–</td>" for t in ts)
        cells += f"<td>{_e(d['winners'].get(src, '–'))}</td>"
        cells += "".join(f"<td class='num'>{d['ratings'][t]:g}</td>" if d["ratings"].get(t) is not None else "<td>–</td>" for t in ts)
        rows.append(f"<tr><td class='num'>{d['day']}</td>{cells}</tr>")
    return (f"<details class='tableview'><summary>All scores as a table</summary><div class='scroll'><table>{head}"
            f"{''.join(rows)}</table></div></details>")


def _css():
    n = len(SERIES)
    light = "".join(f"--s{i}:{SERIES[i][0]};" for i in range(n)) + "".join(f"--q{k}:{RAMP[k]};" for k in range(7)) + \
        "".join(f"--qt{k}:{'#0b0b0b' if k <= 3 else '#ffffff'};" for k in range(7))
    dark = "".join(f"--s{i}:{SERIES[i][1]};" for i in range(n)) + "".join(f"--q{k}:{RAMP[6 - k]};" for k in range(7)) + \
        "".join(f"--qt{k}:{'#f0efec' if k <= 2 else '#0b0b0b'};" for k in range(7))
    per_series = "".join(
        f".sw.s{i},.bar i.s{i}{{background:var(--s{i})}} svg .l{i}{{stroke:var(--s{i})}} svg .m{i}{{fill:var(--s{i})}}"
        for i in range(n))
    per_bin = "".join(f"td.rt.q{k}{{background:var(--q{k});color:var(--qt{k})}}" for k in range(7))
    dark_tokens = ("color-scheme:dark;--surface:#1a1a19;--card:#222220;--ink:#f0efec;--ink2:#c3c2b7;--muted:#9a988f;"
                   "--grid:#2f2f2c;--base:#55544f;--line:#34332f;--track:#2c2b28;" + dark)
    return f"""
:root {{ color-scheme:light; --surface:#fcfcfb; --card:#ffffff; --ink:#0b0b0b; --ink2:#52514e; --muted:#6f6d66;
  --grid:#e7e6e1; --base:#b9b7af; --line:#e2e0da; --track:#efeee9; {light} }}
@media (prefers-color-scheme: dark) {{ :root:where(:not([data-theme="light"])) {{ {dark_tokens} }} }}
:root[data-theme="dark"] {{ {dark_tokens} }}
* {{ box-sizing:border-box }} body {{ margin:0; background:var(--surface); color:var(--ink);
  font:16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif }}
main {{ max-width:760px; margin:0 auto; padding:20px 16px 56px }}
h1 {{ font-size:24px; margin:0 }} h2 {{ font-size:19px; margin:34px 0 6px }} h3 {{ font-size:15px; margin:16px 0 4px; color:var(--ink2) }}
.muted {{ color:var(--muted) }} .small {{ font-size:13px }} .lede {{ color:var(--muted); margin:2px 0 0 }}
.card, section.today, details.day {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px 16px; margin:12px 0 }}
section.today h2 {{ margin-top:0 }}
.onyx {{ margin:4px 0 10px }} .label {{ color:var(--muted); font-size:14px; margin-right:6px }}
ol.rank {{ list-style:none; margin:0; padding:0 }}
ol.rank li {{ padding:7px 0; border-top:1px solid var(--line) }} ol.rank li:first-child {{ border-top:0 }}
.line {{ display:grid; grid-template-columns:22px minmax(92px,auto) 1fr 44px; align-items:center; gap:8px }}
.pos {{ color:var(--muted); font-variant-numeric:tabular-nums }} .who {{ font-weight:600; white-space:nowrap }}
.bar {{ height:10px; background:var(--track); border-radius:0 5px 5px 0; overflow:hidden }}
.bar i {{ display:block; height:100%; border-radius:0 5px 5px 0 }}
.sc {{ text-align:right; font-variant-numeric:tabular-nums; font-weight:600 }}
.why {{ font-size:14px; color:var(--ink2); margin:2px 0 0 30px }}
ul.facts {{ list-style:none; padding:0; margin:10px 0 0; font-size:15px }} ul.facts li {{ margin:3px 0 }}
.sw {{ display:inline-block; width:10px; height:10px; border-radius:3px; margin-right:6px; vertical-align:baseline }}
{per_series} {per_bin}
.legend {{ display:flex; flex-wrap:wrap; gap:4px 16px; font-size:14px; color:var(--ink2); margin:4px 0 }}
svg {{ width:100%; height:auto; display:block; overflow:visible }}
svg .grid {{ stroke:var(--grid); stroke-width:1 }} svg .baseline {{ stroke:var(--base); stroke-width:1 }}
svg .tick {{ fill:var(--muted); font-size:12px }} svg .endlabel {{ fill:var(--ink2); font-size:13px }}
svg polyline {{ fill:none; stroke-width:2; stroke-linejoin:round }} svg circle {{ stroke:var(--surface); stroke-width:2 }}
svg .hit rect {{ fill:transparent }} svg .hit .guide {{ stroke:var(--base); stroke-width:1; opacity:0 }}
svg .hit:hover .guide, svg .hit:focus .guide {{ opacity:1 }} svg .hit:focus {{ outline:none }}
#tip {{ position:fixed; pointer-events:none; background:var(--card); color:var(--ink); border:1px solid var(--line);
  border-radius:8px; padding:6px 10px; font-size:13px; white-space:pre; box-shadow:0 4px 14px rgba(0,0,0,.12); display:none; z-index:9 }}
table {{ border-collapse:collapse; width:100%; font-size:15px; margin:4px 0 }}
th, td {{ border-bottom:1px solid var(--line); padding:5px 8px; text-align:left }} th {{ color:var(--ink2); font-weight:600; font-size:13px }}
td.num, th.num {{ text-align:right; font-variant-numeric:tabular-nums }}
.cols {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(240px, 1fr)); gap:0 12px }}
table.ratings {{ font-size:14px }} table.ratings th.rt, td.rt {{ text-align:center; font-variant-numeric:tabular-nums; padding:5px 4px; white-space:nowrap }}
td.rt {{ border:2px solid var(--surface) }} td.rt.none {{ color:var(--muted) }} td.rt.avg {{ font-weight:600 }}
td.dayname {{ max-width:200px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }} tr.foot td {{ font-weight:600; border-bottom:0 }}
.hero {{ font-size:20px; font-weight:650; margin:4px 0 }}
table.standings td:nth-child(2), table.twins td:first-child, td.dayname {{ white-space:nowrap }}
@media (max-width: 520px) {{ table.twins td.bar, table.twins th:nth-child(2), td.dayname .bean {{ display:none }}
  table.ratings {{ font-size:13px }} table.ratings th.rt .sw {{ display:none }} table.ratings th, table.ratings td {{ padding:5px 2px }} }}
table.twins td.bar {{ width:40% }} table.twins td.bar span {{ display:block; height:8px; border-radius:0 4px 4px 0; background:var(--ink2); opacity:.5 }}
details summary {{ cursor:pointer; color:var(--ink2); font-size:15px }} details.day summary {{ font-weight:600; color:var(--ink) }}
.scroll {{ overflow-x:auto }}
ul.how {{ padding-left:18px; color:var(--ink2); font-size:15px }} ul.how li {{ margin:6px 0 }}
"""


JS = """
const tip = document.getElementById('tip');
function show(el, x, y) { tip.textContent = el.dataset.tip; tip.style.display = 'block';
  const r = tip.getBoundingClientRect(); let left = x + 14, top = y + 14;
  if (left + r.width > innerWidth - 8) left = x - r.width - 14; if (top + r.height > innerHeight - 8) top = y - r.height - 14;
  tip.style.left = left + 'px'; tip.style.top = top + 'px'; }
document.querySelectorAll('[data-tip]').forEach(el => {
  el.addEventListener('mousemove', e => show(el, e.clientX, e.clientY));
  el.addEventListener('mouseleave', () => tip.style.display = 'none');
  el.addEventListener('focus', () => { const b = el.getBoundingClientRect(); show(el, b.left + b.width / 2, b.top); });
  el.addEventListener('blur', () => tip.style.display = 'none');
});
"""


def _page(title, body, theme=None, script=True):
    theme_attr = f" data-theme='{theme}'" if theme else ""
    return (f"<!doctype html><html lang='en'{theme_attr}><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'><title>{_e(title)}</title>"
            f"<style>{_css()}</style></head><body><main>{body}</main>"
            + (f"<div id='tip' role='tooltip'></div><script>{JS}</script>" if script else "") + "</body></html>")


def build_html(days):
    srcs = sources(days)
    n_days = config.NUM_DAYS
    if not days or not srcs:
        return _page(f"Coffee Advent {config.YEAR}", f"<h1>Coffee Advent {config.YEAR}</h1><p class='lede'>No days "
                     "scored yet. Run score_day.py once the day's notes and Onyx's notes are in.</p>")
    src = srcs[0]
    latest = days[-1]
    ts = tasters()
    legend = "<div class='legend'>" + "".join(f"<span>{_swatch(i)}{_e(t)}</span>" for i, t in enumerate(ts)) + "</div>"
    p = [f"<h1>Coffee Advent {config.YEAR}</h1><p class='lede'>Day {latest['day']} of {n_days} · scored against {_e(src)}'s notes</p>",
         f"<section class='today'>{day_block(latest, src)}</section>",
         f"<h2>Standings</h2>{standings_table(days, src)}"]
    if len(days) >= 2:
        p.append(f"<h2>The race</h2>{legend}<div class='card'><h3>Days won</h3>{chart_cumulative_wins(days, src, n_days)}</div>")
    p.append(rarity_section(days))
    p.append(ratings_section(days))
    p.append(sync_section(days))
    earlier = [d for d in reversed(days[:-1])]
    if earlier:
        p.append("<h2>Earlier days</h2>")
        for d in earlier:
            w = d["winners"].get(src)
            ws = score(d, src, w)
            summary = f"Day {d['day']}" + (f" · {_e(d['coffee']['bean'])}" if d["coffee"].get("bean") else "") + \
                (f" · 🏆 {_e(w)} {ws:.2f}" if ws is not None else (" · tie" if w == "tie" else ""))
            p.append(f"<details class='day'><summary>{summary}</summary>{day_block(d, src, show_title=False)}</details>")
    p.append(HOW_IT_WORKS)
    p.append(table_view(days, src))
    return _page(f"Coffee Advent {config.YEAR} · Day {latest['day']}", "".join(p))


# ------------------------------------------------------------------ Signal: text + image

def share_text(days):
    """A short plain-text summary of the latest day for pasting into Signal (no markdown)."""
    srcs = sources(days)
    if not days or not srcs:
        return ""
    src, d = srcs[0], days[-1]
    bean = d["coffee"].get("bean")
    lines = [f"☕ Coffee Advent day {d['day']}" + (f": {bean}" if bean else ""),
             f"{src}: {onyx_notes_text(d, src)}", ""]
    for pos, (t, sc, hits, miss, rating) in enumerate(day_rows(d, src), 1):
        lead = "🏆" if t == d["winners"].get(src) else f"{pos}."
        detail = f" ({', '.join(f'{m} → {o}' for m, o in hits)})" if hits else ""
        lines.append(f"{lead} {t} {sc:.2f}{detail}")
    lines.append("")
    if d["rarest"]:
        lines.append(f"🦄 Rarest note: “{d['rarest'][0]['note']}” ({d['rarest'][0]['taster']})")
    catch = best_catch(d, src)
    if catch:
        lines.append(f"🎯 Best catch: {_catch_text(catch)} ({catch['taster']})")
    sync = most_in_sync_today(d)
    if sync:
        lines.append(f"🤝 Most in sync: {sync[0]}")
    ratings = {t: v for t, v in d["ratings"].items() if v is not None}
    if ratings:
        lines.append(f"⭐ Avg rating {mean(list(ratings.values())):.1f}/10")
    if d.get("missing"):
        lines.append(f"(No notes from {', '.join(d['missing'])})")
    wins, _ = record(days, src)
    lines += ["", "Standings: " + ", ".join(f"{t} {n}" for t, n in ranked(wins))]
    awards = {}
    for day in days:
        if day["rarest"]:
            awards[day["rarest"][0]["taster"]] = awards.get(day["rarest"][0]["taster"], 0) + 1
    if awards:
        lines.append("Rare-note awards: " + ", ".join(f"{t} {n}" for t, n in sorted(awards.items(), key=lambda kv: -kv[1])))
    catches = {}
    for day in days:
        c = best_catch(day, src)
        if c:
            catches[c["taster"]] = catches.get(c["taster"], 0) + 1
    if catches:
        lines.append("Best-catch awards: " + ", ".join(f"{t} {n}" for t, n in sorted(catches.items(), key=lambda kv: -kv[1])))
    return "\n".join(lines) + "\n"


def share_card_html(days):
    srcs = sources(days)
    src, d = srcs[0], days[-1]
    body = (f"<h1>☕ Coffee Advent {config.YEAR}</h1><section class='today'>{day_block(d, src)}</section>"
            f"<h2>Standings after day {d['day']}</h2>{standings_table(days, src)}")
    return _page(f"Coffee Advent day {d['day']}", body, theme="light", script=False).replace(
        "max-width:760px", "max-width:none")


def share_season_html(days):
    """Second share image: the season's rarity results and the ratings table (last 7 days)."""
    d = days[-1]
    body = (f"<h1>☕ Coffee Advent {config.YEAR}</h1><p class='lede'>Season so far, after day {d['day']}</p>"
            f"{rarity_section(days)}{ratings_section(days, recent=7)}")
    return _page(f"Coffee Advent season after day {d['day']}", body, theme="light", script=False).replace(
        "max-width:760px", "max-width:none").replace("minmax(240px, 1fr)", "minmax(200px, 1fr)")


def chrome_path():
    import shutil
    for candidate in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                      shutil.which("google-chrome"), shutil.which("chromium")):
        if candidate and __import__("os").path.exists(candidate):
            return candidate
    return None


def render_png(html_path, png_path, width=500):
    """Screenshot a page with headless Chrome and trim the empty space below it. Returns True on success.
    Chrome won't lay out narrower than about 500px, so that's the width (1000px at 2x: phone-shaped)."""
    import os
    import subprocess
    if os.environ.get("ADVENT_NO_IMAGE") or not chrome_path():
        return False
    subprocess.run([chrome_path(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", f"--window-size={width},2400",
                    f"--screenshot={png_path}", html_path.as_uri()],
                   check=True, capture_output=True, timeout=60)
    from PIL import Image, ImageChops
    img = Image.open(png_path).convert("RGB")
    bg = Image.new("RGB", img.size, img.getpixel((2, img.height - 2)))
    box = ImageChops.difference(img, bg).getbbox()
    if box:
        img.crop((0, 0, img.width, min(img.height, box[3] + 40))).save(png_path)
    return True


def rebuild():
    days = load_days()
    if not days and not (config.SEASON_DIR / "days").exists():
        return []
    config.SEASON_DIR.mkdir(parents=True, exist_ok=True)
    md = config.SEASON_DIR / "leaderboard.md"
    page = config.SEASON_DIR / "results.html"
    md.write_text(build_markdown(days))
    page.write_text(build_html(days))
    out = [md, page]
    if days and sources(days):
        share = config.SEASON_DIR / "share"
        share.mkdir(exist_ok=True)
        n = days[-1]["day"]
        txt = share / f"day_{n:02d}.txt"
        txt.write_text(share_text(days))
        card = share / f"day_{n:02d}_card.html"
        card.write_text(share_card_html(days))
        out.append(txt)
        season_card = share / f"day_{n:02d}_season_card.html"
        season_card.write_text(share_season_html(days))
        for html_file, png in ((card, share / f"day_{n:02d}.png"), (season_card, share / f"day_{n:02d}_season.png")):
            try:
                if render_png(html_file, png):
                    out.append(png)
            except Exception as e:  # the images are a nice-to-have; never block the report on them
                print(f"Couldn't render {png.name} ({e}); the text summary is still in {txt}")
    return out


if __name__ == "__main__":
    out = rebuild()
    print(standings_line())
    print("Wrote " + ", ".join(str(p) for p in out) if out else "No scored days yet.")
