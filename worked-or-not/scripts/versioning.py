"""Versioned names for the files the user downloads, so the latest is easy to find and nothing is overwritten.

<title>-<kind>-v3.html, .pdf and .json. The number lives in the result file ("file_version") and goes up only when the
page or the data changed since the last render, so the same number always means the same content.
Standard library only.
"""
import hashlib
import json
import os
import re
import unicodedata

KEY = "file_version"
NOT_CONTENT = (KEY, "open_questions")   # bookkeeping: changing these is not a new version


def slug(text, limit=60):
    """'Self-serve onboarding: v2?' -> 'self-serve-onboarding-v2'. Letters of any alphabet are kept."""
    text = "".join(c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c))
    text = re.sub(r"[\W_]+", "-", unicodedata.normalize("NFC", text).lower()).strip("-")
    if len(text) > limit:
        text = text[: limit + 1].rsplit("-", 1)[0][:limit]
    return text or "untitled"


def number(d):
    n = (d.get(KEY) or {}).get("number") if isinstance(d.get(KEY), dict) else None
    return n if isinstance(n, int) and n > 0 else 0


def fingerprint(d, page):
    data = {k: v for k, v in d.items() if k not in NOT_CONTENT}
    text = json.dumps(data, sort_keys=True, ensure_ascii=False) + page
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def highest(folder, stem):
    """The highest version of this file already in the folder, or 0."""
    pat = re.compile(re.escape(stem) + r"-v(\d+)\.(?:html|pdf|json)$")
    found = [pat.match(f) for f in (os.listdir(folder) if os.path.isdir(folder) else [])]
    return max([int(m.group(1)) for m in found if m] or [0])


def next_version(d, page, folder, stem):
    """{"number", "fingerprint"} for this render. `page` is the page rendered without a version number."""
    fp = fingerprint(d, page)
    current = number(d)
    if current and d[KEY].get("fingerprint") == fp:
        return {"number": current, "fingerprint": fp}
    return {"number": max(current, highest(folder, stem)) + 1, "fingerprint": fp}


def is_versioned(path):
    return re.search(r"-v\d+\.json$", os.path.basename(path)) is not None


def write_json(path, d):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
