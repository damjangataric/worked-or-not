#!/usr/bin/env python3
"""Point out wording on the page that reads as machine-written. It only reads: rewriting is up to you.

Usage: python wording.py <saved file>.json

Prints one line per place: the field, the words, and what to do instead. render.py runs the same check on every page.
It leaves out quoted words, names, sources, links, earlier decisions, agreed checks and example conversations.
English patterns only run on English text. Leftovers of a chat are looked for in every language.
This file is the same in build-or-not, fund-or-not, ship-ai-or-not and worked-or-not.
"""
import json
import re
import sys

# Fields that hold a name, a source, somebody's own words or a locked agreement: never a reason to rewrite.
SKIP = {
    "source", "sources", "company", "decider", "by", "who", "owner", "judge", "reviewer", "title", "name", "names", "feature",
    "file", "link", "url", "id", "lang", "date", "skipped", "promise", "check", "locked", "series", "seal", "answers",
    "examples", "quote", "asked", "conversations", "previous", "item", "related", "decision", "schema_version", "file_version",
}
NAMES = ("title", "name", "company", "feature", "source")

FACT = "say what happens, with a number if there is one"
ENGLISH = [
    # punctuation and sentence shapes
    (r"(?<=\S)\s*—\s*(?=\S)", "em dash: use a full stop, a comma or a colon"),
    (r"\bnot (?:just|only|merely|simply)\b[^.;!?]{1,80}?\bbut\b", "\"not only X but Y\": say Y, or both in a plain sentence"),
    (r"\bnot about\b[^.;!?]{1,60}?(?:,? but\b|[.;,:] ?it(?:['’]s| is) )", "\"not X but Y\": say only Y"),
    (r"\b(?:is|was)(?:n['’]t| not) (?:about|just|only|merely|simply|an?) [^.;!?]{1,60}?[.;,:] ?(?:it|this|that)(?:['’]s| is| was) ",
     "\"it isn't X, it's Y\": say only Y"),
    (r"\b(?:could|may|might|can) (?:potentially|possibly|perhaps)\b|\b(?:potentially|possibly|perhaps) (?:could|may|might)\b",
     "two hedges on one claim: keep one"),
    # filler
    (r"\bit(?:['’]s| is) (?:worth noting|important to note|worth mentioning)\b", "filler: start with the fact itself"),
    (r"\b(?:needless to say|at the end of the day|when all is said and done|that being said|in today['’]s (?:fast|digital|rapidly|competitive)[\w-]*"
     r"|in an era of|here['’]s the thing|let that sink in|at its core|in conclusion)\b", "filler: leave it out"),
    (r"\b(?:studies show|experts agree|it is widely (?:known|believed|accepted))\b", "no source: name the study or the person, or leave it out"),
    # stock words
    (r"\b(?:delv(?:e|es|ing)|utili[sz](?:e|es|ed|ing))\b", "stock word: use the everyday word, such as \"look at\" or \"use\""),
    (r"\bleverag(?:es|ing)\b|\b(?:to|can|will|could|should|we|they|and) leverage\b(?! ratio)", "stock word: write \"use\""),
    (r"\brobust(?:ly|ness)?\b(?! (?:to|against|standard|regression|estimat))", "vague praise: " + FACT),
    (r"\b(?:seamless(?:ly)?|cutting[- ]edge|best[- ]in[- ]class|world[- ]class|groundbreaking|game[- ]chang(?:er|ers|ing)|transformative|holistic(?:ally)?)\b",
     "vague praise: " + FACT),
    (r"\b(?:crucial(?:ly)?|pivotal|paramount)\b", "says it matters without saying why: give the reason"),
    (r"\bunlock(?:s|ed|ing)? (?:\w+ ){0,2}?(?:potential|value|growth|opportunit(?:y|ies)|revenue|efficienc(?:y|ies)|insights?|possibilities)\b",
     "metaphor: " + FACT),
    (r"\b(?:unleash(?:es|ed|ing)?|supercharg(?:e|es|ed|ing)|empower(?:s|ed|ing)?)\b", "metaphor: " + FACT),
    (r"\b(?:mov(?:e|es|ed|ing) the needle|the backbone of|(?:a|the) cornerstone of|a testament to|low[- ]hanging fruit|tapestry of)\b",
     "metaphor: " + FACT),
    (r"\b(?:myriad|plethora)\b", "stock word: give the number, or write \"many\""),
    (r"\bsynerg(?:y|ies|istic)\b", "stock word: say what the two do better together"),
]
PRAISE = ("simple|easy|fast|quick|intuitive|scalable|reliable|powerful|secure|modern|flexible|efficient|effective|smart|clean|clear|"
          "transparent|innovative|dynamic|sustainable|compelling|engaging|impactful|strategic|agile")
ENGLISH.append((rf"\b(?:{PRAISE}), (?:{PRAISE}),? and (?:{PRAISE})\b", "three praise words in a row: keep the one you can prove"))

ANY_LANGUAGE = [
    (r"\b(?:as an ai(?: language)? (?:model|assistant)|i hope this helps|(?:that['’]s a )?great question!|would you like me to|let me know if you(?:['’]d| would| need| want))",
     "leftover of the chat: delete it"),
    (r"oaicite|contentReference|turn\d+(?:search|view|news)\d+|utm_source=(?:chatgpt|openai|claude|perplexity)[\w.]*", "leftover of a chat tool: delete it"),
    (r"\[(?:insert|your|add|todo|tbd|placeholder|name|company|date|number|xx+)\b[^\]]{0,40}\]|\bTODO\b|\bXX+\b|lorem ipsum", "unfilled placeholder: fill it, or put it in the open questions"),
]
CASE_MATTERS = re.compile(r"\bTODO\b|\bXX+\b")

QUOTED = re.compile(r"\"[^\"]*\"|“[^”]*”|„[^“”]*[“”]|«[^»]*»|(?<!\w)‘[^’]*’(?!\w)|(?<!\w)'[^'\n]+'(?!\w)|`[^`]*`")
LINK = re.compile(r"https?://\S+")
FOREIGN = re.compile(r"[^\W\d_a-zA-Z]")   # a letter that English doesn't use
ENGLISH_WORDS = set("the and of to is are in on for with that this it we they from by an be not has have than as at".split())


def _skipped(key):
    return key in SKIP or key.endswith("_by") or key.endswith("_at")


def texts(data):
    """(where, text) for every text the check may judge."""
    out = []

    def walk(value, where):
        if isinstance(value, str):
            if value.strip():
                out.append((where, value))
        elif isinstance(value, dict):
            for k, v in value.items():
                if not _skipped(k):
                    walk(v, f"{where}.{k}" if where else k)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                walk(v, f"{where}[{i}]")
    walk(data, "")
    return [(w, t) for w, t in out if " " in t.strip()]


def _names(data):
    """Every name in the file as one lower-case text, so a product called Seamless isn't taken for the word."""
    out = []

    def walk(value, key=""):
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, k)
        elif isinstance(value, list):
            for v in value:
                walk(v, key)
        elif isinstance(value, str) and key in NAMES:
            out.append(value)
    walk(data)
    return out


def _share(text):
    words = re.findall(r"[^\W\d_]+", text.lower())
    return (sum(w in ENGLISH_WORDS for w in words) / len(words) if words else 0), len(words)


def _hide(m):
    return "\x00" * len(m.group(0))


def _is_name(text, m, names):
    """Capitals inside a sentence, or a word that a name in the file also has with a capital."""
    word = m.group(0)
    if not word[:1].isupper() or len(word.split()) > 2:
        return False
    before = text[:m.start()].rstrip()
    if before and before[-1] not in ".!?:\n":
        return True
    return any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", n) for n in names)


def find(data):
    """[(where, words, advice)], in the order of the file."""
    all_texts = texts(data)
    names = _names(data)
    lang = str(data.get("lang") or "").lower() if isinstance(data, dict) else ""
    page_english = (not lang or lang.startswith("en")) and _share(" ".join(t for _, t in all_texts))[0] >= 0.12
    out = []
    for where, text in all_texts:
        plain = QUOTED.sub(_hide, text)
        share, count = _share(plain)
        patterns = list(ANY_LANGUAGE)
        if page_english and (share > 0 or (count < 8 and not FOREIGN.search(plain))):
            patterns += ENGLISH
            plain = LINK.sub(lambda m: m.group(0) if "utm_source" in m.group(0) else _hide(m), plain)
        for pattern, advice in patterns:
            for m in re.finditer(pattern, plain, re.I):
                if CASE_MATTERS.fullmatch(m.group(0).upper()) and not m.group(0).isupper():
                    continue
                if (pattern, advice) in ENGLISH and _is_name(plain, m, names):
                    continue
                start, end = max(0, m.start() - 25), min(len(text), m.end() + 25)
                snippet = ("…" if start else "") + " ".join(text[start:end].split()) + ("…" if end < len(text) else "")
                out.append((where, snippet, advice))
                break   # one line per pattern and text is enough to send you there
    return out


def report(data):
    """Lines to print. Always at least one, so it shows that the check ran."""
    found, count = find(data), len(texts(data))
    if not found:
        return [f"{count} text{'s' if count != 1 else ''} checked, no stock phrases found"]
    lines = [f"{where}: \"{words}\" ({advice})" for where, words, advice in found]
    return lines + [f"{len(found)} place{'s' if len(found) != 1 else ''} in {count} texts. Rewrite these before the final page, and keep every number, name, source "
                    "and quote. If the words are the user's own or the right term, leave them"]


def main(argv):
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as fh:
        data = json.load(fh)
    for line in report(data):
        print("writing note:", line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
