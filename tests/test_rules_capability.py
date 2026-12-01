import unittest

from machine_log_toolkit.capability import capability
from machine_log_toolkit.rules import we1_range, we_rules

# CL 0, sigma 1. Filler alternates sides inside 1 sigma.
FILL = [0.5 if i % 2 == 0 else -0.5 for i in range(20)]


def run(points):
    return we_rules(points, 0.0, 1.0)


def rules_of(hits, rule):
    return [h for h in hits if h["rule"] == rule]


def flip(points):
    return [-x for x in points]


class TestWE1(unittest.TestCase):
    PTS = FILL[:5] + [3.5] + FILL[:5]

    def test_fires(self):
        self.assertEqual(rules_of(run(self.PTS), "WE1"), [{"rule": "WE1", "index": 6, "side": "upper"}])

    def test_on_limit_is_not_beyond(self):
        self.assertEqual(rules_of(run(FILL[:5] + [3.0] + FILL[:5]), "WE1"), [])

    def test_lower_side(self):
        self.assertEqual(rules_of(run(flip(self.PTS)), "WE1"), [{"rule": "WE1", "index": 6, "side": "lower"}])

    def test_range_panel(self):
        self.assertEqual(we1_range([None, 1.0, 5.0, 3.0], 3.0), [{"rule": "WE1R", "index": 3, "side": None}])


class TestWE2(unittest.TestCase):
    PTS = [0.5, -0.5, 0.0, 2.5, 2.5, -0.5, 0.5, -0.5]

    def test_fires_once_at_later_point(self):
        self.assertEqual(rules_of(run(self.PTS), "WE2"), [{"rule": "WE2", "index": 5, "side": "upper"}])

    def test_near_miss(self):
        self.assertEqual(rules_of(run([0.5, -0.5, 2.5, 1.9, -0.5, 2.5, 0.5]), "WE2"), [])

    def test_lower_side(self):
        self.assertEqual(rules_of(run(flip(self.PTS)), "WE2"), [{"rule": "WE2", "index": 5, "side": "lower"}])


class TestWE3(unittest.TestCase):
    PTS = [0.5, -0.5, 1.5, 1.5, 1.5, 1.5, 0.2, -0.5, 0.5]

    def test_fires_at_fourth_point(self):
        self.assertEqual(rules_of(run(self.PTS), "WE3"), [{"rule": "WE3", "index": 6, "side": "upper"}])

    def test_near_miss(self):
        self.assertEqual(rules_of(run([0.5, -0.5, 1.5, 1.5, 0.5, 1.5, -0.5, 0.5]), "WE3"), [])

    def test_lower_side(self):
        self.assertEqual(rules_of(run(flip(self.PTS)), "WE3"), [{"rule": "WE3", "index": 6, "side": "lower"}])


class TestWE4(unittest.TestCase):
    PTS = [-0.5] + [0.3] * 8 + [-0.5, 0.5]

    def test_fires_once_for_run_of_8(self):
        self.assertEqual(rules_of(run(self.PTS), "WE4"),
                         [{"rule": "WE4", "first_index": 2, "run_length": 8, "side": "upper"}])

    def test_near_miss_7_and_point_on_cl(self):
        self.assertEqual(rules_of(run([-0.5] + [0.3] * 7 + [-0.5]), "WE4"), [])
        self.assertEqual(rules_of(run([0.3] * 4 + [0.0] + [0.3] * 4), "WE4"), [])

    def test_lower_side_long_run_is_one_hit(self):
        hits = rules_of(run(flip([-0.5] + [0.3] * 10 + [-0.5])), "WE4")
        self.assertEqual(hits, [{"rule": "WE4", "first_index": 2, "run_length": 10, "side": "lower"}])


class TestCapability(unittest.TestCase):
    def test_cp_cpk_hand_case(self):
        cap, flags = capability([9.0, 10.0, 11.0, 10.0], 0.5, 8.0, 14.0)
        self.assertAlmostEqual(cap["mean"], 10.0)
        self.assertAlmostEqual(cap["cp"], 6 / 3)
        self.assertAlmostEqual(cap["cpk"], 2 / 1.5)
        self.assertEqual(flags, [])

    def test_pp_differs_with_drift(self):
        drift = [10 + 0.01 * i for i in range(50)]
        cap, _ = capability(drift, 0.01 / 1.128, 9.0, 11.0)
        self.assertLess(cap["pp"], cap["cp"])

    def test_sigma_zero_na(self):
        cap, flags = capability([5.0] * 10, 0.0, 4.0, 6.0)
        self.assertEqual([cap[k] for k in ("cp", "cpk", "pp", "ppk")], [None] * 4)
        self.assertEqual(flags, [])

    def test_cap001(self):
        # Cpk = 0.35 / 0.3 = 1.17
        self.assertEqual(capability([10.0, 10.2, 9.8], 0.1, 9.6, 10.35)[1], ["CAP001"])

    def test_cap002(self):
        self.assertEqual(capability([10.0, 10.2, 9.8], 0.2, 9.6, 10.4)[1], ["CAP002"])

    def test_cap003(self):
        self.assertIn("CAP003", capability([12.0, 12.1, 11.9], 0.1, 9.0, 11.0)[1])

    def test_cpk_at_threshold_is_clean(self):
        cap, flags = capability([10.0, 10.2, 9.8], 0.1, 9.6, 10.6)
        self.assertGreaterEqual(cap["cpk"], 1.33)
        self.assertEqual(flags, [])


if __name__ == "__main__":
    unittest.main()
