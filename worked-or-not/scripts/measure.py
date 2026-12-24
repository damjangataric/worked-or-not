#!/usr/bin/env python3
"""Compare a promise with the data. Standard library only.

Three steps, in this order:
  python measure.py look FILE [FILE ...]                what is in the exports, without showing a single result
  python measure.py lock result.json --seen nothing     fix the targets, dates and groups before anyone looks
  python measure.py run result.json FILE [FILE ...]     work out the answers and save weekly totals in result.json

`run` refuses to work when nothing is locked, or when something changed after the lock. To change a locked check, change
result.json and lock again with --reason: the page then says what changed and why.
"""
import argparse
import copy
import datetime as dt
import hashlib
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stats as S  # noqa: E402
import tables as X  # noqa: E402

KINDS = ("share", "average", "total")
DESIGNS = ("random", "comparison", "last-year", "before-after", "users")
CHOSEN = ("random", "volunteered", "convenience", "bad-numbers", "unknown")
SEEN = ("nothing", "part", "all")
SMALL = 30          # fewer cases than this and a share says very little
LABELS = ("name", "unit", "decimals", "chart_title", "note", "evidence")   # how a measure is shown: free to correct at any time
DAYS = {"week": 7, "month": 30.4375, "quarter": 91.3125, "year": 365.25}
HIDE = 10           # weekly numbers about fewer cases than this are not saved
TOO_MUCH_MISSING = 0.25


# ---------- the lock ----------

def day(text):
    return dt.date.fromisoformat(str(text))


def locked_part(d):
    """Everything that must not change after the data was opened."""
    check = {k: v for k, v in (d.get("check") or {}).items() if k not in ("locked", "changes", "data")}
    return {"check": check, "measures": [{k: v for k, v in m.items() if k != "result" and k not in LABELS} for m in d.get("measures") or []]}


def _hash(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def fingerprint(d):
    return _hash(locked_part(d))


def seal(d):
    """Changes when anyone edits a worked-out number by hand."""
    return _hash([fingerprint(d), d.get("answers"), d.get("series"), [m.get("result") for m in d.get("measures") or []]])


def _definition_changes(c):
    """The list of changes in how something is counted. Empty when nothing changed, or nobody knows."""
    x = c.get("definition_changes")
    return x if isinstance(x, list) else []


def problems(d):
    """What is missing or impossible in the check, before it can be locked."""
    out, c = [], d.get("check") or {}
    for key in ("launch",):
        try:
            day(c.get(key))
        except ValueError:
            out.append(f"check.{key} needs a date such as 2027-04-26")
    span = {}
    for key in ("before", "after"):
        try:
            a, b = (day(x) for x in c.get(key) or [])
            span[key] = (a, b)
            if b < a:
                out.append(f"check.{key} ends before it starts")
        except (ValueError, TypeError):
            if key == "after" or c.get("design") != "random":
                out.append(f"check.{key} needs a first and a last day")
    if not out and span["after"][0] < day(c["launch"]):
        out.append("check.after starts before the launch")
    if not out and "before" in span and span["before"][1] >= day(c["launch"]):
        out.append("check.before has to end before the launch")
    if not c.get("period_column"):
        out.append("check.period_column is missing: the column with the date")
    if c.get("design") not in DESIGNS:
        out.append(f"check.design must be one of {', '.join(DESIGNS)}")
    if c.get("design") in ("random", "comparison"):
        for key in ("group_column", "launch_group", "comparison_group"):
            if not c.get(key):
                out.append(f"check.{key} is missing: a {c['design']} check needs both groups")
        if set(c.get("launch_group") or []) & set(c.get("comparison_group") or []):
            out.append("a group can't be in launch_group and comparison_group")
        if c.get("chosen") not in CHOSEN:
            out.append(f"check.chosen says how the launch group was picked: {', '.join(CHOSEN)}")
    if c.get("launch_group") and not c.get("group_column"):
        out.append("check.group_column is missing: the column launch_group stands in")
    if "definition_changes" not in c:
        out.append('check.definition_changes is missing. Ask whether the way it is counted changed: [] when it didn\'t, "unknown" when nobody knows')
    for x in _definition_changes(c):
        if not isinstance(x, dict) or x.get("affects") not in ("both", "launch", "comparison"):
            out.append("each definition change says whether it affects both, launch or comparison")
    ids, targets = set(), 0
    if not d.get("measures"):
        out.append("measures is empty: add at least one target")
    for i, m in enumerate(d.get("measures") or []):
        at = m.get("name") or f"measures[{i}]"
        if not m.get("id") or m["id"] in ids:
            out.append(f"{at}: needs its own id")
        ids.add(m.get("id"))
        if m.get("role") not in ("target", "limit"):
            out.append(f"{at}: role is target (what was promised) or limit (when to stop)")
        targets += m.get("role") == "target"
        if m.get("kind") not in KINDS:
            out.append(f"{at}: kind is share (so many out of so many), average or total")
        need = {"share": ("count", "of"), "average": ("value",), "total": ("value",)}.get(m.get("kind"), ())
        for key in need:
            if not m.get(key):
                out.append(f"{at}: {key} is missing: the column it is counted from" + (' ("rows" counts the lines)' if key == "of" else ""))
        if m.get("kind") == "total" and str(m.get("unit") or "").strip() in ("%", "percent"):
            out.append(f"{at}: unit is what is counted, such as orders. A change in percent gets its % sign by itself")
        if m.get("better") not in ("lower", "higher"):
            out.append(f"{at}: better is lower or higher")
        if m.get("on", "level") not in ("level", "change"):
            out.append(f"{at}: on is level (the number itself) or change (against before)")
        if m.get("per") and (m["per"] not in DAYS or m.get("kind") != "total"):
            out.append(f"{at}: per is week, month, quarter or year, and only for a total")
        if m.get("target") is not None and not isinstance(m["target"], (int, float)):
            out.append(f"{at}: target has to be a number, or null when nobody set one")
        if m.get("role") == "limit" and m.get("target") is None:
            out.append(f"{at}: a limit needs its number in target")
        if m.get("target") is not None and m.get("target_set") not in ("before-launch", "before-data", "after-results"):
            out.append(f"{at}: target_set says when the number was agreed: before-launch, before-data or after-results")
    if d.get("measures") and not targets:
        out.append("none of the measures is a target")
    if targets > 3:
        out.append("more than three targets: keep the ones the launch was approved for")
    return out


def changed_fields(old, new, path=""):
    """Names of the fields that differ between two versions of the locked part."""
    if isinstance(old, dict) and isinstance(new, dict):
        out = []
        for k in sorted(set(old) | set(new)):
            out += changed_fields(old.get(k), new.get(k), f"{path}.{k}" if path else str(k))
        return out
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new) and any(isinstance(x, dict) for x in old):
        return [f for i, (a, b) in enumerate(zip(old, new)) for f in changed_fields(a, b, f"{path}[{i}]")]
    return [] if old == new else [path]


def only_words(what, old, new):
    """True when a new lock corrects a description, or answers what was still unknown, and leaves the check itself as it was."""
    words = ("check.compared_with", "check.chosen_why", "check.agreed")
    answered = (old.get("check") or {}).get("definition_changes") == "unknown"
    return all(x.startswith(words) or (x == "check.definition_changes" and answered) for x in what)


def lock(d, seen, reason=None, on=None):
    """Lock the check. Locking again needs a reason, and lists what changed."""
    out = problems(d)
    if out:
        raise ValueError("\n".join(out))
    if seen not in SEEN:
        raise ValueError("say what was already known: nothing, part or all")
    c, on = d["check"], on or dt.date.today().isoformat()
    old = c.get("locked")
    if old:
        if old.get("fingerprint") == fingerprint(d):
            return "already locked, nothing changed"
        if not (reason or "").strip():
            raise ValueError("this check was locked before. Say why it changes with --reason, the page will show it")
        before, now = old.get("copy") or {}, locked_part(d)
        what, opened = changed_fields(before, now), bool(d.get("answers") or c.get("data"))
        c.setdefault("changes", []).append({"on": on, "what": what, "why": reason.strip(), "after_results": opened, "words_only": only_words(what, before, now)})
        # what was known counts from the first lock: running the check doesn't make it a check made with the results in view
        on, seen = old["on"], old["seen"] if opened else max(old["seen"], seen, key=SEEN.index)
    for m in d["measures"]:
        m.pop("result", None)
    for key in ("answers", "series", "seal"):
        d.pop(key, None)
    c["locked"] = {"on": on, "seen": seen, "fingerprint": fingerprint(d), "copy": copy.deepcopy(locked_part(d))}
    return "locked"


# ---------- from rows to weeks ----------

def step_of(days):
    """"week", "month" or "day": what one row of the export stands for."""
    days = sorted(set(days))
    gaps = [(b - a).days for a, b in zip(days, days[1:])]
    if len(gaps) >= 2 and len({x.day for x in days}) == 1 and min(gaps) >= 28:
        return "month"
    if len(gaps) >= 2 and sum(g % 7 == 0 for g in gaps) >= 0.9 * len(gaps):
        return "week"
    return "day"


def month_end(x):
    return (x.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)


def side_of(c, label):
    """launch, comparison or None for a row's group."""
    if not c.get("launch_group"):
        return "launch"
    if label in c["launch_group"]:
        return "launch"
    other = c.get("comparison_group") or []
    return "comparison" if label in other or other == ["*"] else None


class Weeks:
    """One measure as weekly numbers: cells[side][period][area] = [sum or count, cases, rows]."""

    def __init__(self, m, c, tables):
        self.m, self.c, self.notes = m, c, []
        need = [x for x in (c["period_column"], m.get("count"), m.get("value"),
                            m.get("of") if m.get("of") != "rows" else None, *(m.get("where") or {})) if x]
        t = next((t for t in tables if all(h in t.header for h in need) and (not m.get("file") or t.name == m["file"])), None)
        if t is None:
            best = min(tables, key=lambda t: sum(h not in t.header for h in need))
            miss = [h for h in need if h not in best.header]
            gone = [h for h in miss if h in best.dropped]
            raise ValueError(f"{m['name']}: no file has the column{'s' if len(miss) > 1 else ''} {', '.join(map(repr, miss))}"
                             + (f" ({', '.join(gone)} was left out because it is about single people)" if gone else f". {best.name} has: {', '.join(best.header)}"))
        self.table, self.cells = t, {"launch": {}, "comparison": {}}
        self.grouped = c.get("group_column") in t.header
        if c.get("group_column") and not self.grouped:
            self.notes.append(f"{t.name} has no column {c['group_column']!r}, so all of it was read as the launch group. Ask if that is right")
        launch, last_year = day(c["launch"]), c["design"] == "last-year"
        self.launch = launch
        self.after = tuple(day(x) for x in c["after"])
        # a random test can do without a time before: then the period is empty
        self.before = tuple(day(x) for x in c["before"]) if c.get("before") else (launch, launch - dt.timedelta(days=1))
        days = [t.day(r, c["period_column"]) for r in t.rows]
        bad = sum(x is None for x in days)
        if bad:
            self.notes.append(f"{bad} row{'s' if bad > 1 else ''} without a readable date left out")
        self.step = step_of([x for x in days if x])
        self.last = max([x for x in days if x] or [launch])
        if self.step == "month":
            self.last = month_end(self.last)
        elif self.step == "week":
            self.last += dt.timedelta(days=6)
        unread = mixed = 0
        for x, r in self._rows(t, days):
            label = str(r.get(c["group_column"], "")).strip() if self.grouped else ""
            side = side_of(c, label) if self.grouped else "launch"
            if side is None or any(str(r.get(k, "")).strip() != str(v) for k, v in (m.get("where") or {}).items()):
                continue
            nums = self._numbers(r)
            if nums is None:
                unread += 1
                continue
            if last_year and side != "launch":
                continue
            places = [(side, x)] + ([("comparison", self._next_year(x))] if last_year else [])
            for s, when in places:
                k = self._period(when)
                if k == "mixed":
                    mixed += s == "launch"
                    continue
                if k is None:
                    continue
                cell = self.cells[s].setdefault(k, {}).setdefault(label, [0.0, 0.0, 0])
                cell[0] += nums[0]
                cell[1] += nums[1]
                cell[2] += 1
        if unread:
            self.notes.append(f"{unread} row{'s' if unread > 1 else ''} without a number left out")
        if mixed:
            self.notes.append("the launch week holds days from before and after, so it isn't counted")
        self._gaps()

    def _rows(self, t, days):
        """Rows with a date. A line that is there twice in a table of totals is counted once."""
        rows = [(x, r) for x, r in zip(days, t.rows) if x]
        keys = {}
        for x, r in rows:
            keys.setdefault(tuple(str(r[h]) for h in t.header if h not in t.numeric), []).append(r)
        twice = [v for v in keys.values() if len(v) > 1]
        if not twice or len(twice) > 0.1 * len(keys):
            return rows
        same = [v for v in twice if all(x == v[0] for x in v)]
        if len(same) < len(twice):
            self.notes.append(f"{len(twice) - len(same)} week(s) stand in the file twice with different numbers, and both were counted. Ask which is right")
        if same:
            self.notes.append(f"{sum(len(v) - 1 for v in same)} repeated row(s) counted once")
            seen, out = set(), []
            for x, r in rows:
                key = tuple(map(str, r.values()))
                if key not in seen:
                    seen.add(key)
                    out.append((x, r))
            return out
        return rows

    def _numbers(self, r):
        m = self.m
        if m["kind"] == "share":
            n = 1.0 if m["of"] == "rows" else X.number(r[m["of"]])
            k = X.number(r[m["count"]])
            if k is None and m["of"] == "rows":
                k = {"yes": 1.0, "true": 1.0, "no": 0.0, "false": 0.0}.get(str(r[m["count"]]).strip().lower())
            if k is None or n is None or n < 0 or k < 0:
                return None
            if k > n:
                raise ValueError(f"{m['name']}: {m['count']} is larger than {m['of']} in a row of {self.table.name}. Are the columns the right way round?")
            return k, n
        v = X.number(r[m["value"]])
        n = X.number(r[m["of"]]) if m.get("of") and m["of"] != "rows" else 1.0
        return None if v is None or n is None else (v, n)

    def _next_year(self, x):
        if self.step == "month":
            return x.replace(year=x.year + 1, day=min(x.day, 28))
        return x + dt.timedelta(days=364)

    def _period(self, x):
        """The number of the week (0 is the first after launch), "mixed", or None when outside both periods."""
        def inside(a, b):
            for lo, hi in (self.before, self.after):
                if lo <= a and b <= hi:
                    return True
            return False
        if self.step == "day":
            return (x - self.launch).days // 7 if inside(x, x) else None
        end = month_end(x) if self.step == "month" else x + dt.timedelta(days=6)
        if x < self.launch <= end:
            return "mixed"
        if not inside(x, end):
            return None
        if self.step == "month":
            return (x.year - self.launch.year) * 12 + x.month - self.launch.month
        return (x - self.launch).days // 7

    def start(self, k):
        if self.step == "month":
            y, mo = divmod(self.launch.year * 12 + self.launch.month - 1 + k, 12)
            return dt.date(y, mo + 1, 1)
        shown = self.launch + dt.timedelta(days=7 * k)
        if self.step == "week":   # weeks keep the first day the export uses
            days = [self.table.day(r, self.c["period_column"]) for r in self.table.rows]
            shown += dt.timedelta(days=(next(x for x in days if x) - shown).days % 7)
        return shown

    def expected(self, span):
        """How many periods should be there between two days."""
        a, b = span
        n = 0
        if self.step == "day":
            return max(0, math.ceil(((b - a).days + 1) / 7))
        x = a.replace(day=1) if self.step == "month" else a
        while x <= b:
            end = month_end(x) if self.step == "month" else x + dt.timedelta(days=6)
            n += end <= b and x >= a
            x = end + dt.timedelta(days=1)
        return n

    def missing(self, span):
        """How many whole weeks or months between two days have no usable number for the launch group."""
        a, b = span
        if b < a:
            return 0
        have, n = self.cells["launch"], 0
        if self.step == "month":
            x = a if a.day == 1 else month_end(a) + dt.timedelta(days=1)
            while month_end(x) <= b:
                n += (x.year - self.launch.year) * 12 + x.month - self.launch.month not in have
                x = month_end(x) + dt.timedelta(days=1)
            return n
        first = self.launch
        if self.step == "week":
            first = next(x for x in (self.table.day(r, self.c["period_column"]) for r in self.table.rows) if x)
        x = a + dt.timedelta(days=(first - a).days % 7)
        while x + dt.timedelta(days=6) <= b:
            n += (x - self.launch).days // 7 not in have
            x += dt.timedelta(days=7)
        return n

    def _gaps(self):
        """Weeks where part of a group is missing would look like a drop, so totals leave them out."""
        one_row = [cell[2] for side in self.cells.values() for areas in side.values() for cell in areas.values()]
        events = bool(one_row) and self.step == "day" and S.mean(one_row) > 1.5 and self.m["kind"] == "total" and self.c.get("rows_are") == "events"
        self.short = 0
        for side, periods in self.cells.items():
            areas = {}
            for p in periods.values():
                for a in p:
                    areas[a] = areas.get(a, 0) + 1
            usual = [a for a, n in areas.items() if n > 0.5 * len(periods)]
            for k in list(periods):
                missing = [a for a in usual if a not in periods[k]]
                if missing and events:
                    for a in missing:
                        periods[k][a] = [0.0, 0.0, 0]
                elif missing and self.m["kind"] == "total":
                    del periods[k]
                    self.short += 1
        if self.short:
            self.notes.append(f"{self.short} week(s) left out because part of a group is missing in them")
        if self.step == "day" and self.m["kind"] == "total":
            self._drop_short_weeks()

    def _drop_short_weeks(self):
        """A total over three days is not a week's total."""
        for periods in self.cells.values():
            for k in list(periods):
                a = self.launch + dt.timedelta(days=7 * k)
                b = a + dt.timedelta(days=6)
                if not any(lo <= a and b <= hi for lo, hi in (self.before, self.after)) or (k >= 0 and b > self.last):
                    del periods[k]

    # what the maths needs
    def pairs(self, side, after, area=None):
        """[(count, cases)] per week for a share."""
        out = []
        for k in sorted(self.cells[side]):
            if (k >= 0) == after:
                cells = [v for a, v in self.cells[side][k].items() if area in (None, a)]
                if cells:
                    out.append((sum(v[0] for v in cells), sum(v[1] for v in cells)))
        return out

    def values(self, side, area=None):
        """{week: value} for an average or a total."""
        out = {}
        for k, areas in self.cells[side].items():
            cells = [v for a, v in areas.items() if area in (None, a)]
            if not cells:
                continue
            total, n = sum(v[0] for v in cells), sum(v[1] for v in cells)
            if self.m["kind"] == "total":
                out[k] = total
            elif n:
                out[k] = total / n
        return out

    def level(self, side, after):
        """The number people would report for this period: pooled, not an average of weekly averages."""
        cells = [v for k, areas in self.cells[side].items() if (k >= 0) == after for v in areas.values()]
        total, n = sum(v[0] for v in cells), sum(v[1] for v in cells)
        if self.m["kind"] == "total":
            weeks = len([k for k in self.cells[side] if (k >= 0) == after])
            return total / weeks if weeks else None
        return total / n if n else None

    def areas(self, side):
        return sorted({a for p in self.cells[side].values() for a in p})


# ---------- the answers ----------

def _split(series):
    return [v for k, v in sorted(series.items()) if k < 0], [v for k, v in sorted(series.items()) if k >= 0]


def _log(x):
    return math.log(x + (0.5 if x < 1 else 0))


def effect(w, cut=None):
    """How much more the launch group changed than the comparison group: (value, low, high) in the measure's own unit, or None.

    cut: split the weeks before the launch at this week instead, to test whether the groups already drifted apart.
    """
    share, total = w.m["kind"] == "share", w.m["kind"] == "total"

    def part(cells):
        if cut is None:
            return cells
        return {k - cut: v for k, v in cells.items() if k < 0}
    if share:
        def halves(side, area=None):
            weeks = part({k: v for k, v in w.cells[side].items()})
            out = ([], [])
            for k in sorted(weeks):
                cells = [v for a, v in weeks[k].items() if area in (None, a)]
                if cells:
                    out[k >= 0].append((sum(v[0] for v in cells), sum(v[1] for v in cells)))
            return out
        lb, la = halves("launch")
        cb, ca = halves("comparison")
        if min(sum(n for _, n in x) for x in ((la, ca) if w.c["design"] == "random" and not lb else (lb, la, cb, ca))) < SMALL:
            return None
        phi = S.dispersion([lb, la, cb, ca])
        if w.c["design"] == "random" and (not lb or not cb):
            value, v = S.share_change(ca, la, phi)
            df = 1e9
        else:
            a, va = S.share_change(lb, la, phi)
            b, vb = S.share_change(cb, ca, phi)
            value, v = a - b, va + vb
            changes = []
            for area in w.areas("comparison"):
                x, y = halves("comparison", area)
                if sum(n for _, n in x) >= SMALL and sum(n for _, n in y) >= SMALL:
                    changes.append(S.share_change(x, y, phi))
            v, df = _with_noise(v, S.area_noise(changes), len(w.areas("launch")), len(changes))
        h = S.t95(df) * math.sqrt(v)
        return 100 * value, 100 * (value - h), 100 * (value + h)

    f = _log if total else float
    lv, cv = part(w.values("launch")), part(w.values("comparison"))
    if w.c["design"] == "random" and not any(k < 0 for k in lv):
        if total or min(len(lv), len(cv)) < 3:
            return None
        value, v, df = S.level_change([f(x) for x in cv.values()], [f(x) for x in lv.values()])
    else:
        both = sorted(set(lv) & set(cv))
        b = [f(lv[k]) - f(cv[k]) for k in both if k < 0]
        a = [f(lv[k]) - f(cv[k]) for k in both if k >= 0]
        if min(len(a), len(b)) < 3:
            return None
        rho = S.autocorrelation([b, a])
        value, v, df = S.level_change(b, a, rho)
        names, changes = w.areas("comparison"), []
        if len(names) >= 3:
            for area in names:
                one = part(w.values("comparison", area))
                x = [f(one[k]) - f(cv[k]) for k in sorted(set(one) & set(cv)) if k < 0]
                y = [f(one[k]) - f(cv[k]) for k in sorted(set(one) & set(cv)) if k >= 0]
                if min(len(x), len(y)) >= 2:
                    changes.append(S.level_change(x, y, rho)[:2])
        v, noisy = _with_noise(v, S.area_noise(changes), len(w.areas("launch")), len(changes))
        df = min(df, noisy)
    h = S.t95(df) * math.sqrt(v)
    out = (value, value - h, value + h)
    return tuple(100 * (math.exp(x) - 1) for x in out) if total else out


def _with_noise(v, noise, launch_areas, areas):
    """Add how much areas drift apart by themselves. One launch area carries all of its own drift."""
    if not noise:
        return v, 1e9
    extra = noise * (1 / max(1, launch_areas) + 1 / areas)
    return v + extra, max(1.0, (areas - 1) * ((v + extra) / extra) ** 2)


def own_result(w):
    """The launch group's number against the target: value, low, high, and what it was before."""
    m, on_change = w.m, w.m.get("on", "level") == "change"
    if m["kind"] == "share":
        b, a = w.pairs("launch", False), w.pairs("launch", True)
        n = sum(x for _, x in a)
        if not n:
            return None
        k, phi = sum(x for x, _ in a), S.dispersion([b, a])
        before = 100 * sum(x for x, _ in b) / sum(x for _, x in b) if b and sum(x for _, x in b) else None
        out = {"counts": {"after": [_n(k), _n(n)]}, "before": before, "n": _n(n)}
        if b:
            out["counts"]["before"] = [_n(sum(x for x, _ in b)), _n(sum(x for _, x in b))]
        if on_change:
            if before is None:
                return None
            d, v = S.share_change(b, a, phi)
            h = S.Z * math.sqrt(v)
            out.update(value=100 * d, low=100 * (d - h), high=100 * (d + h))
        else:
            lo, hi = S.wilson(k, n, phi)
            out.update(value=100 * k / n, low=100 * lo, high=100 * hi)
        return out
    b, a = _split(w.values("launch"))
    if not a:
        return None
    value, before = w.level("launch", True), w.level("launch", False)
    out = {"before": before, "value": value, "low": None, "high": None, "n": len(a), "weeks_only": True}
    rho = S.autocorrelation([b, a])
    if m["kind"] == "total":
        return _counted(w, out, b, a)
    if on_change:
        if not b:
            return None
        out.update(level=value, value=value - before)
        if min(len(a), len(b)) >= 3:
            d, v, df = S.level_change(b, a, rho)
            h = S.t95(df) * math.sqrt(v)
            out.update(low=d - h, high=d + h)
    elif len(a) >= 3:
        h = S.t95((len(a) - 1) * (1 - rho) / (1 + rho)) * math.sqrt(S.var(a) * (1 + rho) / (1 - rho) / len(a))
        out.update(low=value - h, high=value + h)
    if out["low"] is not None:   # the pooled number and the spread of weeks can differ a little
        out["low"], out["high"] = min(out["low"], out["value"]), max(out["high"], out["value"])
    return out


def _counted(w, out, b, a):
    """A total is a full count: it happened, whatever the reason. Only weeks that are missing from the export leave room for doubt."""
    m, on_change = w.m, w.m.get("on", "level") == "change"
    if on_change and (not b or not out["before"]):
        return None

    def span(xs, gone):
        """The average if the missing weeks were as low, or as high, as the lowest and highest week we have."""
        return [(sum(xs) + gone * x) / (len(xs) + gone) for x in (min(xs), max(xs))]
    gone = (w.missing(w.before) if on_change else 0, w.missing(w.after))
    out.update(full_count=not any(gone), missing=sum(gone))
    if any(gone):
        lo, hi = span(a, gone[1])
        if on_change:
            low, high = span(b, gone[0])
            lo, hi = 100 * (lo / high - 1) if high else None, 100 * (hi / low - 1) if low else None
        out.update(low=lo if hi is not None else None, high=hi if lo is not None else None)
    if on_change:
        out.update(level=out["value"], value=100 * (out["value"] / out["before"] - 1))
    if m.get("per"):   # a target per month against weekly numbers
        out["scale"] = DAYS[m["per"]] / DAYS["month" if w.step == "month" else "week"]
        for key in ("before", "level") if on_change else ("before", "value", "low", "high"):
            if out.get(key) is not None:
                out[key] *= out["scale"]
    return out


def _n(x):
    return int(x) if x == int(x) else x


def target_answer(m, r, w):
    """reached, reached-close, missed-close, missed, cant-tell, too-early or no-target; for a limit hit, not-hit or cant-rule-out."""
    limit = m["role"] == "limit"
    planned = w.expected(w.after)
    have = len([k for k in w.cells["launch"] if k >= 0])
    if r is None:
        return ("too-early" if w.last < w.after[1] else "cant-tell"), "There are no numbers for the time after the launch."
    if m.get("target") is None or m.get("target_set") == "after-results":
        return "no-target", ("Nobody set a target." if m.get("target") is None else "The target was set after the results were known.")
    if planned and w.last < w.after[1] - dt.timedelta(days=6) and have < 0.75 * planned:
        return "too-early", f"Only {have} of {planned} {w.step if w.step == 'month' else 'week'}s after the launch are in."
    if planned and have < (1 - TOO_MUCH_MISSING) * planned:
        return "cant-tell", f"{planned - have} of {planned} weeks after the launch are missing."
    t, v, lo, hi = m["target"], r["value"], r["low"], r["high"]
    if m["better"] == "higher":
        t, v, lo, hi = -t, -v, *((-hi, -lo) if lo is not None else (None, None))
    good = v <= t
    if r.get("full_count"):   # nothing left to doubt. Rounded, so that exactly on the target counts as reached
        good = round(v - t, 9) <= 0
        return (("not-hit" if good else "hit") if limit else ("reached" if good else "missed")), ""
    if lo is None and "missing" in r:
        return "cant-tell", "Too many weeks are missing."
    if lo is None:
        return "cant-tell", "There are too few weeks to say how sure the number is."
    crosses = lo <= t <= hi
    if limit:
        return ("hit", "") if not good else (("cant-rule-out", "The weeks that are missing could change that." if "missing" in r else "The likely range still reaches the limit.") if crosses else ("not-hit", ""))
    if crosses and m["kind"] == "share" and r["n"] < SMALL:
        return "cant-tell", f"Only {r['n']} cases: too few to tell the target from chance."
    return (("reached-close" if good else "missed-close") if crosses else ("reached" if good else "missed")), ""


ORDER = ("unlikely", "cant-tell", "possible", "likely", "yes")


def cause_answer(d, m, r, w, eff, drifted):
    """(answer, reasons). The answer says how sure we can be that the change made the difference."""
    c = d["check"]
    if r is None or r.get("before") is None and c["design"] != "random":
        return "cant-tell", ["There is nothing to compare the result with."]
    if c["design"] == "before-after":
        return "cant-tell", ["We only have before and after. A season, a price change or another launch would look the same."]
    if c["design"] == "users":
        return "cant-tell", ["People who choose to use something differ from people who don't, so comparing them proves nothing."]
    if not w.cells["comparison"]:
        return "cant-tell", ["There are no numbers here for a group without the change."]
    one_sided = [x for x in _definition_changes(c) if x["affects"] != "both" and m["id"] in (x.get("measures") or [m["id"]])]
    if one_sided:
        return "cant-tell", ["The way it is counted changed for only one of the groups."]
    if eff is None:
        return "cant-tell", ["There are too few numbers to compare the groups."]
    gain = (-eff[0], -eff[2], -eff[1]) if m["better"] == "lower" else eff
    promised = promised_gain(m, r)
    if gain[2] < 0:
        return "unlikely", ["The launch group did worse than the comparison."]
    if gain[1] <= 0:
        if promised and promised > 0 and gain[2] < 0.5 * promised:
            return "unlikely", ["The difference is close to zero, and even the best case is less than half of what was promised."]
        return "cant-tell", ["The difference between the groups could be zero."]
    answer = {"random": "yes", "comparison": "likely", "last-year": "possible"}[c["design"]]
    why = {"random": ["Chance decided who got the change, so the groups were alike."],
           "comparison": ["A similar group without the change improved less."],
           "last-year": ["The same weeks last year improved less. A year is long, so other things may differ too."]}[c["design"]]
    caps = []
    if c.get("chosen") == "bad-numbers":
        caps.append("The launch group was picked for its bad numbers, and those often recover by themselves.")
    elif c.get("chosen") == "unknown":
        caps.append("Nobody knows how the launch group was picked.")
    elif c["design"] == "comparison" and started_worst(w):
        caps.append("The launch group started with the worst numbers of all, and those often recover by themselves.")
    if drifted:
        caps.append("The groups already moved apart before the launch.")
    for x in d.get("causes") or []:
        if x.get("found") == "yes" and x.get("affects") in ("launch", "comparison") and not re.search(r"chosen|picked", x["cause"].lower()):
            caps.append(f"Something else also happened in only one group: {x['cause'][0].lower() + x['cause'][1:]}.")
    if caps and ORDER.index(answer) > ORDER.index("possible"):
        answer = "possible"
    return answer, (caps or why)


def started_worst(w):
    """True when every launch area was clearly worse than every comparison area before the launch: rarely a coincidence."""
    m, level = w.m, {}
    if m["kind"] == "total":   # a small area isn't a bad one
        return False
    for side in ("launch", "comparison"):
        for a in w.areas(side):
            cells = [v[a] for k, v in w.cells[side].items() if k < 0 and a in v]
            n = sum(x[1] for x in cells)
            if n:
                level.setdefault(side, []).append(sum(x[0] for x in cells) / n)
    ours, theirs = level.get("launch") or [], level.get("comparison") or []
    if not ours or len(ours) + len(theirs) < 4 or len(theirs) < 2:
        return False
    if m["better"] == "higher":
        ours, theirs = [-x for x in ours], [-x for x in theirs]
    if min(ours) <= max(theirs):
        return False
    if m["kind"] == "share":
        b, a = w.pairs("comparison", False), w.pairs("launch", False)
        d, v = S.share_change(b, a, S.dispersion([a, b]))
    else:
        d, v, _ = S.level_change(_split(w.values("comparison"))[0], _split(w.values("launch"))[0])
    return abs(d) > S.Z * math.sqrt(v)


def promised_gain(m, r):
    """How much better than before the target is, in the unit of the effect. None when that can't be said."""
    if m.get("target") is None:
        return None
    if m.get("on", "level") == "change":
        gain = m["target"]
    elif r.get("before") is None:
        return None
    elif m["kind"] == "total":
        gain = 100 * (m["target"] / r["before"] - 1) if r["before"] else None
    else:
        gain = m["target"] - r["before"]
    return None if gain is None else (-gain if m["better"] == "lower" else gain)


def run(d, tables, data=None):
    """Work out everything and put it in d. Returns lines to tell the user."""
    c = d["check"]
    if not c.get("locked"):
        raise ValueError("the check isn't locked yet: agree on targets, dates and groups, then run measure.py lock")
    if c["locked"]["fingerprint"] != fingerprint(d):
        what = ", ".join(changed_fields(c["locked"].get("copy") or {}, locked_part(d)))
        raise ValueError(f"the check changed after it was locked ({what}). Put it back, or lock again with --reason")
    lines, series = [], {}
    for m in d["measures"]:
        w = Weeks(m, c, tables)
        r = own_result(w)
        compared = c["design"] in ("random", "comparison", "last-year") and w.cells["comparison"]
        eff = effect(w) if compared and r else None
        before = sorted(k for k in w.cells["launch"] if k < 0)
        drift, need = None, 4 if m["kind"] == "share" else 6
        if compared and len(before) >= need:
            drift = effect(w, cut=before[len(before) // 2])
        drifted = drift is not None and (drift[1] > 0 or drift[2] < 0)
        answer, why = target_answer(m, r, w)
        cause, because = cause_answer(d, m, r, w, eff, drifted)
        if answer in ("too-early", "cant-tell") and cause in ("yes", "likely", "possible") and answer == "too-early":
            cause, because = "cant-tell", ["It's too early."]
        res = dict(r or {}, answer=answer, answer_why=why, cause=cause, cause_why=because,
                   weeks=[len(before), len([k for k in w.cells["launch"] if k >= 0])], period=w.step if w.step == "month" else "week",
                   drift="not checked" if drift is None else ("yes" if drifted else "no"), notes=w.notes)
        if compared:
            res["comparison"] = {"before": _scale(m, r, w.level("comparison", False)), "after": _scale(m, r, w.level("comparison", True))}
            if m["kind"] == "share":
                res["comparison"]["counts"] = {k: [_n(sum(x[0] for x in p)), _n(sum(x[1] for x in p))]
                                               for k, p in (("before", w.pairs("comparison", False)), ("after", w.pairs("comparison", True)))}
        if eff:
            res["effect"] = {"value": eff[0], "low": eff[1], "high": eff[2]}
            if m["better"] == "lower" and r.get("before") is not None or m["better"] == "higher":
                res["promised_gain"] = promised_gain(m, r)
        m["result"] = _round(res)
        series[m["id"]] = saved_weeks(w)
        lines += [f"{m['name']}: {n}" for n in w.notes]
    main = next(m for m in d["measures"] if m["role"] == "target")
    d["answers"] = {"main": main["id"], "target": main["result"]["answer"], "cause": main["result"]["cause"],
                    "limits": worst_limit(d)}
    d["series"] = _round(series)
    c["data"] = [{"file": t.name, "rows": len(t.rows), "left_out": t.dropped} for t in tables]
    d["seal"] = seal(d)
    return lines


def worst_limit(d):
    found = [m["result"]["answer"] for m in d["measures"] if m["role"] == "limit"]
    return next((a for a in ("hit", "cant-rule-out", "cant-tell", "too-early", "not-hit") if a in found), "none")


def _scale(m, r, x):
    return None if x is None else (100 * x if m["kind"] == "share" else x * (r or {}).get("scale", 1))


def saved_weeks(w):
    """Weekly totals for the chart and the appendix. Weeks about fewer than ten cases keep only their date."""
    out = {}
    for side in ("launch", "comparison"):
        rows = []
        for k in sorted(w.cells[side]):
            cells = w.cells[side][k].values()
            total, n = sum(v[0] for v in cells), sum(v[1] for v in cells)
            start = w.start(k).isoformat()
            if w.m["kind"] == "share":
                rows.append([start, _n(total), _n(n)] if n >= HIDE else [start, None, None])
            else:
                rows.append([start, total if w.m["kind"] == "total" else (total / n if n else None)])
        if rows:
            out[side] = rows
    return out


def _round(x):
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_round(v) for v in x]
    return x


# ---------- looking without peeking ----------

def look(t):
    """What is in an export, without results: anyone who sees them first will choose the check that suits them."""
    out = [f"{t.name}: {len(t.rows)} rows"]
    if t.sheets and len(t.sheets) > 1:
        out.append(f"  sheets: {', '.join(t.sheets)} (read the first; use --sheet for another)")
    out += [f"  {n}" for n in t.notes]
    for h in t.date_columns:
        days = sorted(x for x in (t.day(r, h) for r in t.rows) if x)
        step = step_of(days)
        out.append(f"  date column {h!r}: {days[0]} to {days[-1]}, one row per {step}")
        if not t.order_sure:
            out.append(f"  check: dates such as 03/04 can be read two ways. Read as {'day first' if t.order == 'dmy' else 'month first'}; use --dates to change it")
        if step == "week":
            have = set(days)
            x, missing = days[0], []
            while x <= days[-1]:
                if x not in have:
                    missing.append(x.isoformat())
                x += dt.timedelta(days=7)
            if missing:
                out.append(f"  check: weeks missing: {', '.join(missing[:8])}{' and more' if len(missing) > 8 else ''}")
    for h in t.header:
        if h in t.date_columns or h in t.numeric:
            continue
        labels = {}
        for r in t.rows:
            labels[str(r[h]).strip()] = labels.get(str(r[h]).strip(), 0) + 1
        shown = sorted(labels, key=lambda x: -labels[x])[:12]
        out.append(f"  groups in {h!r}: " + ", ".join(f"{x or '(empty)'} ({labels[x]} rows)" for x in shown) + (f" and {len(labels) - 12} more" if len(labels) > 12 else ""))
        for a in labels:
            near = [b for b in labels if a < b and re.sub(r"\W", "", a.lower()) == re.sub(r"\W", "", b.lower())]
            if near:
                out.append(f"  check: {a!r} and {near[0]!r} look like the same group")
    if t.numeric:
        out.append(f"  columns with numbers: {', '.join(map(repr, t.numeric))}. The numbers stay hidden until the check is locked")
        for h in t.numeric:
            xs = [X.number(r[h]) for r in t.rows]
            xs = [x for x in xs if x is not None]
            if len(xs) >= 8 and len(set(xs)) > 0.8 * len(xs) and (all(a <= b for a, b in zip(xs, xs[1:])) or all(a >= b for a, b in zip(xs, xs[1:]))):
                out.append(f"  check: {h!r} only ever goes one way. If it is a running total, ask for the number per week")
    if t.dropped:
        out.append(f"  left out, because it is about single people or free text: {', '.join(t.dropped)}")
    return out


def facts(d):
    """The answers as plain lines, so nobody has to retype a number from memory."""
    import result as R
    out = []
    for m in d["measures"]:
        r = m["result"]
        out.append(f"{m['name']}: {R.LABEL[r['answer']]}. {R.result_line(m)} {r['answer_why']}".rstrip())
        if r.get("effect"):
            out.append(f"  Against the comparison: {R.effect_line(m)}")
        lost = R.gain_is_gone(m)
        if lost and m["role"] == "target":
            out.append(f"  For the limits of the next decision: the whole gain is gone when about {R.num(lost, 0 if lost >= 10 else 1)} in 100 of the results after the launch "
                       f"turn out not to count (cancelled, refunded), and half of it at about {R.num(lost / 2, 0 if lost >= 20 else 1)}")
        if m["role"] == "target":
            out.append(f"  Did our change cause it? {R.CAUSE[r['cause']]}. {' '.join(r['cause_why'])}")
    call, why = R.suggest(d)
    out.append(f"Suggested next step: {R.CALL[call]}. {why}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    for name in ("look", "run"):
        p = sub.add_parser(name)
        if name == "run":
            p.add_argument("result")
        p.add_argument("files", nargs="+")
        p.add_argument("--sheet", help="the sheet to read in an Excel file")
        p.add_argument("--dates", choices=["dmy", "mdy"], help="how to read 03/04/2027")
    p = sub.add_parser("lock")
    p.add_argument("result")
    p.add_argument("--seen", required=True, choices=SEEN, help="what the team already knew about the results")
    p.add_argument("--reason", help="needed to change a check that was locked before")
    p.add_argument("--on", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    try:
        if a.do == "look":
            for f in a.files:
                print("\n".join(look(X.Table(f, a.sheet, a.dates))))
            return 0
        with open(a.result, encoding="utf-8") as fh:
            d = json.load(fh)
        if a.do == "lock":
            print(lock(d, a.seen, a.reason, a.on))
        else:
            order = a.dates or (d.get("check") or {}).get("date_order")
            lines = run(d, [X.Table(f, a.sheet, order) for f in a.files])
            for line in lines:
                print("check:", line)
            print("\n".join(facts(d)))
        with open(a.result, "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
    except (ValueError, OSError, KeyError) as err:
        print(err if not isinstance(err, KeyError) else f"missing: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
