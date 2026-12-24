#!/usr/bin/env python3
"""Write the exports for the test cases in worked-or-not/evals. Paperkite, a shop for printed cards, is made up, and so is every number.

Each launch has a true effect that is set here and never written in the export. TRUTH says what it is, and
tests/test_cases.py checks that the scripts come to the right answer.

Usage: python tools/make_test_data.py [folder]
"""
import csv
import datetime as dt
import math
import os
import random
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVALS = os.path.join(REPO, "worked-or-not", "evals")
COUNTRIES = ["Austria", "Belgium", "Denmark", "France", "Germany", "Italy", "Poland", "Spain"]

TRUTH = {
    "works": "The preview lifts finished orders by 5 points. Real effect.",
    "season-trap": "Gift wrap changes nothing. Everybody buys more before Christmas.",
    "worst-shops": "The new shelf layout changes nothing. The two shops had a bad spell and recovered.",
    "few-customers": "The reorder button helps a little (3 points), but eleven customers can't show it.",
    "limit-close": "7% of the cards are printed wrong. The limit is 5%. 298 cards aren't enough to see it.",
    "counting-changed": "The new search changes nothing. The app started to count bots differently in launch week.",
    "clear-miss": "The loyalty points change nothing, and the target is far away.",
    "users-look-better": "Saving a card for later changes nothing. People who use it were better customers before.",
}


def binomial(r, n, p):
    return min(n, max(0, round(r.gauss(n * p, math.sqrt(n * p * (1 - p)))))) if n * p > 20 else sum(r.random() < p for _ in range(n))


def weeks(start, n):
    return [start + dt.timedelta(weeks=i) for i in range(n)]


def share_rows(r, areas, launched, start, n, launch_week, cases, base, effect=0.0, season=lambda w: 0.0, area=None):
    area = area or {a: r.gauss(0, 0.01) for a in areas}
    rows = []
    for w, day in enumerate(weeks(start, n)):
        for a in areas:
            c = max(1, round(r.gauss(cases, 0.05 * cases)))
            p = base + area[a] + season(w) + (effect if a in launched and w >= launch_week else 0)
            rows.append((day, a, c, binomial(r, c, min(0.98, max(0.005, p)))))
    return rows


def works(r):
    rows = share_rows(r, COUNTRIES, ["Austria", "Belgium", "Denmark"], dt.date(2026, 7, 6), 16, 8, 900, 0.31, 0.05, lambda w: 0.001 * w)
    return {"checkout-by-week.csv": [["Week", "Country", "Checkouts started", "Orders finished"]] + [[d.strftime("%d.%m.%Y"), *x] for d, *x in rows]}


def season_trap(r):
    out = [["week", "orders", "orders_with_gift_wrap"]]
    for w, day in enumerate(weeks(dt.date(2026, 9, 7), 14)):
        n = round(4000 * (1 + 0.06 * max(0, w - 6)) * (1 + r.gauss(0, 0.03)))
        out.append([day.isoformat(), n, round(n * 0.18) if w >= 8 else 0])
    return {"orders.csv": out}


def worst_shops(r):
    shops = ["Shop 01", "Shop 02", "Shop 03", "Shop 04", "Shop 05", "Shop 06", "Shop 07", "Shop 08"]
    rows = []
    for w, day in enumerate(weeks(dt.date(2026, 6, 1), 16)):
        for s in shops:
            n = max(1, round(r.gauss(420, 20)))
            dip = -0.055 if s in ("Shop 03", "Shop 06") and w < 8 else 0   # the bad spell
            rows.append([day.isoformat(), s, n, binomial(r, n, 0.27 + dip)])
    return {"shops.csv": [["week_start", "shop", "visitors", "buyers"]] + rows}


def few_customers(r):
    firms = [f"Customer {x}" for x in "ABCDEFGHIJK"]
    out = [["month", "customer", "orders", "reorders"]]
    for m in range(8):
        for f in firms:
            n = r.randint(1, 4)
            out.append([f"2026-{m + 3:02d}", f, n, binomial(r, n, 0.35 + (0.03 if m >= 4 else 0))])
    return {"business-customers.csv": out}


def limit_close(r):
    out, left, wrong = [["week", "foil cards printed", "printed wrong"]], 298, 11
    days = weeks(dt.date(2026, 10, 5), 6)
    for i, day in enumerate(days):
        n = left if i == 5 else 50
        k = [2, 1, 3, 1, 2, 2][i]
        left -= n
        wrong -= k
        out.append([day.isoformat(), n, k])
    assert not wrong and not left
    return {"foil-cards.csv": out}


def counting_changed(r):
    rows = []
    for w, day in enumerate(weeks(dt.date(2026, 6, 29), 16)):
        for platform, n0 in (("App", 5200), ("Website", 7400)):
            n = round(r.gauss(n0, 0.03 * n0))
            p = 0.62 + (0.06 if platform == "App" and w >= 8 else 0)
            rows.append([day.isoformat(), platform, n, binomial(r, n, p)])
    notes = ("# Release notes, app 7.0 (24 August 2026)\n\n- New search: results while you type, only in the app for now\n"
             "- Analytics: visits from bots are no longer counted in the app. The website follows in January\n- Fixed: dark mode on older phones\n")
    return {"searches.csv": [["week", "platform", "searches", "searches with a click"]] + rows, "release-notes.md": notes}


def clear_miss(r):
    names = ["Ana Lindqvist", "Bo Achterberg", "Cleo Marchetti", "Dov Rasmussen", "Esra Polat", "Finn Okafor"]
    rows = []
    for w, day in enumerate(weeks(dt.date(2026, 5, 4), 16)):
        for c in COUNTRIES[:6]:
            n = round(r.gauss(700, 30))
            who = r.choice(names)
            rows.append([day.strftime("%d/%m/%Y"), c, n, binomial(r, n, 0.2), who, who.lower().replace(" ", ".") + "@paperkite.example"])
    return {"repeat-orders.csv": [["Paperkite reporting: repeat orders"], ["Week starting", "Country", "Customers", "Ordered again", "Account manager", "Contact email"]] + rows}


def users_look_better(r):
    out = [["week", "used_save_for_later", "customers", "ordered"]]
    for w, day in enumerate(weeks(dt.date(2026, 7, 6), 14)):
        for used, n0, p in (("yes", 600, 0.44), ("no", 5400, 0.21)):
            if used == "yes" and w < 6:
                continue
            n = round(r.gauss(n0, 0.05 * n0))
            out.append([day.isoformat(), used, n, binomial(r, n, p)])
    return {"save-for-later.csv": out}


MAKERS = {"works": works, "season-trap": season_trap, "worst-shops": worst_shops, "few-customers": few_customers, "limit-close": limit_close,
          "counting-changed": counting_changed, "clear-miss": clear_miss, "users-look-better": users_look_better}


def files():
    return {case: make(random.Random(f"paperkite {case}")) for case, make in MAKERS.items()}


def main(folder=EVALS):
    for case, found in files().items():
        at = os.path.join(folder, case, "files")
        os.makedirs(at, exist_ok=True)
        for name, content in found.items():
            with open(os.path.join(at, name), "w", newline="", encoding="utf-8") as fh:
                if isinstance(content, str):
                    fh.write(content)
                else:
                    csv.writer(fh, lineterminator="\n").writerows(content)
    print(f"wrote {len(MAKERS)} cases to {folder}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
