#!/usr/bin/env python3
"""Build the release file worked-or-not.skill (the skill folder, without evals). Also checks that the version
agrees everywhere, and prints the CHANGELOG section for a version.

Usage:
  python tools/build_release.py [-o dist/]           build worked-or-not.skill
  python tools/build_release.py --check-version 0.1.0 fail unless plugin.json, marketplace.json, SKILL.md and CITATION.cff say 0.1.0
  python tools/build_release.py --notes 0.1.0         print that version's CHANGELOG section (release notes)
"""
import argparse
import json
import os
import re
import sys
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(REPO, "worked-or-not")
SKIP_DIRS = {"evals", "__pycache__"}


def build_skill(out_dir):
    path = os.path.join(out_dir, "worked-or-not.skill")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(SKILL):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for fn in sorted(files):
                if fn.endswith(".pyc") or fn == ".DS_Store":
                    continue
                full = os.path.join(root, fn)
                z.write(full, os.path.join("worked-or-not", os.path.relpath(full, SKILL)))
    return path


def versions():
    def load(*parts):
        with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
            return json.load(fh)
    found = {".claude-plugin/plugin.json": load(".claude-plugin", "plugin.json")["version"]}
    market = load(".claude-plugin", "marketplace.json")
    found[".claude-plugin/marketplace.json"] = next(p["version"] for p in market["plugins"] if p["name"] == "worked-or-not")
    with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as fh:
        head = fh.read().split("\n---", 1)[0]
    m = re.search(r'^\s+version:\s*"?([^"\s]+)"?\s*$', head, re.M)
    found["worked-or-not/SKILL.md metadata.version"] = m.group(1) if m else None
    with open(os.path.join(REPO, "CITATION.cff"), encoding="utf-8") as fh:
        m = re.search(r"^version:\s*\"?([^\"\s]+)", fh.read(), re.M)
    found["CITATION.cff"] = m.group(1) if m else None
    return found


def notes(version):
    with open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8") as fh:
        text = fh.read()
    m = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|^\[\d|\Z)", text, re.M | re.S)
    if not m:
        sys.exit(f"CHANGELOG.md has no section for {version}")
    return m.group(1).strip() + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-o", "--out", default=os.path.join(REPO, "dist"))
    ap.add_argument("--check-version")
    ap.add_argument("--notes")
    a = ap.parse_args()
    if a.check_version:
        found = versions()
        wrong = {k: v for k, v in found.items() if v != a.check_version}
        for k, v in found.items():
            print(f"  {k}: {v}")
        if wrong:
            sys.exit(f"version mismatch: expected {a.check_version} everywhere")
        print(f"version {a.check_version} agrees everywhere")
        return
    if a.notes:
        sys.stdout.write(notes(a.notes))
        return
    os.makedirs(a.out, exist_ok=True)
    for p in (build_skill(a.out),):
        print(f"wrote {p} ({os.path.getsize(p) // 1024} KB)")


if __name__ == "__main__":
    main()
