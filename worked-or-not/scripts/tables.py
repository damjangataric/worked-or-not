#!/usr/bin/env python3
"""Read exports from analytics, sales and operations tools: numbers, dates and tables. Standard library only.

It only reads. Columns with names, emails, phone numbers, IDs or free text are dropped here, before anything else sees them,
so no later step can print or save them.
"""
import csv
import datetime as dt
import io
import os
import re
import zipfile
from xml.etree import ElementTree

TABLES = (".csv", ".tsv", ".txt", ".xlsx", ".md")
EMPTY = ("", "-", "–", "—", "n/a", "na", "null", "none", "?", "nan", "(not set)", "(blank)")
MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}

# Dropped whatever they hold. Numeric columns such as "phone" or "customer id" are still about one person.
PERSONAL = re.compile(r"e-?mail|phone|mobile|\biban\b|passport|birth|\bssn\b|\bip\b|ip.?addr|(^|[ _-])(id|uuid|guid|cookie|device)s?$"
                      r"|(user|customer|client|contact|account|visitor|session|employee|driver|courier|agent|rep)[ _-]?(id|name|no|number)$", re.I)
# Dropped when they hold text: names, and anything about staff. A column of counts called "driver minutes" stays.
STAFF_TEXT = re.compile(r"(first|last|full|sur|family|given)[ _-]?name|^name$|person|employee|driver|agent|\brep\b|sales ?person|manager|seller|consultant|responsible|"
                        r"handled|(created|closed|served|sold)[ _-]?by|owner|assignee|author|^staff|^user$", re.I)
# Dropped when they hold many different texts. A few repeated labels ("Client type: small, large") are a group.
OTHER_TEXT = re.compile(r"customer|client|contact|address|street|comment|note|message|feedback|reason|description|subject", re.I)


# ---------- numbers ----------

def number(text):
    """A cell as a number, or None. Reads 1,234.5 and 1.234,5, percent signs, currency signs and (12) for minus 12."""
    if isinstance(text, (int, float)):
        return float(text)
    s = str(text).strip().replace("\u2212", "-").replace("\u00a0", " ").replace("\u202f", " ")
    if s.lower() in EMPTY:
        return None
    m = re.match(r"^\(?\s*([-+]?)\s*(?:[^\d\s.,+-]{1,3}\s?)?([-+]?)(\d[\d.,' ]*)\s*(?:%|[^\d\s]{1,4})?\s*\)?$", s)
    if not m:
        return None
    digits = re.sub(r"[ ']", "", m.group(3)).rstrip(".,")
    if "," in digits and "." in digits:
        dec = max(digits.rfind(","), digits.rfind("."))
        digits = re.sub(r"[.,]", "", digits[:dec]) + "." + digits[dec + 1:]
    elif digits.count(",") + digits.count(".") > 1:
        digits = re.sub(r"[.,]", "", digits)
    elif "," in digits:
        head, tail = digits.split(",")
        digits = head + tail if len(tail) == 3 and head != "0" else head + "." + tail
    try:
        value = float(digits)
    except ValueError:
        return None
    return -value if "-" in m.group(1) + m.group(2) or s.startswith("(") else value


def odd_thousands(values):
    """True when a column holds figures such as 1.234, which can mean 1234 or 1.234."""
    return any(re.match(r"^\d{1,3}\.\d{3}$", str(v).strip()) for v in values) and not any(re.search(r"\.\d{1,2}$|\.\d{4,}$", str(v).strip()) for v in values)


# ---------- dates ----------

def _date(y, m, d):
    try:
        return dt.date(int(y), int(m), int(d))
    except ValueError:
        return None


def date(text, order=None, serial=False):
    """A cell as a date, or None. `order` is "dmy" or "mdy" for 03/04/2027. A month or an ISO week gives its first day."""
    s = str(text).strip()
    if not s:
        return None
    m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)", s)
    if m:
        return _date(*m.groups())
    m = re.match(r"^(\d{4})[-/.](\d{1,2})$", s)
    if m:
        return _date(m.group(1), m.group(2), 1)
    m = re.match(r"^(20\d\d)(\d\d)(\d\d)$", s)
    if m:
        return _date(*m.groups())
    m = re.match(r"^(\d{4})[- ]?[wW](\d{1,2})$", s)
    if m:
        try:
            return dt.datetime.strptime(f"{m.group(1)}-W{int(m.group(2)):02d}-1", "%G-W%V-%u").date()
        except ValueError:
            return None
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?!\d)", s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y += 2000 if y < 100 else 0
        if order is None:
            order = "mdy" if b > 12 else "dmy"
        return _date(y, a, b) if order == "mdy" else _date(y, b, a)
    m = re.match(r"^(?:[A-Za-z]+,\s*)?(\d{1,2})\.?[ -]([A-Za-z]{3})[a-z]*\.?[ ,-]+(\d{4})", s)
    if m and m.group(2).lower() in MONTHS:
        return _date(m.group(3), MONTHS[m.group(2).lower()], m.group(1))
    m = re.match(r"^([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})", s)
    if m and m.group(1).lower() in MONTHS:
        return _date(m.group(3), MONTHS[m.group(1).lower()], m.group(2))
    m = re.match(r"^([A-Za-z]{3})[a-z]*\.?[ -](\d{4})$", s)
    if m and m.group(1).lower() in MONTHS:
        return _date(m.group(2), MONTHS[m.group(1).lower()], 1)
    if serial and re.match(r"^\d{5}(\.\d+)?$", s) and 30000 < float(s) < 60000:
        return dt.date(1899, 12, 30) + dt.timedelta(days=int(float(s)))   # how Excel stores a date
    return None


def date_order(values):
    """("dmy" or "mdy" or None, sure). Slash dates such as 03/04/2027 are only sure when some part is above 12."""
    parts = [re.match(r"^(\d{1,2})([-/.])(\d{1,2})[-/.]\d{2,4}(?!\d)", str(v).strip()) for v in values]
    parts = [(int(m.group(1)), int(m.group(3)), m.group(2)) for m in parts if m]
    if not parts:
        return None, True
    if any(a > 12 for a, _, _ in parts):
        return "dmy", not any(b > 12 for _, b, _ in parts)
    if any(b > 12 for _, b, _ in parts):
        return "mdy", True
    return "dmy", all(sep == "." for _, _, sep in parts)   # 03.04.2027 is always day first


# ---------- files ----------

def _text(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8-sig", "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _read_text(path):
    text = _text(path)
    pipes = [ln for ln in text.splitlines() if ln.strip().startswith("|")]
    if len(pipes) >= 2:
        rows = [[c.strip().strip("*") for c in ln.strip().strip("|").split("|")] for ln in pipes]
        return [r for r in rows if not all(re.match(r"^:?-*:?$", c) for c in r)]
    lines = [ln for ln in text.splitlines() if ln.strip()]
    delim = max("\t;,|", key=lambda c: sum(1 for ln in lines[:200] if c in ln) * 100 + sum(ln.count(c) for ln in lines[:5]))
    return [[c.strip() for c in r] for r in csv.reader(io.StringIO(text), delimiter=delim) if any(c.strip() for c in r)]


def _read_xlsx(path, sheet=None):
    """(rows, sheet names). Values only: what a formula showed when the file was last saved."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
        rels = {r.get("Id"): r.get("Target") for r in ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        sheets = [(s.get("name"), rels[s.get(rid)], s.get("state")) for s in
                  ElementTree.fromstring(z.read("xl/workbook.xml")).findall("m:sheets/m:sheet", ns)]
        names = [n for n, _, state in sheets if state in (None, "visible")]
        pick = next((t for n, t, _ in sheets if n == (sheet or (names or [None])[0])), None)
        if pick is None:
            raise ValueError(f"no sheet called {sheet!r}; there is {', '.join(names)}")
        root = ElementTree.fromstring(z.read(pick.lstrip("/") if pick.startswith("/") else "xl/" + pick))
        rows = []
        for row in root.iter("{%s}row" % ns["m"]):
            cells, at = {}, 0
            for c in row.findall("m:c", ns):
                ref = re.match(r"[A-Z]+", c.get("r") or "")
                if ref:
                    at = 0
                    for ch in ref.group(0):
                        at = at * 26 + ord(ch) - 64
                else:
                    at += 1
                v = c.find("m:v", ns)
                if c.get("t") == "s" and v is not None:
                    val = shared[int(v.text)]
                elif c.get("t") == "inlineStr":
                    val = "".join(t.text or "" for t in c.iter("{%s}t" % ns["m"]))
                else:
                    val = v.text if v is not None and v.text else ""
                    if c.get("t") in (None, "n") and val:
                        val = float(val)
                        val = int(val) if val == int(val) else val
                cells[at - 1] = val
            if any(str(x).strip() for x in cells.values()):
                rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return rows, names


class Table:
    """One export: `header`, `rows` (dicts), and what was dropped. Personal columns never get in."""

    def __init__(self, path, sheet=None, order=None):
        self.path, self.name, self.notes, self.dropped = path, os.path.basename(path), [], []
        self.sheets = []
        if path.lower().endswith(".xlsx"):
            raw, self.sheets = _read_xlsx(path, sheet)
        else:
            raw = _read_text(path)
        if len(raw) < 2:
            raise ValueError(f"{self.name}: no table found")
        # Real exports start with a title or filter lines: the header is the first of the widest text rows.
        width = max(len([c for c in r if str(c).strip()]) for r in raw[:30])
        at = next(i for i, r in enumerate(raw[:30]) if len([c for c in r if str(c).strip()]) >= max(2, width - 1) or width < 2)
        if at:
            self.notes.append(f"skipped {at} line{'s' if at > 1 else ''} above the column titles")
        header, seen = [], {}
        for i, h in enumerate(raw[at]):
            h = str(h).strip() or f"column {i + 1}"
            seen[h] = seen.get(h, 0) + 1
            header.append(h if seen[h] == 1 else f"{h} ({seen[h]})")
        body = [r for r in raw[at + 1:] if any(str(c).strip() for c in r)]
        totals = [r for r in body if re.match(r"^\s*(grand\s+)?(total|sum|subtotal|gesamt|ukupno)\b", str(r[0]), re.I)]
        if totals:
            body = [r for r in body if r not in totals]
            self.notes.append(f"left out {len(totals)} total row{'s' if len(totals) > 1 else ''}")
        excel = path.lower().endswith(".xlsx")
        cols = {h: [r[i] if i < len(r) else "" for r in body] for i, h in enumerate(header)}
        self.date_columns, self.numeric, self.order, self.order_sure = [], [], order, True
        keep = []
        for h in header:
            filled = [v for v in cols[h] if str(v).strip().lower() not in EMPTY]
            if not filled:
                continue
            if personal(h, filled):
                self.dropped.append(h)
                continue
            keep.append(h)
            is_date = excel and re.search(r"date|day|week|month|period|datum", h, re.I) is not None
            guess, sure = date_order(filled)
            if sum(date(v, order or guess, serial=is_date) is not None for v in filled) >= 0.9 * len(filled):
                self.date_columns.append(h)
                if guess and not order:
                    self.order, self.order_sure = guess, sure and self.order_sure
            elif sum(number(v) is not None for v in filled) >= 0.9 * len(filled):
                self.numeric.append(h)
                if odd_thousands(filled):
                    self.notes.append(f"{h!r} holds figures such as 1.234, which can mean 1234 or 1.234. Read as decimals: check it")
        self.header = keep
        self.rows = [{h: cols[h][i] for h in keep} for i in range(len(body))]

    def day(self, row, column):
        return date(row.get(column, ""), self.order, serial=True)


def personal(header, values):
    """True for a column about single people, or with text nobody needs here."""
    if PERSONAL.search(header):
        return True
    text = [str(v).strip() for v in values if number(v) is None and date(v, serial=False) is None]
    if len(text) < 0.5 * len(values):
        return False
    if sum("@" in v for v in text) > 0.1 * len(text) or sum(len(v) for v in text) > 40 * len(text):
        return True
    if STAFF_TEXT.search(header):
        return True
    return bool(OTHER_TEXT.search(header)) and len(set(text)) > min(12, max(2, 0.2 * len(text)))
