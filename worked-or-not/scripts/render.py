#!/usr/bin/env python3
"""Render result.json to a self-contained result page (HTML that prints to PDF). Standard library only.

Usage:
  python render.py result.json                                 # writes <title>-result-v1.html, .pdf and .json
  python render.py result.json --no-pdf                        # without the PDF
  python render.py result.json --brand <pack folder or .zip>   # brand-system pack
  python render.py result.json --style style.json              # style given now
  python render.py result.json --look alpine                   # the look of the demo pages, with the company's initials
  python render.py result.json --default-look                  # the user was asked and wants no brand
The version in the file name goes up only when the page or the data changed since the last render.
It refuses to render while result.json has problems (see result.py), such as a target that changed after the lock.
"""
import argparse
import datetime as dt
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import result as R  # noqa: E402
import theme as T  # noqa: E402
import versioning as V  # noqa: E402
import wording as W  # noqa: E402
from pagekit import chips, e, fmt_date, meter, save_pdf, section, text_or_item  # noqa: E402

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
READERS = {"team": "The team", "leadership": "Leadership team", "board": "Board and leadership team", "company": "Whole company"}
LOOK = {"do-more": "v-build", "keep": "v-build-smaller", "fix": "v-build-smaller", "stop": "v-dont-build", "measure-first": "v-research"}
SUB = {"do-more": "Give it to more people", "keep": "As it is, no extra work", "fix": "One thing, then check again",
       "stop": "Switch it off, and say why", "measure-first": "Collect what is missing, then decide"}
CLEAR = ("reached", "not-hit")
AGREED = {"nothing": "What we agreed before opening the data", "part": "How we checked", "all": "How we checked"}
SEEN = {"nothing": "Nobody had seen the results.", "part": "The team already knew some of the results.", "all": "The team already knew the results."}
FOOT = {"nothing": "before anyone had seen the results", "part": "when the team knew some of the results", "all": "when the team already knew the results"}
CHOSEN = {"random": "By chance", "volunteered": "They volunteered", "convenience": "They were easy to start with",
          "bad-numbers": "Their numbers were bad", "unknown": "Nobody knows"}
WHEN = {"before-launch": "Before the launch", "before-data": "After the launch, before the data was opened", "after-results": "After the results were known"}
MINUS = "\u2212"


def names(d):
    n = d.get("names") or {}
    alone = d["check"]["design"] == "before-after" and not d["check"].get("launch_group")
    m = R.main_measure(d)
    return n.get("launch") or ((m.get("chart_title") or m["name"]) if alone else "Launch group"), n.get("comparison") or ("Same weeks last year" if d["check"]["design"] == "last-year" else "Comparison group")


def lower(s):
    return s[:1].lower() + s[1:]


def signed(text):
    return text.replace("-", MINUS)


def money(w, x):
    c = w.get("currency") or ""
    s = f"{abs(x):,.0f}"
    return (MINUS if x < 0 else "") + (f"{c}{s}" if len(c) == 1 or not c else f"{s} {c}")


# ---------- promised and delivered ----------

def ticks(a, b, n=5):
    """Round axis marks that cover a to b."""
    if b <= a:
        b = a + 1
    raw = (b - a) / n
    step = 10 ** math.floor(math.log10(raw))
    step = next(s * step for s in (1, 2, 5, 10) if s * step >= raw * 0.999)
    k = math.floor(a / step + 1e-9)
    out = []
    while True:
        out.append(round(k * step, 10))
        if k * step >= b - 1e-9:
            return out
        k += 1


def bar(m):
    """Target, result, likely range and the number before, on one line."""
    r, on_change = m["result"], m.get("on", "level") == "change"
    v, t = r["value"], m.get("target")
    lo, hi = r.get("low"), r.get("high")
    before = 0 if on_change else r.get("before")
    points = [x for x in (v, t, lo, hi, before) if x is not None]
    a, b = min(points), max(points)
    room = 0.12 * (b - a or abs(b) or 1)
    a, b = a - room, b + room
    if min(points) >= 0:
        a = max(a, 0)
    if m["kind"] == "share" and not on_change:
        b = min(b, 100)
    marks = ticks(a, b)
    if m["kind"] == "share" and not on_change:
        marks = [x for x in marks if x <= 100]
    a, b = marks[0], marks[-1]
    x = lambda q: 100 * (q - a) / (b - a)  # noqa: E731
    out = ""
    if t is not None:
        left, width = (0, x(t)) if m["better"] == "lower" else (x(t), 100 - x(t))
        out += f'<i class="tk-good" style="left:{left:.1f}%;width:{width:.1f}%"></i><i class="tk-t" style="left:{x(t):.1f}%"></i>'
    if lo is not None:
        out += f'<i class="tk-rng" style="left:{x(lo):.1f}%;width:{x(hi) - x(lo):.1f}%"></i>'
    if before is not None:
        out += f'<i class="tk-was" style="left:{x(before):.1f}%"></i>'
    out += f'<i class="tk-dot" style="left:{x(v):.1f}%"></i>'
    axis = "".join(f'<span style="left:{x(q):.1f}%">{e(signed(axis_label(m, q)))}</span>' for q in marks)
    label = signed(R.result_line(m))
    return f'<div class="tk" role="img" aria-label="{e(label)}"><div class="tk-bar">{out}</div><div class="tk-ax">{axis}</div></div>'


def bare(m):
    """The measure without a unit that is a word: an axis or a table says "4,086", not "4,086 orders"."""
    return dict(m, on="level", unit="" if len(m.get("unit") or "") > 3 else m.get("unit"))


def axis_label(m, x):
    if m.get("on", "level") == "level":
        m = bare(m)
    if m["kind"] == "share" and m.get("on", "level") == "change":
        return R.num(x, 0 if x == int(x) else 1)
    return R.show(dict(m, decimals=0 if x == int(x) else max(1, R.decimals(m))), x)


def from_to(m):
    """"From 4,086 to 5,066 a week." for a total."""
    r, lv = m["result"], lambda x: R.show(m, x, change=False)
    return f"From {R.show(bare(m), r['before'])} to {lv(launch_level(m))} a {m.get('per') or r['period']}."


def promise_text(m):
    if m.get("promise"):
        return m["promise"]
    if m.get("target") is None:
        return "nobody set a number"
    return f"{'at most' if m['better'] == 'lower' else 'at least'} {R.show(m, m['target'])}"


def tracks(d, idx):
    out = ""
    for m in R.dicts(d["measures"]):
        r = m["result"]
        limit = m["role"] == "limit"
        state = "ok" if r["answer"] in CLEAR else "bad" if r["answer"] in ("missed", "hit") else "close"
        value = signed(R.show(m, r["value"])) if r.get("value") is not None else "No result"
        head = (f'<div class="pd-h"><div><h3>{e(m["name"])}</h3><p class="pd-ask">{"Agreed" if limit else "Promised"}: {e(promise_text(m))}</p></div>'
                f'<div class="pd-r"><b>{e(value)}</b><span class="pill st-{state}">{e(R.LABEL[r["answer"]])}</span></div></div>')
        bits = []
        if r.get("low") is not None:
            was = f"Before: {R.show(m, r['before'], change=False)}. " if r.get("before") is not None and m.get("on", "level") == "level" else ""
            span = R.range_words(m)
            bits.append(f"<b>{e(signed(was + span[0].upper() + span[1:]))}.</b>")
        elif r.get("full_count") and r.get("before") is not None:
            bits.append(f"<b>{e(from_to(m))}</b> This is a full count, so it has no range.")
        good, bad = ("above", "below") if m["better"] == "higher" else ("below", "above")
        part = "With the missing weeks it could end up" if "missing" in r else "Part of its likely range is"
        auto = r.get("answer_why") or {"reached-close": f"The result is {good} the target. {part} {bad} it.",
                                       "missed-close": f"The result is {bad} the target. {part} {good} it.",
                                       "not-hit": f"The whole likely range is {good} the limit." if r.get("low") is not None else ""}.get(r["answer"], "")
        bits += [e(x) for x in (auto, m.get("note")) if x]
        out += (f'<div class="pd">{head}{bar(m) if r.get("value") is not None else ""}'
                f'<p class="pd-note">{" ".join(bits)}{" " + chips(m["evidence"], idx) if m.get("evidence") else ""}</p></div>')
    shown = [m["result"] for m in R.dicts(d["measures"])]
    key = "".join(f'<span><i class="{c}"></i>{t}</span>' for c, t, there in
                  (("k-dot", "Result", True), ("k-rng", "Likely range", any(r.get("low") is not None for r in shown)),
                   ("k-was", "Before launch", any(r.get("before") is not None for r in shown)), ("k-good", "Where it should be", True)) if there)
    return section("Promised and delivered", f'<div class="tk-key">{key}</div>{out}', "promise")


# ---------- the comparison ----------

def points_of(m, rows, base):
    """[(date, value or None)] for the chart. Totals of groups of different size are shown against their own average before."""
    out = []
    for row in rows:
        x = None if row[1] is None else 100 * row[1] / row[2] if m["kind"] == "share" else row[1]
        out.append((dt.date.fromisoformat(row[0]), x if x is None or not base else 100 * x / base))
    return out


def chart(d, m, W, H, small=False):
    series, launch = (d.get("series") or {}).get(m["id"]) or {}, dt.date.fromisoformat(d["check"]["launch"])
    lines, indexed = [], m["kind"] == "total" and "comparison" in series
    for side, cls in (("comparison", "b"), ("launch", "a")):
        if side in series:
            early = [r[1] for r in series[side] if r[1] is not None and dt.date.fromisoformat(r[0]) < launch]
            lines.append((side, cls, points_of(m, series[side], sum(early) / len(early) if indexed and early else None)))
    values = [v for *_, pts in lines for _, v in pts if v is not None]
    if len(values) < 4:
        return ""
    lo, hi = min(values), max(values)
    pad = 0.08 * (hi - lo or 1)
    marks = ticks(max(0, lo - pad) if lo >= 0 else lo - pad, hi + pad, 4)
    days = sorted({x for *_, pts in lines for x, _ in pts})
    left, right, top, bottom = 46, (14 if small else 136), (28 if small else 32), 30
    span = max(1, (days[-1] - days[0]).days)
    X = lambda q: left + (W - left - right) * (q - days[0]).days / span  # noqa: E731
    Y = lambda v: top + (H - top - bottom) * (1 - (v - marks[0]) / (marks[-1] - marks[0]))  # noqa: E731
    unit = (lambda v: R.num(v, 0)) if indexed else (lambda v: axis_label(dict(m, on="level"), v))
    out = [f'<svg class="ch {"ch-s" if small else "ch-w"}" viewBox="0 0 {W} {H}" role="img" aria-label="{e(m["name"])} per {m["result"]["period"]}">']
    for v in marks:
        out.append(f'<line class="gr" x1="{left}" x2="{W - right}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/><text x="{left - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{e(unit(v))}</text>')
    step = 7 if m["result"]["period"] == "week" else 30
    if days[0] < launch <= days[-1]:
        lx = X(launch) - (X(days[0] + dt.timedelta(days=step)) - X(days[0])) / 2
        flip = lx > W - right - 130
        out.append(f'<line class="la" x1="{lx:.1f}" x2="{lx:.1f}" y1="{top - 6}" y2="{H - bottom}"/>'
                   f'<text class="lt" x="{lx + (-7 if flip else 7):.1f}" y="{top - 12}" text-anchor="{"end" if flip else "start"}">Launch, {launch.day} {launch.strftime("%B")}</text>')
    every = max(1, math.ceil(len(days) / (4 if small else 7)))
    for i in range(0, len(days), every):
        q = days[i]
        out.append(f'<text x="{X(q):.1f}" y="{H - 8}" text-anchor="{"start" if i == 0 else "middle"}">{q.day} {q.strftime("%b")}</text>')
    ends = []
    for side, cls, pts in lines:
        runs, run = [], []
        for x, v in pts:
            if v is None or (run and (x - run[-1][0]).days > 1.6 * step):
                runs.append(run)
                run = []
            if v is not None:
                run.append((x, v))
        for run in runs + [run]:
            if run:
                out.append(f'<polyline class="ln {cls}" points="{" ".join(f"{X(x):.1f},{Y(v):.1f}" for x, v in run)}"/>')
        for part in ([p for p in pts if p[0] < launch and p[1] is not None], [p for p in pts if p[0] >= launch and p[1] is not None]):
            if part:
                avg = sum(v for _, v in part) / len(part)
                out.append(f'<line class="av {cls}" x1="{X(part[0][0]):.1f}" x2="{X(part[-1][0]):.1f}" y1="{Y(avg):.1f}" y2="{Y(avg):.1f}"/>')
        who = names(d)[side == "comparison"]
        for x, v in pts:
            if v is not None:
                shown = f"{v:.0f}" if indexed else R.show(dict(m, on="level"), v)
                out.append(f'<circle class="pt {cls}" cx="{X(x):.1f}" cy="{Y(v):.1f}" r="9"><title>{m["result"]["period"].capitalize()} of {x.day} {x.strftime("%b")}, {e(lower(who))}: {e(shown)}</title></circle>')
        last = next(((x, v) for x, v in reversed(pts) if v is not None), None)
        if last:
            ends.append([Y(last[1]), cls, who, X(last[0])])
    if not small and len(lines) > 1:
        ends.sort()
        at = [y for y, *_ in ends]
        if at[1] - at[0] < 16:
            mid = (at[0] + at[1]) / 2
            at = [mid - 8, mid + 8]
        for (y, cls, who, x), ty in zip(ends, at):
            word = who if len(who) <= 18 else ("Launch group" if cls == "a" else "Comparison")
            out.append(f'<circle class="end {cls}" cx="{x:.1f}" cy="{y:.1f}" r="4"/><text class="nm" x="{x + 12:.1f}" y="{ty + 4:.1f}">{e(word)}</text>')
    return "".join(out) + "</svg>"


def change_text(m, a, b):
    """The change from before to after: points for shares, percent for totals, units for averages."""
    if a is None or b is None:
        return "not known"
    x = 100 * (b / a - 1) if m["kind"] == "total" and a else b - a
    return ("+" if x > 0 else "") + signed(R.show(m, x, change=True))


def launch_level(m):
    r = m["result"]
    if m.get("on", "level") == "level":
        return r.get("value")
    return r["before"] + r["value"] if m["kind"] == "share" and r.get("before") is not None else r.get("level")


def cause_section(d, m, idx):
    r, (ours, theirs) = m["result"], names(d)
    g, comp, own = R.gain(m), r.get("comparison"), d.get("names")
    body = '<div class="keep">'
    if g:
        word = "better" if g[0] >= 0 else "worse"
        v, lo, hi = g if g[0] >= 0 else tuple(-x for x in (g[0], g[2], g[1]))
        show = lambda x: signed(R.show(m, x, change=True))  # noqa: E731
        body += (f'<p class="lead">{e(ours if own else "The launch group")} did {e(show(v))} {word} than {e(lower(theirs) if own else "the " + lower(theirs))}. '
                 f'The true effect is likely between {e(show(lo))} and {e(show(hi))}.</p>')
        if r["cause"] not in ("yes", "likely"):
            body += f'<p>{e(" ".join(r["cause_why"]))}</p>'
    else:
        body += f'<p class="lead">{e(" ".join(r["cause_why"]))}</p>'
    wide = chart(d, m, 840, 290)
    if wide:
        total = m["kind"] == "total" and comp
        cap = f'{e(m.get("chart_title") or m["name"])} per {r["period"]}' + (" (average before launch = 100)" if total else "")
        key = f'<span><i class="key a"></i>{e(ours)}</span>' + (f'<span><i class="key b"></i>{e(theirs)}</span>' if comp else "") + '<span><i class="key d"></i>Average for the period</span>'
        body += f'<figure><figcaption>{cap}<span class="lg">{key}</span></figcaption>{wide}{chart(d, m, 360, 250, True)}</figure>'
    body += "</div>"
    if comp:
        lv = lambda x: "not known" if x is None else R.show(m, x, change=False)  # noqa: E731
        weeks = lambda n: f"{n} {r['period']}{'s' if n != 1 else ''}"  # noqa: E731
        rows = [("a", ours, r.get("before"), launch_level(m)), ("b", theirs, comp["before"], comp["after"])]
        table = "".join(f'<tr><th scope="row"><i class="key {k}"></i>{e(n)}</th><td>{e(lv(a))}</td><td>{e(lv(b))}</td><td>{e(change_text(m, a, b))}</td></tr>' for k, n, a, b in rows)
        if g:
            what = "Probably from our change" if r["cause"] in ("yes", "likely") else "Difference between the groups"
            x = r["effect"]["value"]
            table += f'<tr class="tot"><th scope="row">{what}</th><td></td><td></td><td>{"+" if x > 0 else ""}{e(signed(R.show(m, x, change=True)))}</td></tr>'
        body += (f'<div class="tablewrap"><table class="cmp"><thead><tr><th scope="col">{e(m.get("chart_title") or "Group")}</th><th scope="col">{weeks(r["weeks"][0])} before</th>'
                 f'<th scope="col">{weeks(r["weeks"][1])} after</th><th scope="col">Change</th></tr></thead><tbody>{table}</tbody></table></div>')
    if d.get("causes"):
        word = {"yes": "Yes", "no": "No", "unknown": "Not known"}
        rows = "".join(f'<tr><th scope="row">{e(c["cause"])}</th><td>{word[c["found"]]}</td><td>{e(c["meaning"])}</td></tr>' for c in d["causes"])
        body += ('<h3>Other causes we checked</h3><div class="tablewrap"><table class="causes"><thead><tr><th scope="col">Possible cause</th><th scope="col">Found?</th>'
                 f'<th scope="col">What it means</th></tr></thead><tbody>{rows}</tbody></table></div>')
    ids = d.get("cause_evidence")
    if ids:
        body += f'<p class="cite"><span>Evidence</span> {chips(ids, idx)}</p>'
    return section("Did our change cause it?", body, "cause")


# ---------- next, value, open questions ----------

def next_section(d):
    n = d["next"]
    items = [(s["title"], f"<p>{e(s['text'])}</p>", " by ".join(x for x in (s.get("who"), fmt_date(s["by"]) if s.get("by") else "") if x) if s.get("who")
              else f"By {fmt_date(s['by'])}" if s.get("by") else "") for s in n.get("steps") or []]
    if n.get("then"):
        two = "".join(f'<div><p class="st-if">{e(x["if"])}</p><p>{bold_start(x["do"])}</p></div>' for x in n["then"])
        ask = "" if n.get("limits_agreed_by") else '<p class="st-m">These limits are a proposal. Nobody has agreed to them yet.</p>'
        items.append(("Then decide", f'<div class="st-two{" st-three" if len(n["then"]) > 2 else ""}">{two}</div>{ask}', ""))
    if not items and not n.get("why_different"):
        return ""
    rows = "".join(f'<li><span class="st-n">{i}</span><h3>{e(t)}</h3><div>{b}{f"<p class=st-m>{e(w)}</p>" if w else ""}</div></li>' for i, (t, b, w) in enumerate(items, 1))
    note = ""
    call, _ = R.suggest(d)
    if n.get("why_different") and call != n["call"]:
        note = f'<p class="lead">The numbers alone point to {e(R.CALL[call])}. We chose {e(R.CALL[n["call"]])}: {e(lower(n["why_different"]))}</p>'
    return section("What to do next", note + (f'<ol class="steps">{rows}</ol>' if rows else ""), "next")


def bold_start(text):
    """"Keep: leave it as it is" with the call in bold."""
    head, sep, rest = text.partition(":")
    return f"<strong>{e(head)}:</strong>{e(rest)}" if sep and head in R.CALL.values() else e(text)


def worth_section(d, v, idx):
    w = d.get("worth") or {}
    if not v["rows"]:
        return ""
    unit, units = w["unit"], w.get("units") or w["unit"] + "s"
    m = next((x for x in d["measures"] if x["id"] == w.get("measure")), None) or R.main_measure(d)
    fewer = "Fewer" if m["better"] == "lower" else "More"
    per = any("per_week" in r for r in v["rows"])
    span = lambda f, xs: f'{e(f(xs[0]))}<span class="sub">{e(f(xs[1]))} to {e(f(xs[2]))}</span>'  # noqa: E731
    count, cash = (lambda x: signed(f"{x:,.0f}")), (lambda x: money(w, x))
    rows = ""
    for r in v["rows"]:
        note = ", ".join(x for x in (r["note"], f"{r['weeks']} weeks of work" if r.get("weeks") else "") if x)
        rows += (f'<tr><td class="mname"><b>{e(r["name"])}</b><span class="sub">{e(note)}</span></td><td data-label="{fewer} {e(units)} a year">{span(count, r["units"])}</td>'
                 f'<td class="big" data-label="Worth a year">{span(cash, r["value"])}</td>'
                 + (f'<td data-label="Per week of work">{span(cash, r["per_week"]) if "per_week" in r else "not known"}</td>' if per else "") + "</tr>")
    who = f" The gain goes to {w['who_gains']}." if w.get("who_gains") else ""
    how = []
    if per:
        cost = w.get("team_week_cost")
        how.append(f"a week of the team's work costs about {money(w, cost)}. Where the last column is lower, the first year doesn't pay the work back." if cost
                   else "if a week of the team's work costs more than the last column, the first year doesn't pay it back.")
    how.append(w.get("note") or f"The yearly numbers assume the same effect all year. The ranges don't cover doubts about the value of one {unit}.")
    text = " ".join(how)
    body = (f'<p class="lead">{e(w["lead"])}</p>' if w.get("lead") else "")
    if v["answer"] == w.get("view"):
        who += f" \"{R.WORTH[v['answer']]}\" is the view of {w['view_by']}."
    body += f'<p>One {e(unit)} is worth about {e(money(w, w["unit_value"]))}, according to {e(w["said_by"])}.{e(who)}</p>'
    body += (f'<div class="tablewrap"><table class="metrics worth"><thead><tr><th scope="col">Where it runs</th><th scope="col">{fewer} {e(units)} a year</th><th scope="col">Worth a year</th>'
             + ('<th scope="col">Per week of work</th>' if per else "") + f'</tr></thead><tbody>{rows}</tbody></table></div><p class="kicker wn"><b>How to read it:</b> {e(text[0].lower() + text[1:] if per else text)}</p>')
    if w.get("evidence"):
        body += f'<p class="cite"><span>Evidence</span> {chips(w["evidence"], idx)}</p>'
    return section("Was it worth it?", body, "worth")


def gaps_section(d):
    items = "".join(f'<li>{e(t)}{f" <span class=who>({e(w)})</span>" if w else ""}</li>' for t, w in R.all_gaps(d))
    return section("What we don't know yet", f'<ul class="plain">{items}</ul>', "gaps") if items else ""


# ---------- appendix ----------

def span_text(a, b):
    return f"{fmt_date(a)} to {fmt_date(b)}"


def lock_section(d):
    c, k = d["check"], d["check"]["locked"]
    rows = [("Launch", fmt_date(c["launch"]))]
    if c.get("before"):
        rows.append(("Before", span_text(*c["before"])))
    rows.append(("After", span_text(*c["after"])))
    design = {"random": "A group picked by chance that didn't get the change", "comparison": "A similar group that didn't get the change",
              "last-year": "The same weeks one year earlier", "before-after": "Nothing: only before and after", "users": "Nothing usable: people who use it against people who don't"}
    rows.append(("Compared with", c.get("compared_with") or design[c["design"]]))
    if c.get("chosen"):
        rows.append(("How the launch group was picked", c.get("chosen_why") or CHOSEN[c["chosen"]]))
    sets = {m["target_set"] for m in R.targets(d) if m.get("target_set")}
    if len(sets) == 1:
        rows.append(("When the targets were set", WHEN[sets.pop()]))
    elif sets:
        rows += [(f"Target for {lower(m['name'])}", WHEN[m["target_set"]]) for m in R.targets(d) if m.get("target_set")]
    changes = c.get("definition_changes")
    if changes == "unknown":
        rows.append(("Change in how it is counted", "Nobody knows"))
    for x in R.dicts(changes if isinstance(changes, list) else []):
        where = {"both": "both groups", "launch": "only the launch group", "comparison": "only the comparison group"}[x["affects"]]
        rows.append(("Change in how it is counted", f"{x.get('what', 'Yes')}{', since ' + fmt_date(x['when']) if x.get('when') else ''}. It affects {where}."))
    rows += [(x["label"], x["text"]) for x in R.dicts(c.get("agreed"))]
    rows += [(f"Changed on {fmt_date(x['on'])}", f"{x['why'].rstrip('.')}.{' This was after the results were known.' if x.get('after_results') and not x.get('words_only') else ''}") for x in R.dicts(c.get("changes"))]
    left = [h for t in R.dicts(c.get("data")) for h in t.get("left_out") or []]
    if left:
        rows.append(("Left out of the data", f"{len(left)} column{'s' if len(left) > 1 else ''} about single people or with free text"))
    body = "".join(f"<div><dt>{e(a)}</dt><dd>{e(b)}</dd></div>" for a, b in rows)
    return section(AGREED[k["seen"]], f'<dl class="list">{body}</dl>', "agreed", f"Locked on {fmt_date(k['on'])}. {SEEN[k['seen']]}")


def evidence_section(d):
    rows = ""
    for ev in R.dicts(d.get("evidence")):
        src = e(ev["source"])
        if str(ev.get("url") or "").startswith(("https://", "http://")):
            src = f'<a href="{e(ev["url"])}">{src}</a>'
        rows += (f'<tr id="ev-{e(ev["id"])}"><td class="eid">{e(ev["id"])}</td><td>{e(ev["claim"])}</td><td class="src">{src}</td><td class="str">{meter(ev["strength"])}</td></tr>')
    body = ""
    if rows:
        body += ('<div class="tablewrap"><table class="evidence"><thead><tr><th scope="col">#</th><th scope="col">What we know</th><th scope="col">Source</th>'
                 f'<th scope="col">Strength</th></tr></thead><tbody>{rows}</tbody></table></div>')
    if d.get("assumptions"):
        body += "<h3>Assumptions</h3><ul class='plain'>" + "".join(
            f"<li>{e(text_or_item(a)[0])}{' <span class=who>(' + e(a['by']) + ')</span>' if isinstance(a, dict) and a.get('by') else ''}</li>" for a in d["assumptions"]) + "</ul>"
    return section("Evidence", body, "evidence", "Strength: assumption (no source), opinion, anecdote (a few cases), data (measured at scale), "
                   "tested (compared with a group without the change).") if body else ""


def weekly_section(d, m):
    series = (d.get("series") or {}).get(m["id"]) or {}
    sides = [s for s in ("launch", "comparison") if s in series]
    if not sides:
        return ""

    def cell(row):
        if row is None:
            return "no data"
        if row[1] is None:
            return "fewer than 10 cases"
        return f"{R.num(row[1], 2)} of {R.num(row[2], 2)}" if m["kind"] == "share" else R.show(bare(m), row[1])
    by = {s: {r[0]: r for r in series[s]} for s in sides}
    days = sorted({x for s in sides for x in by[s]})
    launch, period = d["check"]["launch"], m["result"]["period"]
    head = "".join(f'<th scope="col">{e(names(d)[s == "comparison"])}</th>' for s in sides)
    tables = ""
    for title, part in (("Before the launch", [x for x in days if x < launch]), ("After the launch", [x for x in days if x >= launch])):
        rows = "".join(f"<tr><td>{fmt_date(x).rsplit(' ', 1)[0]}</td>" + "".join(f"<td>{e(cell(by[s].get(x)))}</td>" for s in sides) + "</tr>" for x in part)
        if rows:
            tables += (f'<div><h3>{title}</h3><table class="weeks"><thead><tr><th scope="col">{period.capitalize()} of</th>{head}</tr></thead>'
                       f"<tbody>{rows}</tbody></table></div>")
    return section(f"{period.capitalize()}ly numbers", f'<div class="wk">{tables}</div>', "weekly",
                   f"{m.get('chart_title') or m['name']}. Totals only, no data about single people.")


# ---------- the page ----------

def tiles(d, m, v):
    r = m["result"]
    count = R.targets(d)
    if r.get("value") is None:
        first = r["answer_why"]
    elif m.get("target") is None:
        first = f"{R.show(m, r['value'])}. {r['answer_why']}"
    else:
        first = f"{R.show(m, r['value'])} against a target of {'at most' if m['better'] == 'lower' else 'at least'} {R.show(m, m['target'])}."
        if r["answer"] in ("too-early", "cant-tell", "no-target"):
            first += f" {r['answer_why']}"
        elif r.get("low") is not None:
            span = R.range_words(m)
            first += f" {span[0].upper() + span[1:]}." if "missing" in r else f" Likely range: {R.show(m, r['low'])} to {R.show(m, r['high'])}."
        elif r.get("full_count") and m.get("on") == "change":
            first += f" {from_to(m)}"
    if len(count) > 1:
        good = sum(x["result"]["answer"] in ("reached", "reached-close") for x in count)
        first += f" {good} of {len(count)} targets reached."
    comp = r.get("comparison")
    if r["cause"] in ("yes", "likely", "possible") and comp and r.get("before") is not None and comp["before"] is not None:
        second = f"{names(d)[0]}: {change_text(m, r['before'], launch_level(m))}. {names(d)[1]}: {change_text(m, comp['before'], comp['after'])}."
        if r["cause"] == "possible":
            second += " " + r["cause_why"][0]
    else:
        second = " ".join(r["cause_why"][:1])
    w = d.get("worth") or {}
    if v["rows"]:
        a = v["rows"][0]
        head = f"{money(w, a['value'][0])} a year" if v["answer"] == "value" else R.WORTH[v["answer"]]
        third = f"{a['name']}: about {money(w, a['value'][0])} a year, between {money(w, a['value'][1])} and {money(w, a['value'][2])}" + (f", for {a['weeks']} weeks of work." if a.get("weeks") else ".")
    else:
        head, third = R.WORTH["unknown"], v["why"]
    cells = (("promise", "Did it reach the target?", R.LABEL[r["answer"]], first), ("cause", "Did our change cause it?", R.CAUSE[r["cause"]], second),
             ("worth" if v["rows"] else "gaps", "Was it worth it?", head, third))
    return '<div class="answers">' + "".join(
        f'<a class="ans" href="#{i}"><span class="ans-q">{q}</span><b>{e(h)}</b><span>{e(signed(t))}</span></a>' for i, q, h, t in cells) + "</div>"


def short(key):
    return ' class="short"' if key in ("Status", "Date", "Version", "Level") else ""


def two_rows(note):
    """The footer note split near the middle at a sentence end, to balance the two-row credit."""
    ends = [m.start() for m in re.finditer(r"(?<=[.!?])\s+", note)]
    if not ends:
        return e(note)
    i = min(ends, key=lambda x: abs(x - len(note) / 2))
    return f"{e(note[:i])} <br>{e(note[i:].strip())}"


SCRIPT = """<script>
// Inside another page, such as an artifact in the Claude app, the print dialog is blocked: don't show a button that does nothing.
if (window.self !== window.top) document.documentElement.classList.add("framed");
</script>"""


def grid_class(*cards):
    """Side by side in the PDF, unless a card is so long that it would not fit on one page."""
    longest = max((len(re.sub(r"<[^>]+>", "", c)) for c in cards), default=0)
    return "grid2 stack" if longest > 1500 else "grid2"


def render(d, theme, version=None, verdict_colours=None):
    """verdict_colours: "semantic" keeps green, amber and red for the call and the evidence on a branded page."""
    idx, m, v = R.evidence_index(d), R.main_measure(d), R.worth(d)
    n = d["next"]
    doc = [("Company", None if theme.get("company") else d.get("company")), ("Launch", d["title"]), ("Level", d.get("level")), ("Status", d.get("status", "draft").capitalize()),
           ("Date", fmt_date(d["date"])), ("Version", version), ("For", READERS[d.get("readers", "leadership")])]
    docline = "".join(f"<div{short(k)}><dt>{k}</dt><dd>{e(x)}</dd></div>" for k, x in doc if x)
    decision = (d.get("decision") or {}).get("date")
    again = fmt_date(d["check_again"]) if d.get("check_again") else "No date yet" if n["call"] != "stop" else None
    people = [("Decider", d.get("decider")), ("Prepared by", d.get("prepared_by")), ("Decision checked", fmt_date(decision) if decision else None),
              ("Check again", again)]
    people = "".join(f"<div><dt>{k}</dt><dd>{e(x)}</dd></div>" for k, x in people if x)
    reasons = ""
    for r in d.get("reasons") or []:
        text, ev = text_or_item(r)
        reasons += f"<li><span>{e(text)}</span> {chips(ev, idx) if ev else ''}</li>"
    flips = "".join(f'<li><strong>{e(f["fact"])}</strong><span class="flip-to">Next step becomes: {e(f["would_change"])}</span></li>' for f in R.dicts(d.get("flip_facts")))
    cards = f'<div class="card"><h2 class="label">Why {e(lower(R.CALL[n["call"]]))}</h2><ol class="reasons">{reasons}</ol></div>' if reasons else ""
    cards += f'<div class="card flip"><h2 class="label">What would change this</h2><ul>{flips}</ul></div>' if flips else ""
    warns = "".join(f'<div class="warn" role="note"><b>{"First version" if w.startswith("This is a first version") else "Keep in mind"}</b><p>{e(w)}</p></div>' for w in R.auto_warnings(d))
    top = f"""
<header class="top">
  <div class="brandline">{T.brand_mark(theme)}{'<p class="madeup">Example page: all numbers are made up</p>' if d.get("made_up") else ""}<button type="button" class="pdf-btn" onclick="window.print()" title="Opens the print dialog: choose Save as PDF">Save as PDF</button></div>
  <dl class="docline">{docline}</dl>
  <h1>{e(d["question"])}</h1>
</header>
<div class="verdict {LOOK[n["call"]]}{' in-brand' if theme.get('brand') else ''}">
  <div class="v-badge"><span class="v-label">{e(R.CALL[n["call"]])}</span><span class="v-sub">{e(n.get("sub") or SUB[n["call"]])}</span></div>
  <div class="v-body"><p class="v-summary">{e(d["summary"])}</p><div class="v-foot"><dl class="people">{people}</dl></div></div>
</div>
{tiles(d, m, v)}
{warns}
{f'<div class="{grid_class(reasons, flips)}{"" if reasons and flips else " one"}">{cards}</div>' if cards else ""}"""
    appendix = "".join((lock_section(d), evidence_section(d), weekly_section(d, m)))
    body = "".join((top, tracks(d, idx), cause_section(d, m, idx), next_section(d), worth_section(d, v, idx), gaps_section(d),
                    f'<div class="part part-appendix"><p class="part-h">Appendix</p>{appendix}</div>'))
    body_class = f' class="brand{"" if verdict_colours == "semantic" else " own-marks"}"' if theme.get("brand") else ""
    lock, ranges = d["check"]["locked"], any(x["result"].get(k) is not None for x in d["measures"] for k in ("low", "effect") if k != "low" or "missing" not in x["result"])
    note = d.get("footnote") or (f"The check was locked on {fmt_date(lock['on'])}, {FOOT[lock['seen']]}. "
                                 + ("A range shows how far a result can move by chance alone." if ranges else "A number after a launch doesn't say what caused it."))
    css = ""
    for name in ("page.css", "result.css"):
        with open(os.path.join(ASSETS, name), encoding="utf-8") as fh:
            css += fh.read() + "\n"
    # the default look has no brand shades: a pale and a middle one, made from its own colours
    shades = {"tint": "color-mix(in srgb, var(--accent) 14%, var(--bg))", "shade": "color-mix(in srgb, var(--primary) 62%, var(--bg))", "on-shade": "var(--bg)"}
    vars_css = ":root{" + "".join(f"--{k}:{x};" for k, x in dict(shades, **theme["vars"]).items()) + "}"
    links = ""
    if theme.get("font_links"):
        links = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
                 + "".join(f'<link rel="stylesheet" href="{e(x)}">\n' for x in theme["font_links"]))
    return f"""<!DOCTYPE html>
<html lang="{e(d.get('lang', 'en'))}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="worked-or-not">
<meta name="description" content="{e(R.CALL[n['call']])}: {e(d['summary'])}">
<title>{e(d['title'])}: did it work?</title>
{links}<style>{T.font_faces(theme)}
{vars_css}
{css}</style>
</head>
<body{body_class}>
<main class="page">
{body}
<footer><p>{two_rows(note)}</p><p class="made">Made with worked-or-not<br>by Damjan Gataric</p></footer>
</main>
{SCRIPT}
</body>
</html>
"""


# ---------- lines for the chat ----------

def brand_offer(folder=None):
    """What to ask about the look when nobody has chosen one yet, with the brand packs installed next to this skill."""
    packs = []
    for path in T.find_brand_packs([folder or os.path.dirname(os.path.dirname(ASSETS))]):
        try:
            with open(os.path.join(path, "brand.json"), encoding="utf-8") as fh:
                name = (json.load(fh).get("brand") or {}).get("name")
        except (OSError, ValueError, AttributeError):
            continue
        packs.append(f"{name or os.path.basename(path)} ({path})")
    if len(packs) == 1:
        return (f"one brand pack is installed: {packs[0]}. Render this version again with --brand and that folder before you show it, "
                "unless the launch is from another company (references/brands.md)")
    found = f"Installed brand packs: {'; '.join(packs)}." if packs else \
        "No brand pack found next to this skill: check the skills in this session, or let the user upload one."
    return ("this page is in the default look and nobody has chosen a style. In the message that shows it, ask \"Want another look?\" "
            f"on the same card as the open questions (references/brands.md), and put the answers and the look in one new version. {found} "
            "Offer the Alpine look with their initials too (--look alpine). If they keep the default look, render with --default-look from then on")


def open_note(d):
    """What to offer about the open questions in the message that shows the page, or None when there is nothing to offer."""
    answer = d.get("open_questions")
    if d.get("status") == "final" or answer in ("no", "done"):
        return None
    gaps = [t for t, _ in R.all_gaps(d)]
    if not gaps:
        return None
    listed = "Open questions on the page: " + " / ".join(gaps)
    if len(gaps) == 1:
        return f"one question is still open. Ask it straight away, unless only a test or more time can answer it. {listed}"
    when = ("the user said \"Ask me later\". Offer once more before the page is final, or now if they just came back to it"
            if answer == "later" else "offer this in the message that shows the page")
    return (f"{when}, as a clickable choice: \"Go through what's still open? {len(gaps)} open questions.\" "
            f"Yes, one at a time / Ask me later / No (references/asking.md). {listed}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("result")
    ap.add_argument("-o", "--out", help="a folder for the versioned files, or an exact file name (then without a version)")
    ap.add_argument("--brand", help="a brand-system pack: its folder (brand.json with css/brand.css or tokens.json) or a .zip of it")
    ap.add_argument("--style", help="JSON file with a style given on the spot")
    ap.add_argument("--look", choices=["alpine"], help="alpine: the look of the demo pages, with the company's initials in place of a logo. "
                                                       "The name comes from `company` in the JSON file")
    ap.add_argument("--initials", metavar="XY", help="with --look alpine: other letters than the ones the script picks (up to 3; \"\" for none)")
    ap.add_argument("--default-look", action="store_true", help="the user chose the default look: don't point out the brand question again")
    ap.add_argument("--verdict-colours", choices=["brand", "semantic"],
                    help="labels on a branded page: the brand's own shades (default) or green, amber and red")
    ap.add_argument("--pdf", nargs="?", const="", metavar="FILE",
                    help="where to save the A4 PDF. Versioned pages always get one next to them; with an exact -o file name, only when asked")
    ap.add_argument("--no-pdf", action="store_true", help="leave the PDF out")
    ap.add_argument("--check", action="store_true", help="only check result.json")
    a = ap.parse_args(argv)
    if sum(map(bool, (a.brand, a.style, a.look, a.default_look))) > 1:
        ap.error("choose one look: --brand, --style, --default-look or --look")

    d = R.load(a.result)
    problems = R.check(d)
    if problems:
        print("result.json has problems; fix them before rendering:", file=sys.stderr)
        for p in problems:
            print("-", p, file=sys.stderr)
        return 1
    if a.check:
        print("OK")
        return 0
    style = None
    if a.style:
        with open(a.style, encoding="utf-8") as fh:
            style = json.load(fh)
    th = T.resolve(brand=a.brand, style=style, base_dir=os.path.dirname(os.path.abspath(a.style)) if a.style else ".",
                   look=a.look, company=d.get("company"), letters=a.initials)
    version = None
    if a.out and a.out.endswith(("/", os.sep)):
        os.makedirs(a.out, exist_ok=True)
    if a.out and not os.path.isdir(a.out):
        out = a.out
    else:
        folder = a.out or os.path.dirname(os.path.abspath(a.result))
        stem = f"{V.slug(d['title'])}-result"
        before = V.number(d)
        d[V.KEY] = V.next_version(d, render(d, th, verdict_colours=a.verdict_colours), folder, stem)
        version = V.number(d)
        out = os.path.join(folder, f"{stem}-v{version}.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(render(d, th, version=version, verdict_colours=a.verdict_colours))
    print(f"Wrote {out} (theme: {th['name']})")
    if version:
        saved = os.path.splitext(out)[0] + ".json"
        V.write_json(saved, d)
        print(f"Wrote {saved} (the saved state behind this page)")
        if version == before:
            print(f"  version note: nothing changed since v{version}, so the number stays")
        if not V.is_versioned(a.result):
            V.write_json(a.result, d)   # the working file remembers the number
        elif os.path.abspath(saved) != os.path.abspath(a.result):
            print(f"  version note: {os.path.basename(a.result)} is left as it was; continue in {os.path.basename(saved)}")
    for x in th["notes"]:
        print("  theme note:", x)
    if a.look and not d.get("company"):
        print("  theme note: no company name, so the page has no initials. Ask for the name and save it as `company`")
    for x in R.notes(d):
        print("  number note:" if "%, or points" in x else "  note:", x)
    for x in R.sharing_flags(d):
        print("  sharing note:", x)
    for x in W.report(d):
        print("  writing note:", x)
    if d.get("status") == "rough":
        print("  reply note: in the message that shows this page, give the page and its PDF, the three answers in one sentence each, and the suggested next step")
    if open_note(d):
        print("  open questions note:", open_note(d))
    if not (a.brand or a.style or a.look or a.default_look):
        print("  brand question:", brand_offer())
    if not a.no_pdf and (a.pdf is not None or version):
        pdf = a.pdf or os.path.splitext(out)[0] + ".pdf"
        err = save_pdf(out, pdf)
        print(f"Wrote {pdf}" if not err else f"  pdf note: {err}. Use the downloaded file for that: a preview or an artifact can't print")
    return 0


if __name__ == "__main__":
    sys.exit(main())
