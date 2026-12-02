"""
Season leaderboard (markdown) and results page (self-contained HTML) from the scored-day JSON
files that score_day.py writes to config.SEASON_DIR/days/.

    .venv/bin/python season_report.py      # rebuild from existing day files (no API calls)

Works for any number of tasters (config.SCORED_PARTICIPANTS); a day may be missing some of them
(scored with --now). The page has no external dependencies: inline SVG charts with hover
tooltips, plus a table view. It only ever contains scored days, so nothing un-tasted is spoiled.
"""
import html
import json

import config

# Categorical series colors (light, dark), fixed order = config.PARTICIPANTS order, validated with
# the dataviz palette script for 5 slots in both modes. Light-mode slots 3-5 sit under 3:1 contrast,
# so every chart also carries name labels and there's a table view.
SERIES = [("#2a78d6", "#3987e5"), ("#eb6834", "#d95926"), ("#1baf7a", "#199e70"),
          ("#eda100", "#c98500"), ("#e87ba4", "#d55181"), ("#008300", "#008300"),
          ("#6250d6", "#9085e9"), ("#e34948", "#e66767")]
RULE_LABELS = {"soft_f1": "soft F1", "soft_f2": "coverage-weighted F2", "current": "2025 rule"}
# Sequential blue ramp (steps 100..700) for the score heatmap; reversed on dark surfaces so low
# scores recede toward the background.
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


# ------------------------------------------------------------------ html charts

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


def chart_score_heatmap(days, source, n_days):
    """Tasters x days; cell shade = score vs source; outlined cell = that day's winner."""
    ts = tasters()
    label_w, cell_h, gap, top = 78, 24, 2, 4
    step = (W - label_w - 8) / n_days
    vals = [score(d, source, t) for d in days for t in ts]
    top_score = max([v for v in vals if v is not None] + [0])
    vmax = max(0.5, min(1.0, -(-top_score // 0.25) * 0.25))
    by_day = {d["day"]: d for d in days}
    g = []
    for r, t in enumerate(ts):
        y = top + r * (cell_h + gap)
        g.append(f"<rect class='sw{r}' x='0' y='{y + 7}' width='10' height='10' rx='3'/>"
                 f"<text class='rowlabel' x='16' y='{y + 16}'>{html.escape(t)}</text>")
        for day in range(1, n_days + 1):
            x = label_w + (day - 1) * step
            d = by_day.get(day)
            v = score(d, source, t) if d else None
            if d is None:
                continue
            if v is None:
                g.append(f"<rect class='absent' x='{x + 1:.1f}' y='{y}' width='{step - gap:.1f}' height='{cell_h}' rx='3' "
                         f"{_tip(f'Day {day} · {t}: no notes')}/>")
                continue
            q = min(6, int(round(v / vmax * 6)))
            win = d["winners"].get(source) == t
            rating = d["ratings"].get(t)
            tip = f"Day {day} · {t}\nScore vs {source}: {v:.2f}" + (" (winner)" if win else "") + \
                  (f"\nRating: {rating:g}" if rating is not None else "")
            g.append(f"<rect class='q{q}' x='{x + 1:.1f}' y='{y}' width='{step - gap:.1f}' height='{cell_h}' rx='3' {_tip(tip)}/>")
            if win:
                g.append(f"<rect class='win' x='{x + 2.5:.1f}' y='{y + 1.5}' width='{step - gap - 3:.1f}' height='{cell_h - 3}' rx='2'/>")
    base = top + len(ts) * (cell_h + gap) + 14
    g.append(_day_ticks(n_days, base, lambda day: label_w + (day - 0.5) * step))
    h = base + 8
    legend = ("<div class='rampkey'><span>0</span>" + "".join(f"<i class='q{k}'></i>" for k in range(7))
              + f"<span>{vmax:g}</span><span class='wkey'><b></b> day's winner</span><span class='wkey'>"
              "<b class='abs'></b> no notes</span></div>")
    return _svg(f"Scores vs {source} by taster and day", "".join(g), h) + legend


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
        tips[d["day"]] = f"After day {d['day']} vs {source}\n" + "\n".join(
            f"{t}: {n}" for t, n in ranked(totals)) + f"\nDay {d['day']} winner: {w}"
    vmax = max(4, max(totals.values()) + 1)
    step = 1 if vmax <= 6 else (2 if vmax <= 12 else 4)
    ticks = list(range(0, vmax + step, step))
    body = _axes(n_days, ticks[-1], ticks, str, h) + _lines(series, ticks[-1], n_days, str, h) + _hover_columns(n_days, tips, h)
    return _svg(f"Cumulative wins vs {source}", body, h)


def chart_ratings(days, n_days):
    ts, h = tasters(), 250
    series = {i: [(d["day"], d["ratings"][t]) for d in days if d["ratings"].get(t) is not None] for i, t in enumerate(ts)}
    tips = {d["day"]: f"Day {d['day']} ratings" + (f" · {d['coffee']['bean']}" if d["coffee"].get("bean") else "") + "\n"
            + "\n".join(f"{t}: {d['ratings'][t]:g}" if d["ratings"].get(t) is not None else f"{t}: –" for t in ts)
            for d in days}
    body = _axes(n_days, 10, [0, 2, 4, 6, 8, 10], str, h) + _lines(series, 10, n_days, lambda v: f"{v:g}", h) + _hover_columns(n_days, tips, h)
    return _svg("Ratings by day", body, h)


def taste_twins(days):
    pairs = pair_agreement(days)
    if not pairs:
        return ""
    top = max(m for _, m, _ in pairs) or 1
    rows = "".join(f"<tr><td>{html.escape(p)}</td><td class='bar'><span style='width:{100 * m / top:.0f}%'></span></td>"
                   f"<td class='num'>{m:.2f}</td><td class='num muted'>{n}</td></tr>" for p, m, n in pairs)
    return ("<h2>Taste twins</h2><p class='muted'>Average agreement between each pair's notes (soft F1, which treats "
            "both people the same, 0–1), most in sync first.</p><div class='chartcard'><table class='twins'><tr><th>Pair</th><th></th>"
            f"<th>Agreement</th><th>Days</th></tr>{rows}</table></div>")


def table_view(days, srcs):
    ts = tasters()
    main = srcs[0]
    head = "<tr><th>Day</th>" + "".join(f"<th>{t} vs {main}</th>" for t in ts) + \
           "".join(f"<th>Winner vs {s}</th>" for s in srcs) + "".join(f"<th>{t} rating</th>" for t in ts) + "</tr>"
    rows = []
    for d in days:
        cells = "".join(f"<td class='num'>{v:.2f}</td>" if (v := score(d, main, t)) is not None else "<td>–</td>" for t in ts)
        cells += "".join(f"<td>{html.escape(str(d['winners'].get(s, '–')))}</td>" for s in srcs)
        cells += "".join(f"<td class='num'>{d['ratings'][t]:g}</td>" if d["ratings"].get(t) is not None else "<td>–</td>" for t in ts)
        rows.append(f"<tr><td class='num'>{d['day']}</td>{cells}</tr>")
    return f"<details class='tableview'><summary>Table view</summary><div class='scroll'><table>{head}{''.join(rows)}</table></div></details>"


# ------------------------------------------------------------------ html page

def _swatch(i):
    return f"<span class='sw s{i}'></span>"


def _name(t):
    ts = tasters()
    return (_swatch(ts.index(t)) if t in ts else "") + html.escape(t)


def day_card(d, srcs):
    c = d["coffee"]
    sub = " · ".join(html.escape(str(c[k])) for k in ("origin", "process", "varietal") if c.get(k))
    parts = [f"<article class='day' id='day-{d['day']}'><header><h3>Day {d['day']}"
             + (f" · {html.escape(str(c['bean']))}" if c.get("bean") else "") + "</h3>"
             + (f"<p class='muted'>{sub}</p>" if sub else "") + "</header><div class='verdicts'>"]
    for s in srcs:
        if s not in d["vs"]:
            continue
        rank = sorted(d["vs"][s].items(), key=lambda kv: -kv[1]["score"])
        scores = " · ".join(f"{_name(t)} {v['score']:.2f}" for t, v in rank)
        w = d["winners"][s]
        parts.append(f"<div class='verdict'><span class='label'>vs {html.escape(s)}</span> "
                     f"<span class='winner'>{_name(w) if w != 'tie' else 'tie'}</span> <span class='muted'>·</span> {scores}</div>")
    rat = " · ".join(f"{_name(t)} {v:g}" for t, v in d["ratings"].items() if v is not None)
    if rat:
        parts.append(f"<div class='verdict'><span class='label'>Ratings</span> {rat}</div>")
    if d["agreement"]:
        pair, a = max(d["agreement"].items(), key=lambda kv: kv[1]["score"])
        parts.append(f"<div class='verdict'><span class='label'>Most in sync</span> {html.escape(pair)} {a['score']:.2f}</div>")
    if d["rarest"]:
        r = d["rarest"][0]
        parts.append(f"<div class='verdict'><span class='label'>Rarest note</span> “{html.escape(r['note'])}” ({_name(r['taster'])})</div>")
    if d.get("missing"):
        parts.append(f"<div class='verdict'><span class='label'>No notes</span> {', '.join(html.escape(m) for m in d['missing'])}</div>")
    parts.append("</div>")

    main = srcs[0] if srcs and srcs[0] in d["vs"] else next(iter(d["vs"]), None)
    if main:
        parts.append(f"<div class='notes'><div class='col'><h4>{html.escape(main)}</h4><p class='chips'>"
                     + "".join(f"<span class='chip ref'>{html.escape(n)}</span>" for n in d["extracted"].get(main, []))
                     + "</p></div>")
        for t in d["vs"][main]:
            pairs = {p["mine"]: p for p in d["vs"][main][t]["pairs"]}
            chips = []
            for n in d["extracted"].get(t, []):
                p = pairs.get(n)
                if p and p["counted"]:
                    chips.append(f"<span class='chip hit' title='matches “{html.escape(p['theirs'])}” ({p['similarity']:.2f})'>"
                                 f"{html.escape(n)} <small>↔ {html.escape(p['theirs'])}</small></span>")
                else:
                    chips.append(f"<span class='chip'>{html.escape(n)}</span>")
            parts.append(f"<div class='col'><h4>{_name(t)}</h4><p class='chips'>{''.join(chips)}</p></div>")
        parts.append("</div>")
    raw = "".join(f"<p><strong>{html.escape(k)}:</strong> {html.escape(v)}</p>" for k, v in d["raw"].items())
    parts.append(f"<details><summary>What everyone wrote</summary>{raw}</details></article>")
    return "".join(parts)


def _css():
    n = len(SERIES)
    light = "".join(f"--s{i}:{SERIES[i][0]};" for i in range(n)) + "".join(f"--q{k}:{RAMP[k]};" for k in range(7))
    dark = "".join(f"--s{i}:{SERIES[i][1]};" for i in range(n)) + "".join(f"--q{k}:{RAMP[6 - k]};" for k in range(7))
    per_series = "".join(
        f".sw.s{i},svg .sw{i}{{background:var(--s{i});fill:var(--s{i})}} svg .l{i}{{stroke:var(--s{i})}} svg .m{i}{{fill:var(--s{i})}}"
        for i in range(n))
    per_bin = "".join(f"svg .q{k},.rampkey i.q{k}{{fill:var(--q{k});background:var(--q{k})}}" for k in range(7))
    dark_tokens = ("color-scheme:dark;--surface:#1a1a19;--card:#222220;--ink:#f0efec;--ink2:#c3c2b7;--muted:#9a988f;"
                   "--grid:#2f2f2c;--base:#55544f;--line:#34332f;--hitbg:#1f2a38;" + dark)
    return f"""
:root {{ color-scheme:light; --surface:#fcfcfb; --card:#ffffff; --ink:#0b0b0b; --ink2:#52514e; --muted:#77756f;
  --grid:#e7e6e1; --base:#b9b7af; --line:#e2e0da; --hitbg:#eef4fc; {light} }}
@media (prefers-color-scheme: dark) {{ :root:where(:not([data-theme="light"])) {{ {dark_tokens} }} }}
:root[data-theme="dark"] {{ {dark_tokens} }}
* {{ box-sizing:border-box }} body {{ margin:0; background:var(--surface); color:var(--ink);
  font:15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif }}
main {{ max-width:980px; margin:0 auto; padding:24px 16px 64px }}
h1 {{ font-size:26px; margin:0 }} h2 {{ font-size:18px; margin:36px 0 4px }} h3 {{ font-size:16px; margin:0 }}
h4 {{ font-size:13px; margin:0 0 4px; color:var(--ink2) }}
.muted, .lede {{ color:var(--muted) }} .lede {{ margin:4px 0 0 }}
.tiles {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(210px, 1fr)); gap:12px; margin:20px 0 4px }}
.tile {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:12px 16px }}
.tile .k {{ font-size:13px; color:var(--ink2); margin-bottom:4px }} .tile .v {{ font-size:24px; font-weight:650 }}
.tile ol {{ margin:0; padding:0; list-style:none; font-variant-numeric:tabular-nums }}
.tile li {{ display:flex; justify-content:space-between; font-size:15px; padding:1px 0 }} .tile li:first-child {{ font-weight:650; font-size:17px }}
.legend {{ display:flex; flex-wrap:wrap; gap:4px 16px; font-size:13px; color:var(--ink2); margin:4px 0 }}
.sw {{ display:inline-block; width:10px; height:10px; border-radius:3px; margin-right:6px; vertical-align:baseline }}
{per_series} {per_bin}
svg {{ width:100%; height:auto; display:block; overflow:visible }}
svg .grid {{ stroke:var(--grid); stroke-width:1 }} svg .baseline {{ stroke:var(--base); stroke-width:1 }}
svg .tick {{ fill:var(--muted); font-size:11px }} svg .endlabel, svg .rowlabel {{ fill:var(--ink2); font-size:12px }}
svg polyline {{ fill:none; stroke-width:2; stroke-linejoin:round }}
svg circle {{ stroke:var(--surface); stroke-width:2 }}
svg rect.absent {{ fill:none; stroke:var(--line); stroke-dasharray:3 2 }}
svg rect.win {{ fill:none; stroke:var(--ink); stroke-width:2; pointer-events:none }}
svg [data-tip] {{ cursor:default }} svg [data-tip]:hover {{ opacity:.85 }}
svg .hit rect {{ fill:transparent }} svg .hit .guide {{ stroke:var(--base); stroke-width:1; opacity:0 }}
svg .hit:hover .guide, svg .hit:focus .guide {{ opacity:1 }} svg .hit:focus {{ outline:none }}
.rampkey {{ display:flex; align-items:center; gap:2px; font-size:12px; color:var(--muted); margin:6px 0 2px; flex-wrap:wrap }}
.rampkey i {{ display:inline-block; width:18px; height:10px; border-radius:2px }} .rampkey span {{ margin:0 4px }}
.rampkey .wkey {{ margin-left:14px }} .rampkey b {{ display:inline-block; width:14px; height:10px; border:2px solid var(--ink);
  border-radius:2px; vertical-align:-1px; margin-right:4px }} .rampkey b.abs {{ border:1px dashed var(--base) }}
#tip {{ position:fixed; pointer-events:none; background:var(--card); color:var(--ink); border:1px solid var(--line);
  border-radius:8px; padding:6px 10px; font-size:12px; white-space:pre; box-shadow:0 4px 14px rgba(0,0,0,.12); display:none; z-index:9 }}
.chartcard {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:12px 14px 8px; margin:10px 0 }}
.chartcard h3 {{ font-size:14px; color:var(--ink2); font-weight:600; margin-bottom:6px }}
details summary {{ cursor:pointer; color:var(--ink2); font-size:13px }}
.scroll {{ overflow-x:auto }} table {{ border-collapse:collapse; width:100%; font-size:13px; margin:6px 0 }}
th, td {{ border-bottom:1px solid var(--line); padding:4px 8px; text-align:left }} th {{ color:var(--ink2); font-weight:600 }}
td.num {{ text-align:right; font-variant-numeric:tabular-nums }}
table.twins td.bar {{ width:45% }} table.twins td.bar span {{ display:block; height:8px; border-radius:0 4px 4px 0; background:var(--ink2); opacity:.55 }}
article.day {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px 16px; margin:12px 0 }}
.verdicts {{ display:grid; gap:2px; margin:8px 0 10px; font-size:14px }}
.verdict .label {{ display:inline-block; min-width:104px; color:var(--muted); font-size:13px }} .winner {{ font-weight:650 }}
.notes {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(200px, 1fr)); gap:12px }}
.chips {{ margin:0 }} .chip {{ display:inline-block; border:1px solid var(--line); border-radius:12px; padding:1px 9px; margin:2px 3px 2px 0; font-size:13px }}
.chip.ref {{ background:var(--surface) }} .chip.hit {{ background:var(--hitbg); border-color:var(--base) }} .chip small {{ color:var(--muted) }}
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


def build_html(days):
    ts, srcs = tasters(), sources(days)
    n_days = config.NUM_DAYS
    legend = "<div class='legend'>" + "".join(f"<span>{_swatch(i)}{html.escape(t)}</span>" for i, t in enumerate(ts)) + "</div>"
    p = [f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>Coffee Advent {config.YEAR}</title><style>{_css()}</style></head><body><main>",
         f"<h1>Coffee Advent {config.YEAR}</h1>"]
    if not days:
        p.append("<p class='lede'>No days scored yet. Run score_day.py once the day's notes and Onyx's notes are in.</p>")
    else:
        s0 = days[-1]["settings"]
        p.append(f"<p class='lede'>{len(days)} of {n_days} days scored · latest: day {days[-1]['day']} · "
                 f"scoring: {html.escape(s0['rule'])}, notes extracted by {html.escape(s0['extraction_model'])}</p><div class='tiles'>")
        for s in srcs:
            wins, ties = record(days, s)
            items = "".join(f"<li><span>{_name(t)}</span><span>{n}</span></li>" for t, n in ranked(wins))
            p.append(f"<div class='tile'><div class='k'>Days won vs {html.escape(s)}" + (f" ({ties} tied)" if ties else "")
                     + f"</div><ol>{items}</ol></div>")
        pairs = pair_agreement(days)
        if pairs:
            p.append(f"<div class='tile'><div class='k'>Most in sync</div><div class='v'>{html.escape(pairs[0][0])}</div>"
                     f"<div class='muted'>average agreement {pairs[0][1]:.2f}</div></div>")
        p.append("</div>")
        main = srcs[0]
        p.append(f"<h2>Who got closest to {html.escape(main)}, day by day</h2>"
                 f"<div class='chartcard'><h3>Score vs {html.escape(main)} ({RULE_LABELS.get(s0['rule'], s0['rule'])}, out of 1)</h3>{chart_score_heatmap(days, main, n_days)}</div>")
        p.append(f"<h2>The race</h2>{legend}")
        for s in srcs:
            p.append(f"<div class='chartcard'><h3>Cumulative days won vs {html.escape(s)}</h3>{chart_cumulative_wins(days, s, n_days)}</div>")
        if any(v is not None for d in days for v in d["ratings"].values()):
            p.append(f"<h2>How much you liked each coffee</h2>{legend}<div class='chartcard'><h3>Rating out of 10</h3>{chart_ratings(days, n_days)}</div>")
        p.append(taste_twins(days))
        p.append(table_view(days, srcs))
        p.append("<h2>Day by day</h2><p class='muted'>Highlighted notes matched one of the official notes "
                 "(hover for the match and its similarity).</p>")
        p += [day_card(d, srcs) for d in reversed(days)]
    p.append(f"</main><div id='tip' role='tooltip'></div><script>{JS}</script></body></html>")
    return "".join(p)


def rebuild():
    days = load_days()
    if not days and not (config.SEASON_DIR / "days").exists():
        return []
    config.SEASON_DIR.mkdir(parents=True, exist_ok=True)
    md = config.SEASON_DIR / "leaderboard.md"
    page = config.SEASON_DIR / "results.html"
    md.write_text(build_markdown(days))
    page.write_text(build_html(days))
    return [md, page]


if __name__ == "__main__":
    out = rebuild()
    print(standings_line())
    print("Wrote " + ", ".join(str(p) for p in out) if out else "No scored days yet.")
