import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "worked-or-not", "scripts"))
import render as V  # noqa: E402
import result as R  # noqa: E402
import theme as T  # noqa: E402
from test_measure import draft, export, run  # noqa: E402
from test_result import EXAMPLE, sample  # noqa: E402


def page(d, **kw):
    return V.render(d, T.default(), **kw)


def small(d, text):
    """A rough page from a small check."""
    run(d, text)
    call = R.suggest(d)[0]
    d.update(kind="worked-or-not", title="Test", question="Did it work?", date="2027-06-22", summary="A summary.", status="rough", next={"call": call})
    return d


class Page(unittest.TestCase):
    def test_three_answers_and_the_next_step(self):
        html = page(sample())
        for text in ("Reached, but close", "Likely", "Not yet", "9.5% against a target of at most 10%", "1 of 2 targets reached", "Probably from our change", "\u22122.7 points",
                     "€6,200", "€730 to €12,000", "Locked on 22 Jun 2027. The team already knew some of the results.", "Example page: all numbers are made up"):
            self.assertIn(text, html)
        self.assertLess(html.index("Fix</span>"), html.index('id="promise"'))

    def test_every_link_has_a_place(self):
        html = page(sample())
        ids = set(re.findall(r'id="([^"]+)"', html))
        for ref in re.findall(r'href="#([^"]+)"', html):
            self.assertIn(ref, ids)

    def test_text_is_escaped(self):
        d = sample()
        d["summary"] = "<script>alert(1)</script>"
        self.assertNotIn("<script>alert(1)", page(d))

    def test_nothing_from_outside(self):
        self.assertEqual(re.findall(r'(?:src|href)="https?://[^"]+"', page(sample())), [])

    def test_a_result_without_comparison(self):
        d = draft(group_column=None, launch_group=None, comparison_group=None, chosen=None, design="before-after")
        html = page(small(d, export()))
        self.assertIn("We only have before and after", html)
        self.assertNotIn("Probably from our change", html)
        self.assertIn("Not known", html)
        self.assertIn("Don&#x27;t decide on it yet", html)

    def test_too_early_no_target_and_small_groups(self):
        import test_measure
        self.assertIn("Too early", page(small(draft(), export(days=test_measure.DAYS[:12]))))
        d = draft()
        d["measures"][0]["target"] = None
        self.assertIn("No target set", page(small(d, export())))
        html = page(small(draft(), export(lambda w, a: 1 if w % 8 == 0 else 0, n=3)))
        self.assertIn("fewer than 10 cases", html)

    def test_totals_are_shown_against_their_own_start(self):
        d = draft()
        d["measures"][0] = {"id": "o", "name": "Orders", "role": "target", "target_set": "before-launch", "kind": "total", "value": "bad", "better": "higher", "target": 5, "on": "change"}
        html = page(small(d, export(lambda w, a: 100 + w % 3 + (20 if w >= 8 and a == "A" else 0))))
        self.assertIn("average before launch = 100", html)

    def test_a_changed_check_and_another_call_show(self):
        d = sample()
        d["check"]["changes"] = [{"on": "2027-06-23", "what": ["x"], "why": "Wrong column", "after_results": True}]
        d["next"].update(call="keep", why_different="The team is busy until September.")
        html = page(d)
        self.assertIn("changed after the results were known. Wrong column.", html)
        self.assertIn("The numbers alone point to Fix. We chose Keep: the team is busy until September.", html)

    def test_a_corrected_label_is_no_warning(self):
        d = sample()
        d["check"]["changes"] = [{"on": "2027-06-23", "what": ["check.definition_changes"], "why": "Confirmed", "after_results": True, "words_only": True}]
        html = page(d)
        self.assertNotIn("changed after the results", html)
        self.assertNotIn("This was after the results were known", html)
        self.assertIn("Confirmed.", html)

    def test_the_title_says_what_was_known(self):
        for seen, title in (("nothing", "What we agreed before opening the data"), ("part", "How we checked"), ("all", "How we checked")):
            d = sample()
            d["check"]["locked"]["seen"] = seen
            html = page(d)
            self.assertIn(title, html)
            self.assertEqual("before anyone had seen the results" in html, seen == "nothing")

    def test_a_full_count_shows_no_range(self):
        d = draft(group_column=None, launch_group=None, comparison_group=None, chosen=None, design="before-after")
        d["measures"][0] = {"id": "o", "name": "Orders", "unit": "orders", "role": "target", "target_set": "before-launch", "kind": "total", "value": "orders",
                            "better": "higher", "target": 10, "on": "change"}
        from test_measure import DAYS
        html = page(small(d, "week,orders\n" + "".join(f"{x},{4000 if w < 8 else 5000}\n" for w, x in enumerate(DAYS))))
        self.assertIn("From 4,000 to 5,000 orders a week.", html)
        self.assertNotIn("ikely range", html.split("</style>")[1])
        self.assertNotIn("Everyone", html)

    def test_axis_marks(self):
        self.assertEqual(V.ticks(6.3, 14.9), [6, 8, 10, 12, 14, 16])
        for a, b in ((0, 1), (-3.2, 8), (99.1, 99.9), (0, 0), (1e6, 7e6)):
            marks = V.ticks(a, b)
            self.assertLessEqual(marks[0], a)
            self.assertGreaterEqual(marks[-1], b)
            self.assertLessEqual(len(marks), 12)

    def test_every_look(self):
        d = sample()
        html = V.render(d, T.resolve(look="alpine", company="Blue Lantern"))
        self.assertIn("own-marks", html)
        self.assertNotIn("own-marks\"", page(d))


class Files(unittest.TestCase):
    def call(self, *args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = V.main([*args, "--no-pdf"])
        return code, out.getvalue(), err.getvalue()

    def test_versions_and_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = os.path.join(tmp, "result.json")
            shutil.copy(os.path.join(EXAMPLE, "result.json"), state)
            code, out, _ = self.call(state)
            self.assertEqual(code, 0)
            self.assertTrue(os.path.exists(os.path.join(tmp, "new-delivery-address-in-track-result-v1.html")))
            self.assertIn("brand question:", out)
            self.assertIn("2 open questions", out)
            self.assertIn("nothing changed since v1", self.call(state)[1])
            d = R.load(state)
            d.update(open_questions="no", summary="Changed.")
            with open(state, "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            out = self.call(state, "--default-look")[1]
            self.assertIn("result-v2.html", out)
            self.assertNotIn("open questions note", out)
            self.assertNotIn("brand question", out)

    def test_a_page_with_problems_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = os.path.join(tmp, "result.json")
            d = sample()
            d["measures"][0]["target"] = 12
            with open(state, "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            code, _, err = self.call(state)
            self.assertEqual(code, 1)
            self.assertIn("lock again with --reason", err)
            self.assertEqual(os.listdir(tmp), ["result.json"])


class PdfLayout(unittest.TestCase):
    """Page 1 carries the whole summary, and no box is cut across two pages."""

    def setUp(self):
        with open(os.path.join(REPO, "worked-or-not", "assets", "page.css"), encoding="utf-8") as fh:
            self.css = fh.read().split("@media print {\n  @page")[1]

    def test_summary_cards_print_side_by_side_and_whole(self):
        self.assertRegex(self.css, r"\.page > \.grid2 { display: grid; [^}]*break-inside: avoid; }")

    def test_very_long_cards_print_one_under_the_other(self):
        self.assertEqual(V.grid_class("<li>short</li>", "<li>short</li>"), "grid2")
        self.assertEqual(V.grid_class("<li>short</li>", "<li>" + "long text " * 200 + "</li>"), "grid2 stack")
        self.assertEqual(V.grid_class('<li title="' + "x" * 2000 + '">short</li>'), "grid2")
        self.assertRegex(self.css, r"\.grid2\.stack > \.card { break-inside: avoid;")

    def test_tables_can_break_and_titles_stay_with_what_follows(self):
        self.assertIn(".tablewrap { overflow: visible; }", self.css)
        self.assertRegex(self.css, r"\.part-h, summary, h2, h3[^{]*{ break-after: avoid; }")
        self.assertIn("#gaps { break-before: avoid; break-inside: avoid; }", self.css)

    def test_each_legend_name_stays_with_its_sign(self):
        with open(os.path.join(REPO, "worked-or-not", "assets", "result.css"), encoding="utf-8") as fh:
            self.assertRegex(fh.read(), r"\.lg > span {[^}]*inline-flex")


if __name__ == "__main__":
    unittest.main()
