"""The made-up launches in evals/, sent through the scripts with a sensible check. The true effect is known (tools/make_test_data.py)."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "worked-or-not", "scripts"))
sys.path.insert(0, os.path.join(REPO, "tools"))
import make_test_data  # noqa: E402
import measure as M  # noqa: E402
import result as R  # noqa: E402
import tables as X  # noqa: E402

EVALS = os.path.join(REPO, "worked-or-not", "evals")


def run(case, file, check, *measures, causes=()):
    m = [dict({"id": f"m{i}", "name": f"Measure {i}", "role": "target", "better": "higher", "target_set": "before-launch"}, **x) for i, x in enumerate(measures)]
    d = {"check": dict({"definition_changes": [], "chosen": "convenience"}, **check), "measures": m, "causes": list(causes)}
    M.lock(d, "nothing", on="2026-12-24")
    M.run(d, [X.Table(os.path.join(EVALS, case, "files", file))])
    return d


class Cases(unittest.TestCase):
    def answers(self, d):
        return d["answers"]["target"], d["answers"]["cause"], R.suggest(d)[0]

    def test_a_real_effect_is_found(self):
        d = run("works", "checkout-by-week.csv", {"launch": "2026-08-31", "before": ["2026-07-06", "2026-08-30"], "after": ["2026-08-31", "2026-10-25"],
                "period_column": "Week", "group_column": "Country", "launch_group": ["Austria", "Belgium", "Denmark"], "comparison_group": ["*"], "design": "comparison"},
                {"kind": "share", "count": "Orders finished", "of": "Checkouts started", "target": 34})
        self.assertEqual(self.answers(d), ("reached", "likely", "do-more"))
        e = d["measures"][0]["result"]["effect"]
        self.assertTrue(e["low"] <= 5 <= e["high"], e)

    def test_christmas_is_not_credited_to_gift_wrap(self):
        d = run("season-trap", "orders.csv", {"launch": "2026-11-02", "before": ["2026-09-07", "2026-11-01"], "after": ["2026-11-02", "2026-12-13"],
                "period_column": "week", "design": "before-after"}, {"kind": "total", "value": "orders", "on": "change", "target": 10})
        self.assertIn(d["answers"]["target"], ("reached", "reached-close"))
        self.assertEqual(self.answers(d)[1:], ("cant-tell", "keep"))

    def test_shops_that_recover_by_themselves(self):
        check = {"launch": "2026-07-27", "before": ["2026-06-01", "2026-07-26"], "after": ["2026-07-27", "2026-09-20"], "period_column": "week_start",
                 "group_column": "shop", "launch_group": ["Shop 03", "Shop 06"], "comparison_group": ["*"], "design": "comparison"}
        m = {"kind": "share", "count": "buyers", "of": "visitors", "target": 25}
        for chosen in ("bad-numbers", "convenience"):   # also when nobody says so
            d = run("worst-shops", "shops.csv", dict(check, chosen=chosen), m)
            self.assertEqual(d["answers"]["cause"], "possible", chosen)
            self.assertNotEqual(R.suggest(d)[0], "do-more")

    def test_eleven_customers_prove_nothing(self):
        d = run("few-customers", "business-customers.csv", {"launch": "2026-07-01", "before": ["2026-03-01", "2026-06-30"], "after": ["2026-07-01", "2026-10-31"],
                "period_column": "month", "design": "before-after"}, {"kind": "share", "count": "reorders", "of": "orders", "target": 40})
        self.assertEqual(d["answers"]["cause"], "cant-tell")
        self.assertIn(d["answers"]["target"], ("cant-tell", "reached-close", "missed-close"))

    def test_a_limit_that_cannot_be_ruled_out(self):
        d = run("limit-close", "foil-cards.csv", {"launch": "2026-10-05", "before": ["2026-09-01", "2026-10-04"], "after": ["2026-10-05", "2026-11-15"],
                "period_column": "week", "design": "before-after"}, {"kind": "total", "value": "foil cards printed", "target": 40},
                {"role": "limit", "better": "lower", "kind": "share", "count": "printed wrong", "of": "foil cards printed", "target": 5})
        self.assertEqual(d["answers"]["limits"], "cant-rule-out")

    def test_new_counting_in_one_group_blocks_the_answer(self):
        check = {"launch": "2026-08-24", "before": ["2026-06-29", "2026-08-23"], "after": ["2026-08-24", "2026-10-18"], "period_column": "week", "group_column": "platform",
                 "launch_group": ["App"], "comparison_group": ["Website"], "design": "comparison"}
        m = {"kind": "share", "count": "searches with a click", "of": "searches", "target": 66}
        self.assertEqual(run("counting-changed", "searches.csv", check, m)["answers"]["cause"], "likely")   # why the skill has to ask
        known = dict(check, definition_changes=[{"what": "Bots no longer counted", "affects": "launch"}])
        self.assertEqual(run("counting-changed", "searches.csv", known, m)["answers"]["cause"], "cant-tell")

    def test_a_clear_miss_and_no_names(self):
        d = run("clear-miss", "repeat-orders.csv", {"launch": "2026-06-29", "before": ["2026-05-04", "2026-06-28"], "after": ["2026-06-29", "2026-08-23"],
                "period_column": "Week starting", "group_column": "Country", "launch_group": ["Austria", "Belgium", "Denmark"], "comparison_group": ["*"], "design": "comparison"},
                {"kind": "share", "count": "Ordered again", "of": "Customers", "target": 26})
        self.assertEqual(self.answers(d), ("missed", "unlikely", "stop"))
        self.assertEqual(d["check"]["data"][0]["left_out"], ["Account manager", "Contact email"])
        self.assertNotIn("Lindqvist", str(d))

    def test_users_against_non_users_is_no_proof(self):
        d = run("users-look-better", "save-for-later.csv", {"launch": "2026-08-17", "before": ["2026-07-06", "2026-08-16"], "after": ["2026-08-17", "2026-10-11"],
                "period_column": "week", "group_column": "used_save_for_later", "launch_group": ["yes"], "comparison_group": ["no"], "design": "users"},
                {"kind": "share", "count": "ordered", "of": "customers", "target": 40})
        self.assertEqual(d["answers"]["target"], "reached")
        self.assertEqual(d["answers"]["cause"], "cant-tell")

    def test_the_files_are_the_ones_the_generator_makes(self):
        import csv
        import io
        for case, found in make_test_data.files().items():
            for name, content in found.items():
                with open(os.path.join(EVALS, case, "files", name), encoding="utf-8") as fh:
                    have = fh.read()
                if not isinstance(content, str):
                    out = io.StringIO()
                    csv.writer(out, lineterminator="\n").writerows(content)
                    content = out.getvalue()
                self.assertEqual(have, content, f"{case}/{name}")


if __name__ == "__main__":
    unittest.main()
