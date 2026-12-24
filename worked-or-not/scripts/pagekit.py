"""Small page helpers shared by the page scripts: escaping, dates, evidence chips and meters, option links, and the PDF.

Copied from fund-or-not 0.3.0. Keep it free of anything about results, so the skills can share one copy later.
Standard library only.
"""
import datetime as dt
import html
import os
import re

STRENGTHS = {0: "Assumption", 1: "Opinion", 2: "Anecdote", 3: "Data", 4: "Tested"}
OPT_REF = re.compile(r"\b([Oo]ption) ([A-Z])\b")


def e(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def fmt_date(s):
    try:
        d = dt.date.fromisoformat(str(s))
        return f"{d.day} {d.strftime('%b %Y')}"
    except ValueError:
        return str(s)


def chips(ids, idx):
    out = []
    for i in ids or []:
        ev = idx.get(i)
        if not ev:
            continue
        out.append(f'<a class="chip s{ev.get("strength", 0)}" href="#ev-{e(i)}" title="{e(STRENGTHS[ev.get("strength", 0)])}: {e(ev.get("claim"))}">{e(i)}</a>')
    return f'<span class="chips">{"".join(out)}</span>' if out else '<span class="chips"><span class="chip s0 none">no source</span></span>'


def meter(level):
    bars = "".join(f'<i class="{"on" if n <= level else ""}"></i>' for n in range(1, 5))
    return f'<span class="meter s{level}" role="img" aria-label="Evidence: {e(STRENGTHS[level])}">{bars}<b>{e(STRENGTHS[level])}</b></span>'


def confidence(level):
    n = {"low": 1, "medium": 2, "high": 3}[level]
    bars = "".join(f'<i class="{"on" if k <= n else ""}"></i>' for k in range(1, 4))
    return f'<span class="conf" role="img" aria-label="Confidence: {e(level)}">{bars}<b>{e(level.capitalize())} confidence</b></span>'


def opt_key(i):
    """A, B, ... Z, then AA, AB, ...: options are lettered so the text can refer to them ("option B")."""
    key = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        key = chr(65 + r) + key
    return key


def link_opts(escaped, keys):
    """Turn "option B" in already escaped text into a link to that option, when option B exists."""
    if not keys:
        return escaped
    return OPT_REF.sub(lambda m: f'<a class="optref" href="#opt-{m.group(2).lower()}">{m.group(1)} {m.group(2)}</a>'
                       if m.group(2) in keys else m.group(0), escaped)


def text_or_item(x):
    if isinstance(x, dict):
        return x.get("text", ""), x.get("evidence", [])
    return x, []


def section(title, body, sid=None, kicker=None):
    k = f'<p class="kicker">{e(kicker)}</p>' if kicker else ""
    return f'<section{f" id={chr(34)}{sid}{chr(34)}" if sid else ""}><h2>{e(title)}</h2>{k}{body}</section>'


CHROME_CANDIDATES = [
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/opt/pw-browsers/chromium",
]


def find_browser():
    import glob
    import shutil
    for c in CHROME_CANDIDATES:
        path = shutil.which(c) or (c if os.path.isfile(c) else None)
        if path:
            return path
    for pattern in ("/opt/pw-browsers/chromium-*/chrome-linux*/chrome", os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome")):
        hits = sorted(glob.glob(pattern))
        if hits:
            return hits[-1]
    return None


def save_pdf(html_path, pdf_path):
    """Print the page to an A4 PDF with a headless Chrome, Chromium or Edge, if one is installed. Returns an error or None."""
    import subprocess
    browser = find_browser()
    if not browser:
        return "no Chrome, Chromium or Edge found: open the page and use its Save as PDF button"
    url = "file://" + os.path.abspath(html_path).replace(os.sep, "/")
    cmd = [browser, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
           "--virtual-time-budget=4000", f"--print-to-pdf={os.path.abspath(pdf_path)}", url]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=90)
    except (OSError, subprocess.SubprocessError) as err:
        return f"the browser could not print the page ({err}); open the page and use its Save as PDF button"
    return None if os.path.isfile(pdf_path) else "the browser did not write a PDF; open the page and use its Save as PDF button"
