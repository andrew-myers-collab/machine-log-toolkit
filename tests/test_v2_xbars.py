import unittest
import xml.etree.ElementTree as ET

from helpers2 import Base, PRESSES, SPECS, call
from machine_log_toolkit import constants as C
from machine_log_toolkit.charts import ChartError, build_subgroups, compute_chart
from machine_log_toolkit.parsers import Record

NS = "{http://www.w3.org/2000/svg}"


def groups_of(size, count=20, spread=1.0):
    """Subgroups with a fixed pattern 0, 1, 2, ... so s is known; the base alternates 10 and 12."""
    return [[(10.0 if i % 2 == 0 else 12.0) + j * spread for j in range(size)] for i in range(count)]


class TestXbarSFactors(unittest.TestCase):
    def test_factors_match_montgomery_table(self):
        table = {5: (0.9400, 1.427, 0.0, 2.089), 10: (0.9727, 0.975, 0.284, 1.716), 25: (0.9896, 0.606, 0.565, 1.435)}
        for n, (c4, a3, b3, b4) in table.items():
            self.assertAlmostEqual(C.C4[n], c4, places=3)
            self.assertAlmostEqual(C.A3[n], a3, places=3)
            self.assertAlmostEqual(C.B3[n], b3, places=3)
            self.assertAlmostEqual(C.B4[n], b4, places=3)

    def test_limits_on_hand_case(self):
        # Each subgroup is [a, a+1, a+2, a+3]: s = sqrt(5/3) = 1.290994; the means are 11.5 and 13.5, so CL = 12.5.
        chart = compute_chart(groups_of(4), "xbar-s", 20)
        s = 1.290994
        self.assertEqual(chart.type, "xbar-s")
        self.assertAlmostEqual(chart.limits["x"]["cl"], 12.5, places=6)
        self.assertAlmostEqual(chart.limits["x"]["ucl"], 12.5 + 1.628 * s, places=2)   # A3(4) = 1.628
        self.assertAlmostEqual(chart.limits["s"]["cl"], s, places=5)
        self.assertAlmostEqual(chart.limits["s"]["ucl"], 2.266 * s, places=2)          # B4(4) = 2.266
        self.assertEqual(chart.limits["s"]["lcl"], 0.0)                                # B3(4) = 0
        self.assertAlmostEqual(chart.sigma_within, s / 0.9213, places=3)               # c4(4) = 0.9213

    def test_size_12_needs_the_flag(self):
        recs = [Record("t", "M", "x", 1 + i // 12, float(i)) for i in range(12 * 20)]
        with self.assertRaises(ChartError) as cm:
            build_subgroups(recs)
        self.assertEqual(cm.exception.code, "SUB001")
        groups, _ = build_subgroups(recs, allow_large=True)
        self.assertEqual(len(groups[0]), 12)
        with self.assertRaises(ChartError):
            build_subgroups([Record("t", "M", "x", 1 + i // 26, float(i)) for i in range(26 * 20)], allow_large=True)

    def test_size_1_rejected_for_xbar_s(self):
        with self.assertRaises(ChartError):
            compute_chart([[1.0]] * 25, "xbar-s", 20)


class TestXbarSCli(Base):
    def big_log(self):
        values = []
        for i in range(24):
            values += [round(0.01 * ((i * 7 + j * 3) % 11), 4) for j in range(12)]
        return self.log(values, subgroup=12)

    def test_size_12_without_flag_is_sub001_exit_2(self):
        code, _, err = self.report(self.big_log(), "--baseline", "20")
        self.assertEqual(code, 2)
        self.assertIn("SUB001", err)
        code, out, err = self.report(self.big_log(), "--baseline", "20", "--type", "xbar-s")
        self.assertIn(code, (0, 1))
        self.assertEqual(err, "")
        self.assertIn("type X-bar/S  n 24", out)
        self.assertIn("subgroup size 12", out)

    def test_svg_has_s_panel(self):
        code, _, _ = call("chart", PRESSES, "--characteristic", "wall_mm", "--type", "xbar-s", "--specs", SPECS,
                          "--out", self.tmp)
        self.assertEqual(code, 0)
        root = ET.parse(self.path("wall_mm_xbar-s.svg")).getroot()
        texts = [t.text for t in root.iter(NS + "text")]
        self.assertIn("S", texts)
        self.assertIn("X-bar (X-bar/S)", texts)
        self.assertNotIn("R", texts)

    def test_report_type_xbar_s_keeps_size_1_as_imr(self):
        code, out, _ = call("report", PRESSES, "--specs", SPECS, "--baseline", "25", "--svg-dir", self.tmp,
                            "--type", "xbar-s")
        self.assertEqual(code, 1)
        self.assertIn("bore_mm  type I-MR", out)
        self.assertIn("wall_mm  type X-bar/S", out)
        self.assertRegex(out, r"  S     CL ")

    def test_chart_xbar_s_on_size_1_exits_2(self):
        code, _, err = call("chart", PRESSES, "--characteristic", "bore_mm", "--type", "xbar-s", "--specs", SPECS,
                            "--out", self.tmp)
        self.assertEqual(code, 2)
        self.assertIn("SUB001", err)


if __name__ == "__main__":
    unittest.main()
