import json
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(REPO, "worked-or-not")


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


class SkillFileTests(unittest.TestCase):
    def test_frontmatter(self):
        head = read("worked-or-not", "SKILL.md").split("\n---", 1)[0]
        self.assertIn("name: worked-or-not", head)
        desc = re.search(r"^description: (.+)$", head, re.M).group(1)
        self.assertLessEqual(len(desc), 1024)
        self.assertNotRegex(desc, r"[<>]")

    def test_referenced_files_exist(self):
        for name in ["SKILL.md"] + [os.path.join("references", f) for f in os.listdir(os.path.join(SKILL, "references"))]:
            for ref in set(re.findall(r"`((?:references|scripts|assets)/[\w./-]+\.\w+)`", read("worked-or-not", name))):
                self.assertTrue(os.path.exists(os.path.join(SKILL, ref)), f"{name}: {ref}")

    def test_bundled_example_matches_repo_example(self):
        self.assertEqual(json.loads(read("worked-or-not", "assets", "example-result.json")), json.loads(read("examples", "new-delivery-address-in-track", "result.json")))

    def test_every_field_used_is_documented(self):
        text = read("worked-or-not", "references", "fields.md")
        d = json.loads(read("examples", "new-delivery-address-in-track", "result.json"))
        for part in (d, d["check"], d["measures"][0], d["worth"], d["next"]):
            for key in part:
                self.assertRegex(text, rf"`{key}`", key)

    def test_unreleased_skills_are_not_linked(self):
        for root, _, files in os.walk(REPO):
            if ".git" in root.split(os.sep):
                continue
            for f in files:
                if f.endswith((".md", ".html")):
                    with open(os.path.join(root, f), encoding="utf-8") as fh:
                        self.assertNotIn("github.com/damjangataric/ship-ai" + "-or-not", fh.read(), f)


if __name__ == "__main__":
    unittest.main()
