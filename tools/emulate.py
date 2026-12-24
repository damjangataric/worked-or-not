#!/usr/bin/env python3
"""Test the maths on made-up launches whose true effect is known. No real company data exists behind any of this.

Each launch gets a made-up export and goes through the skill's own scripts (lock, then run). The skill never sees the truth.
Then its answers are compared with it. "Naive" is what a plain look at before and after would say.

Usage: python tools/emulate.py [--launches 400] [--markdown]
"""
import argparse
import csv
import datetime as dt
import math
import multiprocessing
import os
import random
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "worked-or-not", "scripts"))
import measure as M  # noqa: E402
import result as R  # noqa: E402
import tables as X  # noqa: E402

START, WEEKS, LAUNCH = dt.date(2026, 3, 2), 16, 8
AREAS = ["Ash", "Birch", "Cedar", "Dell", "Elm", "Fern"]

BASE = dict(kind="share", effect=0.0, season=0.0, drift=0.0, wobble=0.004, spread=0.012, n=155, design="comparison", chosen="convenience",
            pick="first", missing=0, counting=0.0, declared=True, areas=6)
CASES = [
    ("The change works, and clearly reaches the target", dict(effect=-0.055), "real"),
    ("The change works, but only half as well as promised", dict(effect=-0.02), "real"),
    ("The change works, and a bad season hides it", dict(effect=-0.045, season=0.04), "real"),
    ("The change does nothing, and a good season reaches the target", dict(season=-0.055), "none"),
    ("The change does nothing, and nothing else happens", dict(), "none"),
    ("The change makes it worse", dict(effect=0.04), "harm"),
    ("Does nothing, launched in the areas with the worst numbers, and they say so", dict(pick="worst", chosen="bad-numbers", n=60, wobble=0.02), "none"),
    ("Does nothing, launched in the areas with the worst numbers, and nobody says so", dict(pick="worst", n=60, wobble=0.02), "none"),
    ("Does nothing, and every area drifts its own way", dict(drift=0.02), "none"),
    ("Does nothing, good season, no group to compare with", dict(season=-0.055, design="before-after"), "none"),
    ("Works, but no group to compare with", dict(effect=-0.055, design="before-after"), "real"),
    ("Works, but only a handful of cases", dict(effect=-0.055, n=1.2), "real"),
    ("Does nothing, only a handful of cases", dict(n=1.2), "none"),
    ("Works, but three of eight weeks after the launch are missing", dict(effect=-0.055, missing=3), "real"),
    ("Does nothing, but counting changed in one group, and they say so", dict(counting=-0.05), "none"),
    ("Does nothing, but counting changed in one group, and nobody says so", dict(counting=-0.05, declared=False), "none"),
    ("Bookings: works, 12% more", dict(kind="total", effect=0.12), "real"),
    ("Bookings: does nothing, high season brings 25% more", dict(kind="total", season=0.25), "none"),
    ("Bookings: does nothing, and every area drifts its own way", dict(kind="total", drift=0.06), "none"),
    ("Chance decided who got it, and it works", dict(effect=-0.055, design="random", chosen="random"), "real"),
    ("Chance decided who got it, and it does nothing", dict(design="random", chosen="random"), "none"),
    ("Does nothing, good season, compared with last year", dict(season=-0.055, design="last-year"), "none"),
]


def binomial(r, n, p):
    if n * p > 30 and n * (1 - p) > 30:
        return min(n, max(0, round(r.gauss(n * p, math.sqrt(n * p * (1 - p))))))
    return sum(r.random() < p for _ in range(n))


def launch(r, o):
    """One made-up launch: (rows of the export, launch areas, true value after the launch)."""
    total = o["kind"] == "total"
    base = {a: (200 if total else 0.145) * (1 + r.gauss(0, 0.05)) if total else max(0.05, 0.145 + r.gauss(0, o["spread"])) for a in AREAS}
    # a temporary wobble per area before the launch is what "bad numbers" often are
    early = {a: r.gauss(0, o["wobble"]) for a in AREAS}
    late = {a: r.gauss(0, o["drift"]) for a in AREAS}
    chosen = AREAS[:2]
    if o["pick"] == "worst":
        chosen = sorted(AREAS, key=lambda a: -(base[a] + early[a]))[:2]
    if o["design"] == "random":
        chosen = r.sample(AREAS, 3)
    rows, truth, cases = [], 0.0, 0
    years = (1, 0) if o["design"] == "last-year" else (0,)
    for back in years:
        for w in range(WEEKS):
            day = START + dt.timedelta(weeks=w) - dt.timedelta(days=364 * back)
            after = w >= LAUNCH
            season = o["season"] * min(1, max(0, (w - 5) / 5))
            shock = r.gauss(0, 0.03 if total else 0.004)
            for a in AREAS:
                on = after and a in chosen and not back
                if total:
                    x = base[a] * (1 + season) * (1 + shock) * (1 + (late[a] if after else 0)) * (1 + (o["effect"] if on else 0))
                    rows.append([day.isoformat(), a, round(x * (1 + r.gauss(0, 0.06)))])
                    continue
                n = max(0, round(r.gauss(o["n"], max(0.7, 0.06 * o["n"]))))
                true = base[a] + season + shock + (late[a] if after else early[a]) + (o["effect"] if on else 0)
                true = min(0.9, max(0.005, true))
                if on:
                    truth += n * true
                    cases += n
                seen = max(0.0, true + (o["counting"] if on else 0))
                if not (o["missing"] and on and w in (10, 12, 13)):
                    rows.append([day.isoformat(), a, n, binomial(r, n, seen)])
    return rows, chosen, 100 * truth / cases if cases else None


def judge(o, rows, chosen, folder):
    """Send one export through the skill's scripts."""
    path = os.path.join(folder, "export.csv")
    total = o["kind"] == "total"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([["week", "area", "bookings"] if total else ["week", "area", "deliveries", "failed"]] + rows)
    day = lambda w: (START + dt.timedelta(days=7 * w)).isoformat()  # noqa: E731
    end = lambda w: (START + dt.timedelta(days=7 * w - 1)).isoformat()  # noqa: E731
    check = {"launch": day(LAUNCH), "before": [day(0), end(LAUNCH)], "after": [day(LAUNCH), end(WEEKS)], "period_column": "week",
             "group_column": "area", "launch_group": sorted(chosen), "comparison_group": sorted(a for a in AREAS if a not in chosen),
             "design": o["design"], "chosen": o["chosen"], "definition_changes": []}
    if o["design"] in ("before-after", "last-year"):
        del check["comparison_group"]
    if o["counting"] and o["declared"]:
        check["definition_changes"] = [{"what": "counting", "affects": "launch"}]
    m = {"id": "main", "name": "Main", "role": "target", "target_set": "before-launch"}
    m.update({"kind": "total", "value": "bookings", "better": "higher", "target": 10, "on": "change"} if total else
             {"kind": "share", "count": "failed", "of": "deliveries", "better": "lower", "target": 10})
    d = {"check": check, "measures": [m]}
    M.lock(d, "nothing", on="2026-06-22")
    M.run(d, [X.Table(path)])
    return d


def one_case(job):
    i, launches, seed = job
    name, change, truth = CASES[i]
    with tempfile.TemporaryDirectory() as folder:
        o, r = dict(BASE, **change), random.Random(seed * 1000 + i)
        n = {k: 0 for k in ("yes", "likely", "possible", "cant-tell", "unlikely", "naive", "covered", "with_range", "wrong_target", "sure_target", "do_more")}
        for _ in range(launches):
            rows, chosen, true = launch(r, o)
            d = judge(o, rows, chosen, folder)
            res = d["measures"][0]["result"]
            n[res["cause"]] += 1
            n["do_more"] += R.suggest(d)[0] == "do-more"
            value, before = res.get("value"), res.get("before")
            if o["kind"] == "total":
                n["naive"] += value is not None and value >= 10
                real = 100 * o["effect"]
            else:
                n["naive"] += value is not None and before is not None and value <= 10 and value < before
                real = 100 * o["effect"]
                if res["answer"] in ("reached", "missed") and not o["counting"]:
                    n["sure_target"] += 1
                    n["wrong_target"] += (res["answer"] == "reached") != (true <= 10)
            if res.get("effect"):
                n["with_range"] += 1
                n["covered"] += res["effect"]["low"] <= real <= res["effect"]["high"]
    return name, truth, n


def emulate(launches, seed=7):
    with multiprocessing.Pool() as pool:
        return pool.map(one_case, [(i, launches, seed) for i in range(len(CASES))], chunksize=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--launches", type=int, default=400, help="made-up launches per case")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args()
    res = emulate(a.launches)
    p = lambda x, of=a.launches: f"{100 * x / of:.0f}%" if of else "-"  # noqa: E731
    head = ["Made-up launch", "Before and after alone: \"it worked\"", "Yes or Likely", "Possible", "Can't tell", "Unlikely", "Suggests Do more", "Range holds the true effect"]
    if a.markdown:
        print("| " + " | ".join(head) + " |\n|" + "---|" * len(head))
    for name, truth, n in res:
        row = [name, p(n["naive"]), p(n["yes"] + n["likely"]), p(n["possible"]), p(n["cant-tell"]), p(n["unlikely"]), p(n["do_more"]), p(n["covered"], n["with_range"])]
        print("| " + " | ".join(row) + " |" if a.markdown else f"{name[:78]:80}" + "".join(f"{x:>7}" for x in row[1:]))
    none = [n for name, t, n in res if t != "real" and "nobody says so" not in name]
    sure, wrong = sum(n["sure_target"] for *_, n in res), sum(n["wrong_target"] for *_, n in res)
    print(f"\nTarget answers without \"but close\": {sure}, of which wrong: {wrong} ({p(wrong, sure)})")
    credit = sum(n["yes"] + n["likely"] for n in none)
    print(f"Changes that did nothing or harm, called Yes or Likely: {credit} of {len(none) * a.launches} ({p(credit, len(none) * a.launches)}), "
          "without the two cases where somebody kept quiet about something")
    more = sum(n["do_more"] for n in none)
    print(f"Of the same launches, Do more was suggested for {more} ({p(more, len(none) * a.launches)})")


if __name__ == "__main__":
    main()
