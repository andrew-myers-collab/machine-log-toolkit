import unittest

from machine_log_toolkit import constants as C
from machine_log_toolkit.charts import ChartError, build_subgroups, compute_chart, imr_limits, xbar_r_limits
from machine_log_toolkit.parsers import Record


def recs(values, sg=None):
    return [Record(f"2026-11-10T08:{i // 60:02d}:{i % 60:02d}", "M01", "c", None if sg is None else sg[i], v)
            for i, v in enumerate(values)]


class TestConstants(unittest.TestCase):
    def test_n2(self):
        self.assertEqual((C.A2[2], C.D3[2], C.D4[2], C.D2[2]), (1.880, 0, 3.267, 1.128))

    def test_n5(self):
        self.assertEqual((C.A2[5], C.D3[5], C.D4[5], C.D2[5]), (0.577, 0, 2.114, 2.326))

    def test_n10(self):
        self.assertEqual((C.A2[10], C.D3[10], C.D4[10], C.D2[10]), (0.308, 0.223, 1.777, 3.078))

    def test_e2(self):
        self.assertEqual(round(C.E2, 3), 2.660)


class TestCharts(unittest.TestCase):
    def test_xbar_r_hand_case(self):
        # Means 2,3,4,5,6 -> x-bar-bar 4; ranges 2,2,2,2,2 -> R-bar 2 (n = 3).
        groups = [[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6], [5, 6, 7]]
        lim, sw, sr = xbar_r_limits(groups)
        self.assertAlmostEqual(lim["x"]["cl"], 4.0)
        self.assertAlmostEqual(lim["x"]["ucl"], 4 + 1.023 * 2)
        self.assertAlmostEqual(lim["x"]["lcl"], 4 - 1.023 * 2)
        self.assertAlmostEqual(lim["r"]["ucl"], 2.574 * 2)
        self.assertAlmostEqual(sw, 2 / 1.693)
        self.assertAlmostEqual(sr, 1.023 * 2 / 3)

    def test_imr_hand_case(self):
        # Values 10,12,11,13,12: mean 11.6; MRs 2,1,2,1 -> MR-bar 1.5.
        lim, sw, _ = imr_limits([10, 12, 11, 13, 12])
        self.assertAlmostEqual(lim["x"]["cl"], 11.6)
        self.assertAlmostEqual(lim["x"]["ucl"], 11.6 + 3 / 1.128 * 1.5)
        self.assertAlmostEqual(lim["r"]["cl"], 1.5)
        self.assertAlmostEqual(lim["r"]["ucl"], 3.267 * 1.5)
        self.assertEqual(lim["r"]["lcl"], 0)
        self.assertAlmostEqual(sw, 1.5 / 1.128)

    def test_r_lcl_zero_up_to_5(self):
        for n in range(2, 6):
            groups = [[float(j + k % 3) for j in range(n)] for k in range(5)]
            self.assertEqual(xbar_r_limits(groups)[0]["r"]["lcl"], 0)

    def test_sub001_mixed_sizes(self):
        sg = [1, 1, 2, 2, 2, 3, 3]
        with self.assertRaises(ChartError) as cm:
            build_subgroups(recs([1, 2, 3, 4, 5, 6, 7], sg))
        self.assertEqual(cm.exception.code, "SUB001")

    def test_sub002_short_final_group(self):
        groups, notes = build_subgroups(recs(list(range(11))), size=5)
        self.assertEqual(len(groups), 2)
        self.assertTrue(notes[0].startswith("SUB002"))

    def test_base001(self):
        groups = [[float(i % 2)] for i in range(30)]
        with self.assertRaises(ChartError) as cm:
            compute_chart(groups, baseline=19)
        self.assertEqual(cm.exception.code, "BASE001")
        with self.assertRaises(ChartError):
            compute_chart(groups[:22], baseline=25)

    def test_limits_from_baseline_only(self):
        groups = [[float(i % 2)] for i in range(25)] + [[100.0]] * 5
        chart = compute_chart(groups, baseline=25)
        self.assertEqual(chart.type, "imr")
        self.assertAlmostEqual(chart.limits["x"]["cl"], 12 / 25)


if __name__ == "__main__":
    unittest.main()
