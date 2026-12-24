import math
import os
import random
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "worked-or-not", "scripts"))
import stats as S  # noqa: E402


class Published(unittest.TestCase):
    """Against published examples, so the maths isn't only checked by itself."""

    def test_wilson_ranges_from_newcombe_1998(self):
        # Newcombe, Statistics in Medicine 17 (1998), table I, method 3
        for k, n, low, high in ((81, 263, 0.2553, 0.3662), (15, 148, 0.0624, 0.1605), (0, 20, 0.0, 0.1611), (1, 29, 0.0061, 0.1718)):
            got = S.wilson(k, n)
            self.assertAlmostEqual(got[0], low, 4)
            self.assertAlmostEqual(got[1], high, 4)

    def test_t_table(self):
        for df, t in ((1, 12.706), (10, 2.228), (30, 2.042), (60, 2.000), (120, 1.980)):
            self.assertAlmostEqual(S.t95(df), t, 2)
        self.assertGreater(S.t95(7.5), S.t95(8))

    def test_difference_of_shares_by_hand(self):
        change, v = S.share_change([(30, 100)], [(45, 100)], 1.0)
        self.assertAlmostEqual(change, 0.15)
        self.assertAlmostEqual(math.sqrt(v), math.sqrt(0.3 * 0.7 / 100 + 0.45 * 0.55 / 100), 2)


class Behaviour(unittest.TestCase):
    def test_jumpy_weeks_widen_the_range(self):
        calm, jumpy = [(20, 100)] * 8, [(5, 100), (35, 100)] * 4
        self.assertEqual(S.dispersion([calm]), 1.0)
        self.assertGreater(S.dispersion([jumpy]), 5)
        a, b = S.wilson(160, 800), S.wilson(160, 800, S.dispersion([jumpy]))
        self.assertGreater(b[1] - b[0], 2 * (a[1] - a[0]))

    def test_independent_weeks_are_not_called_related(self):
        r = random.Random(3)
        got = [S.autocorrelation([[r.gauss(0, 1) for _ in range(8)] for _ in range(2)]) for _ in range(400)]
        self.assertLess(S.mean(got), 0.2)
        line = [list(range(8)), list(range(8))]
        self.assertGreater(S.autocorrelation(line), 0.5)

    def test_areas_that_drift_add_noise(self):
        self.assertEqual(S.area_noise([(0.01, 0.0001), (0.011, 0.0001), (0.009, 0.0001)]), 0.0)
        self.assertGreater(S.area_noise([(0.1, 0.0001), (-0.1, 0.0001), (0.0, 0.0001)]), 0.005)
        self.assertEqual(S.area_noise([(0.1, 0.0), (-0.1, 0.0)]), 0.0)

    def test_nothing_varies(self):
        self.assertEqual(S.level_change([5, 5, 5], [6, 6, 6])[:2], (1, 0.0))


if __name__ == "__main__":
    unittest.main()
