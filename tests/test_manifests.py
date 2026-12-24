import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
import build_release  # noqa: E402


class ManifestTests(unittest.TestCase):
    def test_versions_agree(self):
        found = build_release.versions()
        self.assertEqual(len(set(found.values())), 1, found)

    def test_changelog_has_current_version(self):
        version = next(iter(build_release.versions().values()))
        self.assertTrue(build_release.notes(version).strip())

    def test_skill_package_excludes_evals(self):
        import tempfile
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            path = build_release.build_skill(tmp)
            names = zipfile.ZipFile(path).namelist()
        self.assertIn("worked-or-not/SKILL.md", names)
        self.assertFalse(any("/evals/" in n for n in names))


if __name__ == "__main__":
    unittest.main()
