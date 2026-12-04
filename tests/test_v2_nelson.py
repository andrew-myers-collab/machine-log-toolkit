import unittest

from helpers2 import Base, PRESSES, SPECS, call
from machine_log_toolkit.rules import nelson_rules, we_rules


def fired(points, rule, cl=0.0, sigma=1.0):
    return [h for h in nelson_rules(points, cl, sigma) if h["rule"] == rule]


class TestNelsonRules(unittest.TestCase):
    def test_nel1_beyond_3_sigma(self):
        self.assertEqual(fired([0, 0.5, -3.5, 0], "NEL1"), [{"rule": "NEL1", "index": 3, "side": "lower"}])
        self.assertEqual(fired([0, 3.0, 0], "NEL1"), [])  # on the limit is not beyond

    def test_nel2_nine_one_side(self):
        self.assertEqual(fired([0.5] * 9, "NEL2"),
                         [{"rule": "NEL2", "first_index": 1, "run_length": 9, "side": "upper"}])
        self.assertEqual(fired([0.5] * 12 + [-0.5], "NEL2")[0]["run_length"], 12)  # once per run

    def test_nel3_six_trending(self):
        self.assertEqual(fired([0, 1, 2, 3, 4, 5], "NEL3", sigma=10),
                         [{"rule": "NEL3", "first_index": 1, "run_length": 6, "side": "rising"}])
        self.assertEqual(fired([0, 1, 2, 3, 4], "NEL3", sigma=10), [])
        self.assertEqual(fired([9, 7, 5, 4, 3, 1], "NEL3", sigma=10)[0]["side"], "falling")
        self.assertEqual(fired([0, 1, 2, 2, 3, 4, 5], "NEL3", sigma=10), [])  # equal step ends a run

    def test_nel4_fourteen_alternating(self):
        pts = [0.5 if i % 2 == 0 else -0.5 for i in range(14)]
        self.assertEqual(fired(pts, "NEL4"),
                         [{"rule": "NEL4", "first_index": 1, "run_length": 14, "side": None}])
        self.assertEqual(fired(pts[:13], "NEL4"), [])

    def test_nel5_two_of_three_beyond_2_sigma(self):
        self.assertEqual(fired([0, 2.5, 0.1, 2.6], "NEL5"), [{"rule": "NEL5", "index": 4, "side": "upper"}])
        self.assertEqual(fired([2.5, 0, -2.5], "NEL5"), [])  # opposite sides

    def test_nel6_four_of_five_beyond_1_sigma(self):
        self.assertEqual(fired([1.5, 1.5, 0, 1.5, 1.5], "NEL6"), [{"rule": "NEL6", "index": 5, "side": "upper"}])
        self.assertEqual(fired([1.5, 1.5, 0, 0, 1.5], "NEL6"), [])

    def test_nel7_fifteen_within_1_sigma(self):
        pts = [0.3 if i % 2 == 0 else -0.2 for i in range(15)]
        self.assertEqual(fired(pts, "NEL7"),
                         [{"rule": "NEL7", "first_index": 1, "run_length": 15, "side": None}])
        self.assertEqual(fired(pts[:14], "NEL7"), [])

    def test_nel8_eight_beyond_1_sigma_both_sides(self):
        pts = [1.5 if i % 2 == 0 else -1.5 for i in range(8)]
        self.assertEqual(fired(pts, "NEL8"),
                         [{"rule": "NEL8", "first_index": 1, "run_length": 8, "side": None}])
        self.assertEqual(fired(pts[:7], "NEL8"), [])

    def test_run_of_8_fires_we4_not_nel2(self):
        pts = [0.5] * 8
        self.assertEqual([h["rule"] for h in we_rules(pts, 0.0, 1.0) if h["rule"] == "WE4"], ["WE4"])
        self.assertEqual(fired(pts, "NEL2"), [])


class TestRulesOption(Base):
    def run_report(self, *extra):
        return call("report", PRESSES, "--specs", SPECS, "--baseline", "25", "--svg-dir", self.tmp, *extra)

    def test_rules_we_equals_default(self):
        self.assertEqual(self.run_report(), self.run_report("--rules", "we"))

    def test_nelson_and_both(self):
        _, nel, _ = self.run_report("--rules", "nelson")
        self.assertIn("NEL1 at 30", nel)
        self.assertNotIn("WE1 at", nel)
        self.assertIn("WE1R at 35", nel)  # the R panel rule stays
        _, both, _ = self.run_report("--rules", "both")
        self.assertIn("WE4 from 50 (run 8)", both)
        self.assertIn("NEL1 at 30", both)

    def test_chart_accepts_rules(self):
        code, _, _ = call("chart", PRESSES, "--characteristic", "bore_mm", "--specs", SPECS, "--rules", "nelson",
                          "--out", self.tmp)
        self.assertEqual(code, 0)
        with open(self.path("bore_mm_imr.svg"), encoding="utf-8") as f:
            self.assertIn(">NEL1<", f.read())


if __name__ == "__main__":
    unittest.main()
