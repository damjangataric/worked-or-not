import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(REPO, "worked-or-not", "scripts")
sys.path.insert(0, SCRIPTS)
import measure as M  # noqa: E402
import tables as X  # noqa: E402

DAYS = [dt.date(2027, 3, 1) + dt.timedelta(weeks=i) for i in range(16)]


def table(text, **kw):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "export.csv")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return X.Table(path, **kw)


def export(value=lambda w, a: 10 if w >= 8 and a == "A" else 15, areas="ABCD", days=DAYS, n=100):
    return "week,area,cases,bad\n" + "".join(f"{d},{a},{n},{value(w, a)}\n" for w, d in enumerate(days) for a in areas)


def draft(**check):
    c = {"launch": "2027-04-26", "before": ["2027-03-01", "2027-04-25"], "after": ["2027-04-26", "2027-06-20"], "period_column": "week", "group_column": "area",
         "launch_group": ["A"], "comparison_group": ["B", "C", "D"], "design": "comparison", "chosen": "volunteered", "definition_changes": []}
    c.update(check)
    c = {k: v for k, v in c.items() if v is not None}
    return {"check": c, "causes": [], "measures": [{"id": "bad", "name": "Bad ones", "role": "target", "target_set": "before-launch", "kind": "share",
                                                    "count": "bad", "of": "cases", "better": "lower", "target": 12}]}


def run(d, text, seen="nothing"):
    M.lock(d, seen, on="2027-06-22")
    lines = M.run(d, [table(text)])
    return d["measures"][0]["result"], lines


class Lock(unittest.TestCase):
    def test_no_results_without_a_lock(self):
        with self.assertRaisesRegex(ValueError, "isn't locked"):
            M.run(draft(), [table(export())])

    def test_nothing_moves_after_the_lock(self):
        for change in (lambda d: d["measures"][0].update(target=16), lambda d: d["check"].update(before=["2027-04-05", "2027-04-25"]),
                       lambda d: d["check"].update(comparison_group=["B"])):
            d = draft()
            run(d, export())
            change(d)
            with self.assertRaisesRegex(ValueError, "changed after it was locked"):
                M.run(d, [table(export())])

    def test_locking_again_needs_a_reason_and_leaves_a_trace(self):
        d = draft()
        run(d, export())
        d["measures"][0]["target"] = 16
        with self.assertRaisesRegex(ValueError, "--reason"):
            M.lock(d, "all")
        M.lock(d, "all", "Typing mistake in the target", on="2027-06-23")
        self.assertEqual(d["check"]["changes"], [{"on": "2027-06-23", "what": ["measures[0].target"], "why": "Typing mistake in the target", "after_results": True, "words_only": False}])
        self.assertNotIn("answers", d)
        self.assertNotIn("result", d["measures"][0])

    def test_a_label_is_free_and_a_confirmation_is_no_change(self):
        d = draft(definition_changes="unknown")
        run(d, export())
        d["measures"][0].update(name="Better name", chart_title="Better title", note="A note")
        self.assertEqual(M.lock(d, "all"), "already locked, nothing changed")
        d["check"]["definition_changes"] = []
        M.lock(d, "all", "The analyst confirmed that counting didn't change")
        self.assertTrue(d["check"]["changes"][0]["words_only"])
        # opening the data between two locks doesn't turn the first one into a check made with the results in view
        self.assertEqual(d["check"]["locked"]["seen"], "nothing")
        d["check"]["after"][1] = d["check"]["after"][1][:-2] + "01"
        M.lock(d, "all", "Shorter")
        self.assertEqual([x["words_only"] for x in d["check"]["changes"]], [True, False])
        self.assertTrue(all(x["after_results"] for x in d["check"]["changes"]))

    def test_percent_is_no_unit_for_a_total(self):
        d = draft()
        d["measures"][0].update(kind="total", value="bad", on="change", unit="%")
        self.assertTrue(any("gets its % sign by itself" in x for x in M.problems(d)))

    def test_what_a_check_needs(self):
        for change, text in ((dict(launch=None), "launch"), (dict(comparison_group=None), "comparison_group"), (dict(chosen=None), "how the launch group was picked"),
                             (dict(definition_changes=None), "definition_changes"), (dict(before=["2027-03-01", "2027-05-01"]), "before the launch"),
                             (dict(comparison_group=["A", "B"]), "can't be in"), (dict(design="guess"), "design")):
            self.assertIn(text, "\n".join(M.problems(draft(**change))), change)
        self.assertEqual(M.problems(draft()), [])

    def test_look_shows_no_results(self):
        text = "\n".join(M.look(table(export(lambda w, a: 37))))
        self.assertIn("'bad'", text)
        self.assertNotIn("37", text)

    def test_look_finds_gaps_and_running_totals(self):
        days = DAYS[:5] + DAYS[7:]
        self.assertIn("weeks missing: 2027-04-05, 2027-04-12", "\n".join(M.look(table(export(days=days)))))
        rising = "week,total\n" + "".join(f"{d},{100 + 7 * i}\n" for i, d in enumerate(DAYS))
        self.assertIn("running total", "\n".join(M.look(table(rising))))


class Answers(unittest.TestCase):
    def test_numbers_by_hand(self):
        r, _ = run(draft(), export())
        self.assertEqual((r["value"], r["before"], r["n"]), (10.0, 15.0, 800))
        self.assertEqual(r["counts"], {"after": [80, 800], "before": [120, 800]})
        self.assertAlmostEqual(r["effect"]["value"], -5.0)
        self.assertEqual(r["comparison"]["before"], 15.0)
        self.assertEqual((r["answer"], r["cause"], r["weeks"]), ("reached-close", "likely", [8, 8]))

    def test_daily_and_weekly_rows_agree(self):
        weekly, _ = run(draft(), export())
        text = "week,area,cases,bad\n" + "".join(f"{d + dt.timedelta(days=i)},{a},20,{(2 if w >= 8 and a == 'A' else 3)}\n"
                                                 for w, d in enumerate(DAYS) for i in range(5) for a in "ABCD")
        daily, _ = run(draft(), text)
        for key in ("value", "low", "high", "before", "effect", "weeks"):
            self.assertEqual(daily[key], weekly[key], key)

    def test_one_row_per_case(self):
        d = draft(group_column=None, launch_group=None, comparison_group=None, chosen=None, design="before-after")
        d["measures"][0].update(count="late", of="rows")
        text = "week,late\n" + "".join(f"{d_},{'yes' if i % 10 == 0 else 'no'}\n" for d_ in DAYS for i in range(20))
        r, _ = run(d, text)
        self.assertEqual((r["value"], r["n"], r["cause"]), (10.0, 160, "cant-tell"))

    def test_a_season_in_both_groups_is_taken_out(self):
        r, _ = run(draft(), export(lambda w, a: 90 if w >= 8 else 150, n=1000))
        self.assertEqual(r["effect"]["value"], 0)
        self.assertEqual(r["cause"], "unlikely")

    def test_worse_than_the_comparison(self):
        r, _ = run(draft(), export(lambda w, a: 30 if w >= 8 and a == "A" else 15))
        self.assertEqual((r["answer"], r["cause"]), ("missed", "unlikely"))

    def test_caps(self):
        self.assertEqual(run(draft(chosen="bad-numbers"), export())[0]["cause"], "possible")
        self.assertEqual(run(draft(chosen="unknown"), export())[0]["cause"], "possible")
        d = draft()
        d["causes"] = [{"cause": "Another launch", "found": "yes", "affects": "launch", "meaning": "x"}]
        self.assertEqual(run(d, export())[0]["cause"], "possible")
        d["causes"][0]["affects"] = "both"
        self.assertEqual(run(d, export())[0]["cause"], "likely")
        one = [{"what": "New tracking", "affects": "launch"}]
        self.assertEqual(run(draft(definition_changes=one), export())[0]["cause"], "cant-tell")

    def test_groups_that_drifted_before(self):
        r, _ = run(draft(), export(lambda w, a: 30 - 3 * w if a == "A" and w < 8 else 9 if a == "A" else 15, n=400))
        self.assertEqual(r["drift"], "yes")
        self.assertNotIn(r["cause"], ("yes", "likely"))

    def test_target_set_after_the_results(self):
        d = draft()
        d["measures"][0]["target_set"] = "after-results"
        self.assertEqual(run(d, export())[0]["answer"], "no-target")
        d = draft()
        d["measures"][0]["target"] = None
        self.assertEqual(run(d, export())[0]["answer"], "no-target")

    def test_too_early_and_missing_weeks(self):
        self.assertEqual(run(draft(), export(days=DAYS[:12]))[0]["answer"], "too-early")
        holes = DAYS[:9] + DAYS[12:]
        r, _ = run(draft(), export(days=holes))
        self.assertEqual(r["answer"], "cant-tell")
        self.assertIn("3 of 8 weeks", r["answer_why"])

    def test_few_cases(self):
        d = draft()
        r, _ = run(d, export(lambda w, a: 1 if w % 8 == 0 else 0, n=3))
        self.assertEqual((r["answer"], r["cause"]), ("cant-tell", "cant-tell"))
        self.assertEqual(d["series"]["bad"]["launch"][0][1:], [None, None])   # weeks about three people are not saved

    def test_a_limit_near_the_edge(self):
        d = draft(group_column=None, launch_group=None, comparison_group=None, chosen=None, design="before-after")
        d["measures"].append(dict(d["measures"][0], id="wrong", name="Wrong place", role="limit", target=5))
        text = "week,cases,bad\n" + "".join(f"{x},50,{k}\n" for x, k in zip(DAYS[8:], (2, 1, 3, 1, 2, 2, 1, 2)))
        run(d, text)
        self.assertEqual(d["answers"]["limits"], "cant-rule-out")

    def orders(self, weekly, **change):
        d = draft(group_column=None, launch_group=None, comparison_group=None, chosen=None, design="before-after")
        d["measures"][0] = dict({"id": "o", "name": "Orders", "role": "target", "target_set": "before-launch", "kind": "total", "value": "orders",
                                 "better": "higher", "target": 10, "on": "change"}, **change)
        return run(d, "week,orders\n" + "".join(f"{x},{v}\n" for x, v in zip(DAYS, weekly) if v is not None))[0]

    def test_a_full_count_is_a_fact(self):
        rising = [100] * 8 + [100, 110, 120, 125, 130, 135, 140, 150]
        r = self.orders(rising)
        self.assertEqual((r["answer"], r["low"], r["full_count"], r["cause"]), ("reached", None, True, "cant-tell"))
        self.assertEqual(self.orders(rising, target=30)["answer"], "missed")
        self.assertEqual(self.orders(rising, role="target", target=26.25)["answer"], "reached")   # exactly on the target

    def test_missing_weeks_leave_room(self):
        r = self.orders([100] * 8 + [90, 110, 120, None, 130, 120, 110, 100])
        self.assertEqual((r["missing"], r["answer"]), (1, "reached-close"))
        self.assertAlmostEqual(r["low"], (780 + 90) / 8 - 100)
        self.assertAlmostEqual(r["high"], (780 + 130) / 8 - 100)
        self.assertEqual(self.orders([100] * 8 + [150, 150, 150, None, 150, 150, 150, 150])["answer"], "reached")

    def test_totals_ignore_group_size(self):
        d = draft()
        d["measures"][0] = {"id": "o", "name": "Orders", "role": "target", "target_set": "before-launch", "kind": "total", "value": "orders", "better": "higher",
                            "target": 10, "on": "change"}
        text = "week,area,orders\n" + "".join(f"{x},{a},{round(size * (1.2 if w >= 8 else 1) * (1.1 if a == 'A' and w >= 8 else 1)) + w % 2}\n"
                                              for w, x in enumerate(DAYS) for a, size in (("A", 1000), ("B", 5000), ("C", 4000), ("D", 3000)))
        r, _ = run(d, text)
        self.assertAlmostEqual(r["value"], 32, delta=0.5)
        self.assertAlmostEqual(r["effect"]["value"], 10, delta=0.5)

    def test_a_week_with_a_missing_area_is_no_drop(self):
        d = draft(launch_group=["A", "B"], comparison_group=["C", "D"])
        d["measures"][0] = {"id": "o", "name": "Orders", "role": "target", "target_set": "before-launch", "kind": "total", "value": "bad", "better": "higher", "target": 5}
        lines = [x for x in export(lambda w, a: 100 + w % 3).splitlines() if not x.startswith(f"{DAYS[10]},B")]
        r, notes = run(d, "\n".join(lines))
        self.assertGreater(r["value"], 200)
        self.assertTrue(any("part of a group is missing" in n for n in notes))

    def test_repeated_rows_count_once(self):
        text = export()
        r, notes = run(draft(), text + text.splitlines()[-4] + "\n")
        self.assertEqual(r["n"], 800)
        self.assertTrue(any("counted once" in n for n in notes))

    def test_last_year_as_comparison(self):
        old = [x - dt.timedelta(days=364) for x in DAYS]
        d = draft(group_column=None, launch_group=None, comparison_group=None, chosen=None, design="last-year")
        text = "week,cases,bad\n" + "".join(f"{x},400,{60 if w < 8 else 50}\n" for w, x in enumerate(old)) + "".join(f"{x},400,{60 if w < 8 else 30}\n" for w, x in enumerate(DAYS))
        r, _ = run(d, text)
        self.assertEqual((r["effect"]["value"], r["cause"]), (-5.0, "possible"))

    def test_a_target_per_month_against_weeks(self):
        d = draft(group_column=None, launch_group=None, comparison_group=None, chosen=None, design="before-after")
        d["measures"][0] = {"id": "c", "name": "Calls", "role": "target", "target_set": "before-launch", "kind": "total", "value": "calls", "better": "lower", "target": 1000, "per": "month"}
        r, _ = run(d, "week,calls\n" + "".join(f"{x},{400 if w < 8 else 200}\n" for w, x in enumerate(DAYS)))
        self.assertAlmostEqual(r["value"], 200 * 30.4375 / 7, places=3)
        self.assertEqual(r["answer"], "reached")

    def test_monthly_rows_and_a_split_launch_month(self):
        d = draft(launch="2027-04-15", before=["2027-01-01", "2027-04-14"], after=["2027-04-15", "2027-07-31"], group_column=None, launch_group=None,
                  comparison_group=None, chosen=None, design="before-after")
        r, notes = run(d, "week,cases,bad\n" + "".join(f"2027-0{m}-01,500,{75 if m < 5 else 50}\n" for m in range(1, 8)))
        self.assertEqual((r["period"], r["weeks"]), ("month", [3, 3]))
        self.assertTrue(any("days from before and after" in n for n in notes))

    def test_helpful_errors(self):
        d = draft()
        d["measures"][0]["of"] = "all of them"
        M.lock(d, "nothing")
        with self.assertRaisesRegex(ValueError, "no file has the column 'all of them'.*week, area, cases, bad"):
            M.run(d, [table(export())])
        d = draft()
        d["measures"][0].update(count="cases", of="bad")
        M.lock(d, "nothing")
        with self.assertRaisesRegex(ValueError, "right way round"):
            M.run(d, [table(export())])


class CommandLine(unittest.TestCase):
    def test_from_look_to_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            state, data = os.path.join(tmp, "result.json"), os.path.join(tmp, "export.csv")
            with open(state, "w", encoding="utf-8") as fh:
                json.dump(draft(), fh)
            with open(data, "w", encoding="utf-8") as fh:
                fh.write(export())

            def call(*args):
                return subprocess.run([sys.executable, os.path.join(SCRIPTS, "measure.py"), *args], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(call("look", data).returncode, 0)
            refused = call("run", state, data)
            self.assertEqual(refused.returncode, 1)
            self.assertIn("isn't locked", refused.stderr)
            self.assertEqual(call("lock", state, "--seen", "nothing").returncode, 0)
            done = call("run", state, data)
            self.assertIn("Reached, but close. 10%", done.stdout)
            self.assertIn("Suggested next step: Keep", done.stdout)


if __name__ == "__main__":
    unittest.main()
