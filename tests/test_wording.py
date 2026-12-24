import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(REPO, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
    SKILL = os.path.join(REPO, json.load(fh)["name"])
SCRIPT = os.path.join(SKILL, "scripts", "wording.py")
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import wording as W  # noqa: E402

# enough plain English for the check to know the language of the page
PAGE = {"summary": "The parcels arrive in the morning and most of them are left with a neighbour. We have not tested it."}


def hits(text, **extra):
    return [f for f in W.find({**PAGE, "why": text, **extra}) if f[0] == "why"]


class Caught(unittest.TestCase):
    def test_obvious_patterns(self):
        for text in (
            "Track is the core — everything else runs on it.",
            "It is not just a map but a promise.",
            "This isn't a feature, it's a new way to work.",
            "It's not about speed, but trust.",
            "The change could potentially save two trips.",
            "It's worth noting that most calls come on Monday.",
            "At the end of the day, couriers decide.",
            "Studies show that people prefer one choice.",
            "We leverage the data from Route.",
            "The team will utilise the old map.",
            "Robust growth in the mountain villages.",
            "A seamless handover to the courier.",
            "Timing is crucial for the launch.",
            "The beta unlocks new revenue in two valleys.",
            "This will move the needle for Track.",
            "The page is fast, simple and reliable.",
            "I hope this helps! Billy answers in 2 seconds.",
            "Revenue grew in [insert number] shops.",
            "Growth is 38% in Q1 citeturn0search1",
        ):
            self.assertEqual(len(hits(text)), 1, text)

    def test_leftovers_in_any_language(self):
        self.assertTrue(W.find({"lang": "de", "summary": "Der Umsatz steigt um 38 % [insert source]."}))


class LeftAlone(unittest.TestCase):
    def test_ordinary_sentences(self):
        for text in (
            "It works on open roads, not on closed ones.",
            "The address was not changed, but the parcel arrived.",
            "People unlock the locker with a code.",
            "The result is robust to leaving out one valley.",
            "The leverage ratio stays under 2.",
            "Rate value, usability and feasibility.",
            "Track, Route and Connect share one map.",
            "Pickup is open 9–17 – also on Saturday.",
            "Couriers may arrive late. It could snow.",
            "Bring the to-do list from March.",
            "The customer journey starts in Track.",
            "The test harness replays 600 deliveries.",
        ):
            self.assertEqual(hits(text), [], text)

    def test_quoted_words(self):
        for text in ('Support wrote "this is a game-changer — really".', "One shop called it “seamless”.", "Ein Kunde: „robust und einfach“ in the survey.",
                     "They call it 'crucial' in every review.", "Le client dit « seamless » and we agree."):
            self.assertEqual(hits(text), [], text)

    def test_names(self):
        self.assertEqual(hits("We buy the flags from Unleash and keep them."), [])
        self.assertEqual(hits("Seamless grew 12% in a year.", products=[{"name": "Seamless"}]), [])
        self.assertEqual(len(hits("Seamless handover to the courier.")), 1)

    def test_fields_that_are_not_ours_to_reword(self):
        text = "A robust and seamless game-changer — crucial for us."
        for data in ({"evidence": [{"source": text}]}, {"title": text}, {"company": text}, {"decider": text}, {"measures": [{"promise": text}]},
                     {"check": {"agreed": [{"text": text}]}}, {"revisit": {"previous": {"summary": text}}},
                     {"failure_modes": [{"examples": [{"quote": text, "asked": text}]}]}, {"fixed": {"by": text}}):
            self.assertEqual(W.find({**PAGE, **data}), [], data)

    def test_other_languages(self):
        for text in ("Der Dienst ist robust und die Lösung hält auch im Winter stand.", "Маршрут — это план, который курьер получает утром.",
                     "Le délai est crucial pour les clients — surtout en hiver."):
            self.assertEqual(W.find({"summary": text, "reasons": [{"text": text}]}), [], text)
            self.assertEqual(W.find({**PAGE, "why": text}), [], text)


class Report(unittest.TestCase):
    def test_always_says_that_it_ran(self):
        self.assertEqual(W.report(PAGE), ["1 text checked, no stock phrases found"])

    def test_says_where_and_what_to_keep(self):
        out = W.report({**PAGE, "reasons": [{"text": "All is well in Track."}, {"text": "A robust 38% in the last year."}]})
        self.assertTrue(out[0].startswith("reasons[1].text:"))
        self.assertIn("keep every number", out[-1])

    def test_only_reads(self):
        data = {**PAGE, "why": "A robust plan — for the winter."}
        before = copy.deepcopy(data)
        W.report(data)
        self.assertEqual(data, before)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            p = subprocess.run([sys.executable, SCRIPT, path], stdout=subprocess.PIPE, universal_newlines=True, encoding="utf-8",
                               env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            self.assertEqual(p.returncode, 0)
            self.assertEqual(p.stdout.count("writing note:"), 3)
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), text)


class Examples(unittest.TestCase):
    def test_our_own_examples_are_clean(self):
        for root, _, files in os.walk(os.path.join(REPO, "examples")):
            for f in files:
                if f.endswith(".json"):
                    with open(os.path.join(root, f), encoding="utf-8") as fh:
                        self.assertEqual(W.find(json.load(fh)), [], f)


if __name__ == "__main__":
    unittest.main()
