#!/usr/bin/env python3
"""Check result.json, name the answers, work out the value and suggest the next step. Standard library only.

Usage: python result.py result.json
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import measure as M  # noqa: E402

STATUS = ("rough", "draft", "final")
READERS = ("team", "leadership", "board", "company")
LABEL = {"reached": "Reached", "reached-close": "Reached, but close", "missed-close": "Missed, but close", "missed": "Missed",
         "cant-tell": "Can't tell", "too-early": "Too early", "no-target": "No target set",
         "hit": "Limit hit", "not-hit": "Limit not hit", "cant-rule-out": "Can't rule it out"}
CAUSE = {"yes": "Yes", "likely": "Likely", "possible": "Possible", "cant-tell": "Can't tell", "unlikely": "Unlikely"}
CALL = {"do-more": "Do more", "keep": "Keep", "fix": "Fix", "stop": "Stop", "measure-first": "Measure first"}
USUAL_CAUSES = ("season", "how the launch group was chosen", "a change in how it is counted", "another launch or campaign", "a price change or outage")
WORTH = {"yes": "Yes", "no": "No", "not-yet": "Not yet", "unknown": "Not known", "close": "Too close to call"}
WEEKS_A_YEAR = 52
SENSITIVE = (
    (r"[\w.+-]+@[\w-]+\.\w+", "an email address"),
    (r"(?<![\w.,])\+?\d{2,3}[ /-]\d{3}[ /-]?\d{3,4}\b", "a phone number"),
    (r"\b(lay-?offs?|redundan\w+|fired?|underperform\w*|incompeten\w+)\b", "words about people's jobs or performance"),
    (r"\b(confidential|do not share|off the record|between us)\b", "something said in confidence"),
)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def dicts(x):
    return [i for i in x or [] if isinstance(i, dict)]


def evidence_index(d):
    return {ev.get("id"): ev for ev in dicts(d.get("evidence"))}


# ---------- numbers in words ----------

def decimals(m):
    if isinstance(m.get("decimals"), int):
        return m["decimals"]
    return 1 if m.get("kind") == "share" else 0


def num(x, places=0):
    s = f"{x:,.{places}f}"
    s = re.sub(r"\.0+$", "", s) if "." in s else s
    return "0" if s in ("-0", "0") else s


def show(m, x, change=None):
    """A number in the measure's own unit: 9.5%, 6 min, 1,240."""
    if x is None:
        return "not known"
    change = m.get("on", "level") == "change" if change is None else change
    places = decimals(m)
    if m["kind"] == "share" and not change:
        return num(x, places) + "%"
    if m["kind"] == "share":
        return f"{num(x, places)} point{'' if num(abs(x), places) == '1' else 's'}"
    if m["kind"] == "total" and change:
        return num(x, max(places, 0 if abs(x) >= 10 else 1)) + "%"
    unit = m.get("unit") or ""
    return f"{unit}{num(x, places)}" if unit in ("€", "$", "£") else f"{num(x, places)} {unit}".strip()


def result_line(m):
    r = m["result"]
    if r.get("value") is None:
        return "No result."
    target = "" if m.get("target") is None else f", {'limit' if m['role'] == 'limit' else 'target'} {show(m, m['target'])}"
    span = f", {range_words(m)}" if r.get("low") is not None else ""
    was = f", before {show(m, r['before'], change=False)}" if r.get("before") is not None and m.get("on", "level") == "level" else ""
    per = f" a {m.get('per') or r.get('period', 'week')}" if m["kind"] == "total" and m.get("on", "level") == "level" else ""
    return f"{show(m, r['value'])}{per}{span}{target}{was}."


def range_words(m):
    """What the range is about: chance for shares and averages, missing weeks for totals."""
    r = m["result"]
    if "missing" in r:
        n = r["missing"]
        return f"between {show(m, r['low'])} and {show(m, r['high'])} once the {n} missing {r.get('period', 'week')}{'s are' if n != 1 else ' is'} in"
    return f"likely between {show(m, r['low'])} and {show(m, r['high'])}"


def gain_is_gone(m):
    """How many in 100 of the results after the launch make up the gain. None unless the change likely caused more of something."""
    g, r = gain(m), m.get("result") or {}
    if not g or g[0] <= 0 or m["better"] != "higher" or m["kind"] == "average" or r.get("cause") not in ("yes", "likely"):
        return None
    if m["kind"] == "total":
        return 100 * (1 - 1 / (1 + g[0] / 100))
    after = r["value"] if m.get("on", "level") == "level" else (r.get("before") or 0) + r["value"]
    return 100 * g[0] / after if after else None


def gain(m):
    """The effect as an improvement: (value, low, high), where more is better. None when it wasn't worked out."""
    x = (m.get("result") or {}).get("effect")
    if not x:
        return None
    return (-x["value"], -x["high"], -x["low"]) if m["better"] == "lower" else (x["value"], x["low"], x["high"])


def effect_line(m):
    g = gain(m)
    word = "better" if g[0] >= 0 else "worse"
    v, lo, hi = g if g[0] >= 0 else (-g[0], -g[2], -g[1])
    return f"{show(m, v, change=True)} {word} than the comparison, likely between {show(m, lo, change=True)} and {show(m, hi, change=True)}."


def main_measure(d):
    ms = dicts(d.get("measures"))
    main = (d.get("answers") or {}).get("main")
    return next((m for m in ms if m.get("id") == main), None) or next((m for m in ms if m.get("role") == "target"), None)


def targets(d):
    return [m for m in dicts(d.get("measures")) if m.get("role") == "target"]


# ---------- the next step ----------

def suggest(d):
    """(call, why). A rule of thumb from the answers, so the call doesn't depend on who asks for it."""
    a, m = d["answers"], main_measure(d)
    t, c, limits = a["target"], a["cause"], a["limits"]
    if limits == "hit":
        return "stop", "The stop limit that was agreed beforehand is hit."
    if t == "too-early":
        return "measure-first", "It's too early for an answer."
    others = [x for x in targets(d) if x is not m and x["result"]["answer"] in ("missed", "missed-close")]
    if t in ("reached", "reached-close"):
        if c == "unlikely":
            return "fix", "The number is good, but not because of this change. Find out why the change adds nothing, or stop paying for it."
        if c in ("yes", "likely"):
            if limits == "cant-rule-out":
                return "measure-first", "The target is reached, but the stop limit can't be ruled out yet."
            g, promised = gain(m), m["result"].get("promised_gain")
            if g and promised and 0 < g[0] < 0.5 * promised:
                return "keep", "The target is reached, but the change brought less than half of what was promised. The rest came from something else."
            if others:
                return "fix", f"The main target is reached, but {others[0]['name']} isn't."
            if t == "reached-close":
                return "keep", "The result is close to the target. Keep it, and check again before giving it to more people."
            return "do-more", "The target is clearly reached, and the change is the likely reason."
        return "keep", "The number is good, but nobody can say it's because of this change. Keep it, and set up a comparison before spending more."
    if t in ("cant-tell", "no-target"):
        if t == "no-target" and c in ("yes", "likely"):
            return "keep", "The change helped, but nobody agreed how much would be enough. Agree on that before doing more."
        if t == "no-target" and c == "unlikely":
            return "fix", "There was no target, and the change made little or no difference."
        return "measure-first", "The data can't answer the question yet."
    if c == "unlikely":
        return "stop", "The target is missed, and the change made little or no difference."
    if c in ("yes", "likely"):
        return "fix", "The change helps, but not enough."
    return "fix" if t == "missed-close" else "stop", ("The result is just short of the target. Fix one thing, and compare it with a group that doesn't get it."
                                                      if t == "missed-close" else "The target is clearly missed, and nothing shows that the change helps.")


# ---------- what it was worth ----------

def rounded(x, digits=2):
    if not x:
        return 0
    k = digits - 1 - int(math.floor(math.log10(abs(x))))
    return round(x, k)


def yearly(d, scope, m):
    """How many cases, or how much, one year holds in this scope. None when nobody said."""
    if isinstance(scope.get("volume_per_year"), (int, float)):
        return scope["volume_per_year"]
    r = m["result"]
    if r.get("period") == "month":
        per_year = 12 / r["weeks"][1] if r["weeks"][1] else 0
    else:
        per_year = WEEKS_A_YEAR / r["weeks"][1] if r["weeks"][1] else 0
    if m["kind"] == "share":
        n = (r.get("counts") or {}).get("after", [0, 0])[1]
        if scope.get("where") == "both":
            n += ((r.get("comparison") or {}).get("counts") or {}).get("after", [0, 0])[1]
        return n * per_year or None
    if m["kind"] == "total":
        level = r.get("level", r.get("value")) or 0
        if scope.get("where") == "both":
            level += (r.get("comparison") or {}).get("after") or 0
        return level / r.get("scale", 1) * r["weeks"][1] * per_year or None
    return None


def worth(d):
    """The value table, or why there is none: {"answer", "why", "rows": [{name, note, weeks, units, value, per_week}]}."""
    w = d.get("worth") if isinstance(d.get("worth"), dict) else {}
    m = next((x for x in dicts(d.get("measures")) if x.get("id") == w.get("measure")), None) or main_measure(d)
    cause = (m or {}).get("result", {}).get("cause")
    if not w.get("unit_value"):
        return {"answer": "unknown", "why": "Nobody could say yet what one unit is worth.", "rows": []}
    if not w.get("said_by"):
        return {"answer": "unknown", "why": "The value has no source yet: say whose number it is.", "rows": []}
    if cause not in ("yes", "likely"):
        return {"answer": "unknown", "why": "We can't say that the change caused the result, so it has no value to show yet.", "rows": []}
    g, rows = gain(m), []
    for s in dicts(w.get("scopes")) or [{"name": "Where it runs today", "where": "launch"}]:
        volume = yearly(d, s, m)
        if not volume:
            continue
        if m["kind"] == "total":   # the total already holds the gain in the launch group
            units = [volume * (1 - 1 / (1 + x / 100)) if s.get("where", "launch") == "launch" and "volume_per_year" not in s else volume * x / 100 for x in g]
        else:
            units = [volume * x / (100 if m["kind"] == "share" else 1) for x in g]
        row = {"name": s.get("name", ""), "note": s.get("note", ""), "weeks": s.get("weeks"), "units": [rounded(x) for x in units],
               "value": [rounded(x * w["unit_value"]) for x in units]}
        if s.get("weeks"):
            row["per_week"] = [rounded(x * w["unit_value"] / s["weeks"]) for x in units]
        rows.append(row)
    if not rows:
        return {"answer": "unknown", "why": "The yearly volume is missing.", "rows": []}
    first, cost = rows[0], w.get("team_week_cost")
    if cost and first.get("per_week"):
        lo, hi = min(first["per_week"]), max(first["per_week"])
        answer = "yes" if lo > cost else "no" if hi < cost else "close"
        return {"answer": answer, "why": "", "rows": rows}
    return {"answer": w.get("view") or "value", "why": "", "rows": rows}


# ---------- checking the file ----------

def check(d):
    """Problems that stop the page. Texts are checked in notes(), numbers here."""
    out = []
    if not isinstance(d, dict):
        return ["the file has to hold one JSON object"]
    if d.get("kind") != "worked-or-not":
        out.append('kind has to be "worked-or-not"')
    for key in ("title", "question", "date", "summary"):
        if not str(d.get(key) or "").strip():
            out.append(f"{key} is missing")
    if d.get("status", "draft") not in STATUS:
        out.append(f"status is one of {', '.join(STATUS)}")
    if d.get("readers", "leadership") not in READERS:
        out.append(f"readers is one of {', '.join(READERS)}")
    if d.get("open_questions") not in (None, "later", "no", "done"):
        out.append("open_questions is later, no or done")
    if d.get("check_again") and str(d["check_again"]) <= str(d.get("date") or ""):
        out.append("check_again has to be later than the date of the page")
    c = d.get("check") or {}
    if not c.get("locked"):
        return out + ["the check was never locked: run measure.py lock, then measure.py run"]
    if c["locked"].get("fingerprint") != M.fingerprint(d):
        what = ", ".join(M.changed_fields(c["locked"].get("copy") or {}, M.locked_part(d)))
        return out + [f"the check changed after it was locked ({what}): put it back, or lock again with --reason and run again"]
    if not d.get("answers"):
        return out + ["no results yet: run measure.py run with the exports"]
    if d.get("seal") != M.seal(d):
        return out + ["a worked-out number was changed by hand: run measure.py run again"]
    idx = evidence_index(d)
    for i, ev in enumerate(dicts(d.get("evidence"))):
        at = ev.get("id") or f"evidence[{i}]"
        if not re.match(r"^E\d+$", str(ev.get("id"))):
            out.append(f"{at}: evidence ids look like E1")
        for key in ("claim", "source"):
            if not ev.get(key):
                out.append(f"{at}: {key} is missing")
        if ev.get("strength") not in (0, 1, 2, 3, 4):
            out.append(f"{at}: strength is 0 to 4")
        if ev.get("strength") == 4 and d["check"]["design"] not in ("random", "comparison"):
            out.append(f"{at}: strength 4 (tested) needs a group without the change. This is 3 (data) at most")
    ids = [ev.get("id") for ev in dicts(d.get("evidence"))]
    if len(ids) != len(set(ids)):
        out.append("two evidence items have the same id")

    def refs(x, at):
        for i in x or []:
            if i not in idx:
                out.append(f"{at}: evidence {i} doesn't exist")
    for i, r in enumerate(d.get("reasons") or []):
        if isinstance(r, dict):
            refs(r.get("evidence"), f"reasons[{i}]")
    for m in dicts(d.get("measures")):
        refs(m.get("evidence"), m.get("name"))
    n = d.get("next") or {}
    if n.get("call") not in CALL:
        out.append(f"next.call is one of {', '.join(CALL)}")
    else:
        call, why = suggest(d)
        if n["call"] != call and not n.get("why_different"):
            out.append(f"the numbers point to {CALL[call]} ({why[0].lower() + why[1:]}) and next.call says {CALL[n['call']]}: "
                       "use the suggested step, or give the reason in next.why_different. The page shows it")
        if n["call"] == "do-more" and d["answers"]["cause"] not in ("yes", "likely"):
            out.append("Do more needs a change that yes or likely made the difference. Choose Keep or Measure first, and set up a comparison")
    for i, s in enumerate(n.get("steps") or []):
        if not isinstance(s, dict) or not s.get("title") or not s.get("text"):
            out.append(f"next.steps[{i}] needs a title and a text")
    if d.get("status") == "final" and n.get("then") and not n.get("limits_agreed_by"):
        out.append("a final page needs limits somebody agreed to: ask, and save who in next.limits_agreed_by")
    for i, s in enumerate(d.get("causes") or []):
        if not isinstance(s, dict) or not s.get("cause") or s.get("found") not in ("yes", "no", "unknown") or not s.get("meaning"):
            out.append(f"causes[{i}] needs cause, found (yes, no or unknown) and meaning")
        elif s["found"] == "yes" and s.get("affects") not in ("both", "launch", "comparison"):
            out.append(f"causes[{i}]: affects says both, launch or comparison")
    w = d.get("worth") or {}
    if w.get("view") not in (None, "yes", "no", "not-yet"):
        out.append("worth.view is yes, no or not-yet")
    if w.get("view") and not w.get("view_by"):
        out.append("worth.view is someone's opinion: say whose in worth.view_by")
    if w.get("unit_value") is not None and not isinstance(w["unit_value"], (int, float)):
        out.append("worth.unit_value has to be a number")
    if w.get("unit_value") and not w.get("unit"):
        out.append("worth.unit is missing: what one unit is, such as failed delivery")
    if d.get("status", "draft") != "rough":
        if len(d.get("reasons") or []) < 2:
            out.append("a draft needs at least two reasons, or set status to rough")
        if len(d.get("causes") or []) < 5:
            out.append(f"a draft goes through the usual other causes ({', '.join(USUAL_CAUSES)}), or set status to rough")
        if not n.get("steps"):
            out.append("a draft says what happens next in next.steps, or set status to rough")
    return out


# ---------- lines for the chat and the page ----------

def causes_out_of_date(d):
    """True when causes were added after the last run and would change an answer."""
    capped = any(x.get("found") == "yes" and x.get("affects") in ("launch", "comparison") for x in dicts(d.get("causes")))
    return capped and (d.get("answers") or {}).get("cause") in ("yes", "likely")


def auto_warnings(d):
    """What the reader has to know before trusting the page."""
    out, c, m = [], d["check"], main_measure(d)
    if d.get("status") == "rough":
        out.append("This is a first version. Don't decide on it yet.")
    late = [x for x in dicts(c.get("changes")) if x.get("after_results") and not x.get("words_only")]
    if late:
        out.append("The check was changed after the results were known. " + " ".join(x["why"].rstrip(".") + "." for x in late))
    if c["locked"].get("seen") == "all" and m.get("target_set") != "before-launch":
        out.append("The team knew the results before the check was agreed, and the target wasn't written down before the launch.")
    if c.get("definition_changes") == "unknown":
        out.append("Nobody could say whether the way this is counted changed around the launch. A change like that can look exactly like a result.")
    if m["result"].get("drift") == "yes":
        out.append("The two groups were already moving apart before the launch, so part of the difference may have nothing to do with it.")
    short = [x["name"] for x in targets(d) if 0 < min(x["result"]["weeks"]) < 4 and x["result"]["period"] == "week"]
    if short:
        out.append(f"Fewer than four weeks of data on one side of the launch for: {', '.join(short)}.")
    return out


def notes(d):
    """Lines for the person writing the page: things that look wrong, but may be right."""
    out = []
    if causes_out_of_date(d):
        out.append("a cause that touched only one group was added after the last run: run measure.py run again")
    out += _wording(d)
    known = _known_numbers(d)
    for where, text in _texts(d):
        for x in re.findall(r"(?<![\w.])(\d+(?:[.,]\d+)?) ?(?:%|points?\b|percent\b)", text):
            v = float(x.replace(",", "."))
            if not any(abs(v - k) <= max(0.051, 0.006 * abs(k)) or (v == int(v) and abs(v - k) <= 0.51) for k in known):
                out.append(f"{where} says {x}%, or points, and no result, target or evidence item has that number")
    lim = [m["name"] for m in dicts(d.get("measures")) if m["role"] == "limit" and m["result"]["answer"] == "cant-rule-out"]
    if lim:
        out.append(f"say in the chat too that this limit can't be ruled out: {', '.join(lim)}")
    r = main_measure(d)["result"]
    comp = d["check"].get("comparison_group") or []
    if comp and comp != ["*"] and len(comp) < 3 and r["cause"] == "likely":
        out.append(f"only {len(comp)} comparison group{'s' if len(comp) > 1 else ''}: one local event there could explain the difference. Ask what else happened")
    return out


def _wording(d):
    """Texts that are vague, too long, or say more than anyone knows."""
    out, n = [], d.get("next") or {}
    words = len(str(d.get("summary") or "").split())
    if words > 55:
        out.append(f"the summary has {words} words. Keep it to two or three sentences, under 55 words, so the reasons stay on the first page")
    then = dicts(n.get("then"))
    vague = [x["if"] for x in then if not re.search(r"\d", str(x.get("if") or ""))
             and re.search(r"\b(small|most|much|many|clearly|little|large|few|well|good|bad|enough|strong|weak)\b", str(x.get("if") or ""), re.I)]
    if vague:
        out.append("next.then has a limit without a number: " + " / ".join(vague))
    if len(then) == 2:
        out.append("next.then has two cases. Is the middle covered? Add what happens when the number lands between them")
    if then and not n.get("limits_agreed_by"):
        out.append("the limits in next.then are a proposal and the page says so. Ask if they are right, and save who agreed in next.limits_agreed_by")
    counting = next((x for x in dicts(d.get("causes")) if "counted" in str(x.get("cause")).lower()), None)
    if counting and counting.get("found") == "yes" and not M._definition_changes(d["check"]):
        out.append("the causes say the counting changed, and check.definition_changes doesn't. A new step or rule in the product is another launch, not a change in counting")
    for x in dicts(d.get("causes")):
        if re.search(r"\b(should|must have|will have)\b", str(x.get("meaning")), re.I):
            out.append(f"the cause {x['cause']!r} says what should have happened. If nobody measured it, write \"could\", and put the guess in assumptions")
    for where, text in _texts(d):
        for x in re.findall(r"\d+\.0(?= ?(?:%|points?\b))", text):
            out.append(f"{where} says {x}, and the page writes {x[:-2]}. Use the same form everywhere")
    return out


def _texts(d):
    yield "summary", str(d.get("summary") or "")
    for i, r in enumerate(d.get("reasons") or []):
        yield f"reasons[{i}]", r.get("text", "") if isinstance(r, dict) else str(r)


def _known_numbers(d):
    out = []

    def walk(x):
        if isinstance(x, bool):
            return
        if isinstance(x, (int, float)):
            out.append(abs(x))
        elif isinstance(x, dict):
            for k, v in x.items():
                if k not in ("id", "decimals", "counts", "n", "weeks", "scale"):
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            out.extend(float(n.replace(",", ".")) for n in re.findall(r"(\d+(?:[.,]\d+)?) ?(?:%|points?\b|percent\b)", x))
    for m in dicts(d.get("measures")):
        walk(m)
        r = m["result"]
        if r.get("before") is not None and r.get("value") is not None:
            out.append(abs(r["value"] - r["before"]))
        comp = r.get("comparison") or {}
        if comp.get("before") is not None and comp.get("after") is not None:
            out.append(abs(comp["after"] - comp["before"]))
            if r.get("effect") and r.get("before") is not None:
                out.append(abs(abs(r["value"] - r["before"]) - abs(r["effect"]["value"])))
    walk(d.get("evidence"))
    walk(d.get("next"))
    return out


def all_gaps(d):
    """Open questions with who finds out, as (text, who)."""
    out = []
    for g in d.get("gaps") or []:
        if isinstance(g, dict):
            out.append((g.get("text", ""), ", ".join(str(x) for x in (g.get("who"), g.get("by")) if x)))
        else:
            out.append((str(g), ""))
    said = " ".join(g for g, _ in out).lower()
    maybe = [c["cause"][0].lower() + c["cause"][1:] for c in dicts(d.get("causes")) if c.get("found") == "unknown" and c["cause"].lower() not in said]
    if maybe:
        listed = " or ".join(filter(None, [", ".join(maybe[:-1]), maybe[-1]]))
        out.append((f"Whether something else played a part: {listed}.", ""))
    n = d.get("next") or {}
    if not re.search(r"by when|check again|look again", said):
        late = [s["title"] for s in dicts(n.get("steps")) if s.get("title") and not s.get("by")]
        again = not d.get("check_again") and n.get("call") != "stop"
        if late or again:
            out.append(("By when " + " and ".join(["the next steps are done"] * bool(late) + ["we check again"] * again) + ".", ""))
    if n.get("then") and not n.get("limits_agreed_by"):
        out.append(("Whether the limits for the next decision are right.", d.get("decider") or ""))
    w = worth(d)
    if w["answer"] == "unknown" and not (d.get("worth") or {}).get("skipped") and "worth" not in said:
        if not (d.get("worth") or {}).get("unit_value"):
            out.append(("What one unit of this result is worth, and who can say so.", ""))
    return out


def sharing_flags(d):
    """Text on the page that may not be meant for its readers."""
    out = []

    def scan(value, where):
        if isinstance(value, str):
            for pat, kind in SENSITIVE:
                m = re.search(pat, value, re.I)
                if m:
                    out.append(f"{where} has {kind} ({m.group(0)!r}): ask before sharing")
        elif isinstance(value, dict):
            for k, v in value.items():
                if k not in ("check", "series", "seal", "file_version", "answers"):
                    scan(v, f"{where}.{k}" if where else k)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                scan(v, f"{where}[{i}]")
    scan(d, "")
    groups = (d.get("check") or {}).get("launch_group") or []
    if re.search(r"customer|client|account", str((d.get("check") or {}).get("group_column") or ""), re.I) and groups:
        out.append(f"the groups are customers ({', '.join(groups[:3])}): the page and the saved file name them. Ask before sharing")
    return out


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    d = load(argv[0])
    out = check(d)
    for p in out:
        print("-", p)
    if not out:
        print("OK")
        for n in notes(d):
            print("note:", n)
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
