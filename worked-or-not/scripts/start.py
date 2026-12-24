#!/usr/bin/env python3
"""Start result.json from an earlier decision, or from nothing. Standard library only.

Reads the saved .json of build-or-not (one feature, epic or product) and fund-or-not (what each product has to show). Targets
there are sentences such as "Under 15% (today 23%)". This turns them into numbers and marks each one to confirm: nothing counts
until the user agreed and measure.py locked it.

Usage:
  python start.py decision.json [-o result.json]
  python start.py portfolio.json --product Track [-o result.json]
  python start.py --new "New delivery address in Track" [-o result.json]
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables as X  # noqa: E402

DOWN = re.compile(r"\b(under|below|less than|fewer than|at most|no more than|max(imum)?|down to|fall(s)?|drop(s)?)\b|[<≤]", re.I)
UP = re.compile(r"\b(at least|over|above|more than|minimum|min|up to|reach(es)?|grow(s)?|increase(s)?)\b|[>≥]", re.I)
NUMBER = r"([€$£]?\s?\d[\d.,]*\s?(?:%|percent|[kKmM]\b|bn\b)?)"
SCALE = {"k": 1e3, "m": 1e6, "bn": 1e9}


def _number(text):
    """(value, is it a percentage)."""
    m = re.match(r"^[€$£]?\s?(\d[\d.,]*)\s?(%|percent|k|m|bn)?$", text.strip(), re.I)
    if not m:
        return None, False
    v = X.number(m.group(1).rstrip(".,"))
    unit = (m.group(2) or "").lower()
    return (None if v is None else v * SCALE.get(unit, 1)), unit in ("%", "percent")


def read_target(text):
    """{"target", "before", "better", "percent"} from a sentence. Anything unclear stays out."""
    out, rest = {}, str(text or "")
    before = re.search(r"\b(?:today|now|currently|from|was)\b[^\d€$£]{0,12}" + NUMBER, rest, re.I)
    if before:
        value, _ = _number(before.group(1))
        if value is not None:
            out["before"] = value
        rest = rest[:before.start()] + " " + rest[before.end():]
    hits = [(m, *_number(m.group(1))) for m in re.finditer(NUMBER, rest)]
    hits = [(m, v, p) for m, v, p in hits if v is not None and not re.match(r"\s*(weeks?|months?|days?|years?|quarters?)\b", rest[m.end():], re.I)]
    if hits:
        m, v, percent = hits[0]
        out.update(target=v, percent=percent)
        lead = rest[:m.start()]
        if percent and re.search(r"[+-]\s?$|\bby\s+$", lead):   # "+10%" is a change, not a level
            out["on"] = "change"
            if lead.rstrip().endswith("+"):
                out["better"] = "higher"
        down, up = DOWN.search(lead), UP.search(lead)
        if down and not up:
            out["better"] = "lower"
        elif up and not down:
            out["better"] = "higher"
        elif out.get("before") is not None and v != out["before"]:
            out["better"] = "lower" if v < out["before"] else "higher"
    return out


def _id(name, used):
    base = re.sub(r"[\W_]+", "-", name.lower()).strip("-")[:30].strip("-") or "measure"
    n, out = 2, base
    while out in used:
        out, n = f"{base}-{n}", n + 1
    used.add(out)
    return out


def measure_from(name, text, role, by, used):
    t = read_target(text)
    limit = role == "limit"
    better = t.get("better")
    if limit and better:   # "stop if more than 5%": the limit names the bad side
        better = "lower" if better == "higher" else "higher"
    m = {"id": _id(name, used), "name": name, "role": role, "promise": text, "target_set": "before-launch",
         "kind": "share" if t.get("percent") else "total", "better": better, "target": t.get("target")}
    if t.get("on"):
        m.update(kind="total", on="change")
    per = re.search(r"\b(?:a|per|each) (week|month|quarter|year)\b", f"{text} {name}", re.I)
    if per and m["kind"] == "total" and not t.get("on"):
        m["per"] = per.group(1).lower()
    if by:
        m["promised_by"] = by
    todo = ["the columns it is counted from"]
    if m["target"] is None:
        todo.append("the number")
    if not better:
        todo.append("whether lower or higher is better")
    if t.get("before") is not None:
        m["said_before"] = t["before"]
    m["confirm"] = f"read from the sentence \"{text}\". Ask for: " + ", ".join(todo)
    return m


def blank(title):
    return {"kind": "worked-or-not", "title": title, "question": f"Did {title} work?", "date": "", "status": "rough", "summary": "",
            "check": {"launch": "", "before": ["", ""], "after": ["", ""], "period_column": "", "group_column": "", "launch_group": [],
                      "comparison_group": [], "design": "", "chosen": ""},
            "measures": [], "causes": [], "reasons": [], "next": {"call": ""}, "evidence": [], "gaps": []}


def from_decision(j, name):
    d, used = blank(re.sub(r"\s*\((sample|test)\)\s*$", "", j.get("title") or "Launch")), set()
    for key in ("company", "decider", "prepared_by", "lang", "made_up"):
        if j.get(key):
            d[key] = j[key]
    d["level"] = str(j.get("level") or "").capitalize()
    d["decision"] = {"title": j.get("title"), "date": j.get("date"), "file": name}
    nxt = j.get("next") or {}
    for x in nxt.get("metrics") or []:
        d["measures"].append(measure_from(x.get("metric", ""), x.get("target", ""), "target", x.get("by"), used))
    for x in nxt.get("kill_criteria") or []:
        text = x if isinstance(x, str) else x.get("text", "")
        d["measures"].append(measure_from(text, text, "limit", None, used))
    cost = j.get("cost") or {}
    if isinstance(cost, dict) and cost.get("estimate"):
        d["worth"] = {"planned": cost["estimate"]}
    return d


def from_portfolio(j, name, product):
    have = [q for q in j.get("products") or [] if q.get("must_show")]
    pick = [q for q in have if product and q["name"].lower() == product.lower()]
    if not pick:
        raise ValueError("say which one with --product: " + ", ".join(q["name"] for q in have))
    q, used = pick[0], set()
    d = blank(q["name"])
    if j.get("company"):
        d["company"] = j["company"]
    d["level"] = "Product"
    d["decision"] = {"title": j.get("title"), "date": j.get("date"), "file": name}
    x = q["must_show"]
    d["measures"].append(measure_from(x.get("measure", ""), x.get("measure", ""), "target", x.get("by"), used))
    d["if_missed"] = x.get("if_not")
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?")
    ap.add_argument("--new", metavar="TITLE")
    ap.add_argument("--product")
    ap.add_argument("-o", "--out", default="result.json")
    a = ap.parse_args(argv)
    if bool(a.file) == bool(a.new):
        ap.error("give one file, or --new with a title")
    if os.path.exists(a.out):
        print(f"{a.out} is already there: continue with it, or choose another name with -o", file=sys.stderr)
        return 1
    try:
        if a.new:
            d = blank(a.new)
        else:
            with open(a.file, encoding="utf-8") as fh:
                j = json.load(fh)
            if isinstance(j.get("verdict"), dict) and "level" in j:
                d = from_decision(j, os.path.basename(a.file))
            elif isinstance(j.get("products"), list):
                d = from_portfolio(j, os.path.basename(a.file), a.product)
            elif j.get("kind") == "worked-or-not":
                raise ValueError("this is a result already: continue in it, or copy it for a second check")
            else:
                raise ValueError("this isn't a saved decision from build-or-not or fund-or-not: read it yourself and use --new")
    except (ValueError, OSError) as err:
        print(err, file=sys.stderr)
        return 1
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"Wrote {a.out}")
    for m in d["measures"]:
        side = {"lower": "at most", "higher": "at least", None: "?"}[m["better"]]
        print(f"  {m['role']}: {m['name']}: {side} {m['target'] if m['target'] is None else format(m['target'], ',.10g')}{'%' if m['kind'] == 'share' or m.get('on') else ''}"
              + (f" a {m['per']}" if m.get("per") else ""))
        print(f"    confirm: {m['confirm']}")
    n = sum(m["role"] == "target" for m in d["measures"])
    if n > 3:
        print(f"  {n} targets: keep the one to three the launch was approved for")
    return 0


if __name__ == "__main__":
    sys.exit(main())
