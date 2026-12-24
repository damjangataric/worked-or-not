import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "worked-or-not", "scripts"))
import start  # noqa: E402

DECISION = {"title": "Reroute your own parcel (sample)", "level": "epic", "date": "2026-12-16", "verdict": {"call": "build-smaller"},
            "next": {"metrics": [{"metric": "Failed first tries", "target": "Under 15% (today 23%)", "by": "End of February"},
                                 {"metric": "Courier calls", "target": "Under 1,000 a month (today ~1,900)", "by": "End of March"}],
                     "kill_criteria": ["More than 5% of changed parcels end up in the wrong place", "Billy names a time for a closed road"]}}


class Sentences(unittest.TestCase):
    def test_targets(self):
        for text, want in (("Under 15% (today 23%)", dict(target=15, before=23, better="lower", percent=True)),
                           ("At least 20%", dict(target=20, better="higher", percent=True)),
                           ("Revenue reaches €7M (today €5M)", dict(target=7e6, before=5e6, better="higher", percent=False)),
                           ("Shops leaving in a year fall from 17% to 10%", dict(target=10, before=17, better="lower", percent=True)),
                           ("+10% orders", dict(target=10, better="higher", percent=True, on="change")),
                           ("People like it", {})):
            self.assertEqual(start.read_target(text), want, text)


class Files(unittest.TestCase):
    def call(self, j, *args):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = os.path.join(tmp, "in.json"), os.path.join(tmp, "result.json")
            with open(src, "w", encoding="utf-8") as fh:
                json.dump(j, fh)
            text, err = StringIO(), StringIO()
            with redirect_stdout(text), redirect_stderr(err):
                code = start.main([src, "-o", out, *args])
            if code:
                return code, err.getvalue()
            with open(out, encoding="utf-8") as fh:
                return json.load(fh), text.getvalue()

    def test_a_build_or_not_decision(self):
        d, text = self.call(DECISION)
        a, calls, wrong, billy = d["measures"]
        self.assertEqual((a["target"], a["better"], a["kind"], a["role"]), (15, "lower", "share", "target"))
        self.assertEqual((calls["kind"], calls["per"]), ("total", "month"))
        self.assertEqual((wrong["target"], wrong["better"], wrong["role"]), (5, "lower", "limit"))
        self.assertIsNone(billy["target"])
        self.assertIn("confirm:", text)
        self.assertEqual(d["title"], "Reroute your own parcel")
        self.assertNotIn("locked", d["check"])

    def test_a_portfolio_needs_the_product(self):
        j = {"title": "Next year", "products": [{"name": "Track", "must_show": {"measure": "Revenue reaches €7M (today €5M)", "by": "2028-03-31"}}, {"name": "Route"}]}
        self.assertIn("--product: Track", self.call(j)[1])
        self.assertEqual(self.call(j, "--product", "track")[0]["measures"][0]["target"], 7e6)

    def test_anything_else(self):
        self.assertIn("result already", self.call({"kind": "worked-or-not"})[1])
        self.assertIn("read it yourself", self.call({"a": 1})[1])


if __name__ == "__main__":
    unittest.main()
