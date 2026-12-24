import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "worked-or-not", "scripts"))
import measure as M  # noqa: E402
import result as R  # noqa: E402
import tables as X  # noqa: E402

EXAMPLE = os.path.join(REPO, "examples", "new-delivery-address-in-track")


def sample():
    return R.load(os.path.join(EXAMPLE, "result.json"))


def answers(target, cause, limits="none", others=()):
    d = {"answers": {"main": "a", "target": target, "cause": cause, "limits": limits},
         "measures": [{"id": "a", "name": "A", "role": "target", "result": {"answer": target}}]
         + [{"id": f"o{i}", "name": f"O{i}", "role": "target", "result": {"answer": x}} for i, x in enumerate(others)]}
    return R.suggest(d)[0]


class Example(unittest.TestCase):
    def test_the_example_is_what_the_scripts_make_of_its_files(self):
        d, again = sample(), sample()
        for m in again["measures"]:
            del m["result"]
        files = ["address-changes.csv", "courier-days.csv", "deliveries.csv"]
        M.run(again, [X.Table(os.path.join(EXAMPLE, f)) for f in files])
        self.assertEqual(d["answers"], again["answers"])
        self.assertEqual([m["result"] for m in d["measures"]], [m["result"] for m in again["measures"]])
        self.assertEqual(R.check(again), [])
        self.assertEqual(R.notes(again), [])

    def test_other_skills_do_not_take_it_for_a_decision(self):
        d = sample()
        self.assertFalse({"verdict", "failure_modes", "products"} & set(d))


class Check(unittest.TestCase):
    def test_hand_edited_numbers_are_refused(self):
        for change in (lambda d: d["measures"][0]["result"].update(value=8.0), lambda d: d["answers"].update(cause="yes"),
                       lambda d: d["series"]["failed"]["launch"][0].__setitem__(1, 1)):
            d = sample()
            change(d)
            self.assertIn("changed by hand", R.check(d)[0])

    def test_a_target_moved_after_the_lock_is_refused(self):
        d = sample()
        d["measures"][0]["target"] = 12
        self.assertIn("changed after it was locked (measures[0].target)", R.check(d)[0])

    def test_another_call_needs_a_reason(self):
        d = sample()
        d["next"].update(call="keep", why_different="")
        self.assertIn("the numbers point to Fix", R.check(d)[0])
        d["next"]["why_different"] = "The team is busy until September."
        self.assertEqual(R.check(d), [])

    def test_do_more_needs_a_cause(self):
        d = sample()
        d["answers"]["cause"] = "possible"
        d["seal"] = M.seal(d)
        d["next"].update(call="do-more", why_different="The CEO likes it")
        self.assertTrue(any(p.startswith("Do more needs") for p in R.check(d)))

    def test_tested_needs_a_group_without_the_change(self):
        d = sample()
        d["check"]["design"] = "before-after"
        d["check"].pop("locked")
        M.lock(d, "nothing")
        M.run(d, [X.Table(os.path.join(EXAMPLE, f)) for f in ("address-changes.csv", "courier-days.csv", "deliveries.csv")])
        self.assertTrue(any("strength 4" in p for p in R.check(d)))

    def test_a_rough_page_needs_little(self):
        d = sample()
        d.update(status="rough", causes=[], reasons=[], evidence=[], gaps=[], worth={}, cause_evidence=[])
        d["next"] = {"call": "fix"}
        for m in d["measures"]:
            m.pop("evidence", None)
        d["check"].pop("locked")
        M.lock(d, "nothing")
        M.run(d, [X.Table(os.path.join(EXAMPLE, f)) for f in ("address-changes.csv", "courier-days.csv", "deliveries.csv")])
        self.assertEqual(R.check(d), [])
        d["status"] = "draft"
        self.assertEqual(len(R.check(d)), 3)

    def test_a_number_from_nowhere_is_pointed_out(self):
        d = sample()
        d["summary"] = "Failed first tries fell by 31%."
        self.assertIn("summary says 31%", R.notes(d)[0])

    def test_the_next_decision_needs_numbers_and_dates(self):
        d = sample()
        d["next"].update(then=[{"if": "Most of the gain is left", "do": "Do more: roll out"}, {"if": "Under 5 in 100", "do": "Fix: repair it"}], limits_agreed_by=None)
        d["next"]["steps"][0].pop("by")
        d["check_again"] = None
        notes, gaps = "\n".join(R.notes(d)), "\n".join(t for t, _ in R.all_gaps(d))
        for text in ("without a number: Most of the gain is left", "Is the middle covered?", "are a proposal"):
            self.assertIn(text, notes)
        self.assertIn("By when the next steps are done and we check again.", gaps)
        self.assertIn("Whether the limits for the next decision are right.", gaps)
        d["status"] = "final"
        self.assertTrue(any("limits_agreed_by" in x for x in R.check(d)))

    def test_guesses_and_long_summaries_are_pointed_out(self):
        d = sample()
        d["causes"][2]["meaning"] = "The new check should lower their result."
        d["check"]["definition_changes"] = []
        d["summary"] = "Up 6.0 points. " + "word " * 60
        notes = "\n".join(R._wording(d))
        for text in ("what should have happened", "is another launch", "Keep it to two or three sentences", "summary says 6.0"):
            self.assertIn(text, notes)

    def test_when_the_gain_is_gone(self):
        m = {"kind": "share", "better": "higher", "result": {"value": 36.0, "cause": "likely", "effect": {"value": 4.9, "low": 3.6, "high": 6.2}}}
        self.assertAlmostEqual(R.gain_is_gone(m), 13.6, places=1)
        m["result"]["cause"] = "possible"
        self.assertIsNone(R.gain_is_gone(m))

    def test_a_target_mostly_reached_by_something_else(self):
        m = {"id": "a", "name": "A", "role": "target", "better": "higher", "kind": "total",
             "result": {"answer": "reached", "promised_gain": 10, "effect": {"value": 3, "low": 1, "high": 5}}}
        d = {"answers": {"main": "a", "target": "reached", "cause": "likely", "limits": "none"}, "measures": [m]}
        self.assertEqual(R.suggest(d)[0], "keep")
        m["result"]["effect"]["value"] = 8
        self.assertEqual(R.suggest(d)[0], "do-more")

    def test_a_cause_added_later_asks_for_a_new_run(self):
        d = sample()
        d["causes"][3].update(found="yes", affects="launch")
        self.assertIn("run measure.py run again", R.notes(d)[0])


class NextStep(unittest.TestCase):
    def test_table(self):
        for args, call in ((("reached", "likely"), "do-more"), (("reached", "yes", "cant-rule-out"), "measure-first"), (("reached", "likely", "none", ("missed",)), "fix"),
                           (("reached-close", "likely"), "keep"), (("reached", "cant-tell"), "keep"), (("reached", "unlikely"), "fix"), (("missed", "likely"), "fix"),
                           (("missed", "unlikely"), "stop"), (("missed-close", "cant-tell"), "fix"), (("missed", "cant-tell"), "stop"), (("cant-tell", "cant-tell"), "measure-first"),
                           (("too-early", "cant-tell"), "measure-first"), (("no-target", "likely"), "keep"), (("reached", "yes", "hit"), "stop")):
            self.assertEqual(answers(*args), call, args)

    def test_every_answer_leads_somewhere(self):
        for t in ("reached", "reached-close", "missed-close", "missed", "cant-tell", "too-early", "no-target"):
            for c in R.CAUSE:
                for x in ("none", "hit", "not-hit", "cant-rule-out", "cant-tell", "too-early"):
                    call = answers(t, c, x)
                    self.assertIn(call, R.CALL)
                    if call == "do-more":
                        self.assertIn(c, ("yes", "likely"))


class Worth(unittest.TestCase):
    def test_numbers_by_hand(self):
        d = sample()
        v = R.worth(d)
        r = d["measures"][0]["result"]
        year = 2497 / 8 * 52
        self.assertEqual(v["answer"], "not-yet")
        self.assertEqual(v["rows"][0]["units"][0], R.rounded(year * -r["effect"]["value"] / 100))
        self.assertEqual(v["rows"][0]["value"][0], R.rounded(year * -r["effect"]["value"] / 100 * 14))
        self.assertLess(v["rows"][0]["value"][1], v["rows"][0]["value"][0])

    def test_unknown_stays_unknown(self):
        for change in (dict(unit_value=None), dict(said_by="")):
            d = sample()
            d["worth"].update(change)
            self.assertEqual((R.worth(d)["answer"], R.worth(d)["rows"]), ("unknown", []))
        d = sample()
        d["measures"][0]["result"]["cause"] = "possible"
        self.assertIn("can't say that the change caused", R.worth(d)["why"])

    def test_against_the_cost_of_a_week(self):
        d = sample()
        for cost, answer in ((50, "yes"), (5000, "no"), (900, "close")):
            d["worth"]["team_week_cost"] = cost
            self.assertEqual(R.worth(d)["answer"], answer, cost)

    def test_totals_count_only_the_extra_part(self):
        m = {"id": "o", "role": "target", "kind": "total", "on": "change", "better": "higher",
             "result": {"value": 32, "level": 1320.0, "weeks": [8, 8], "period": "week", "cause": "likely", "effect": {"value": 10, "low": 5, "high": 15}}}
        d = {"measures": [m], "answers": {"main": "o"}, "worth": {"unit": "order", "unit_value": 1, "said_by": "Finance"}}
        self.assertEqual(R.worth(d)["rows"][0]["units"][0], R.rounded(1320 * 52 * (1 - 1 / 1.1)))


class Words(unittest.TestCase):
    def test_numbers(self):
        share, avg, total = {"kind": "share"}, {"kind": "average", "unit": "min"}, {"kind": "total"}
        self.assertEqual(R.show(share, 9.451), "9.5%")
        self.assertEqual(R.show(share, 10.0), "10%")
        self.assertEqual(R.show(share, 1.0, change=True), "1 point")
        self.assertEqual(R.show(avg, 6.1), "6 min")
        self.assertEqual(R.show({"kind": "average", "unit": "€", "decimals": 2}, 6.1), "€6.10")
        self.assertEqual(R.show(total, 1234.4), "1,234")
        self.assertEqual(R.show(total, 9.75, change=True), "9.8%")

    def test_sharing(self):
        d = sample()
        self.assertEqual(R.sharing_flags(d), [])
        d["reasons"][0]["text"] = "Call ina@vertigoat.example, the team underperformed."
        d["check"].update(group_column="customer", launch_group=["Blue Lantern"])
        flags = "\n".join(R.sharing_flags(d))
        for word in ("email address", "performance", "Blue Lantern"):
            self.assertIn(word, flags)


if __name__ == "__main__":
    unittest.main()
