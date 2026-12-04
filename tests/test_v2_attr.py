import json
import unittest

from helpers2 import ATTRIBUTES, Base, call
from machine_log_toolkit.attributes import attr_chart

HEADER = "period,count,size\n"


def rows(counts_sizes):
    return [(f"P{i + 1:02d}", c, n) for i, (c, n) in enumerate(counts_sizes)]


class TestAttrLimits(unittest.TestCase):
    def p_data(self):
        # Sizes alternate 100 and 200; counts 5 and 10, so p-bar = 150 / 3000 = 0.05.
        return rows([(5, 100), (10, 200)] * 10 + [(5, 100), (10, 200)])

    def test_p_limits_with_varying_n(self):
        chart = attr_chart(self.p_data(), "p", 20)
        self.assertAlmostEqual(chart["center"], 0.05, places=12)
        n100, n200 = chart["points"][0], chart["points"][1]
        self.assertAlmostEqual(n100["ucl"], 0.115383, places=5)   # 0.05 + 3 sqrt(0.05 * 0.95 / 100)
        self.assertAlmostEqual(n200["ucl"], 0.096233, places=5)   # 0.05 + 3 sqrt(0.05 * 0.95 / 200)
        self.assertAlmostEqual(n200["lcl"], 0.003767, places=5)
        self.assertEqual(chart["findings"], [])

    def test_lcl_clipped_at_zero(self):
        n100 = attr_chart(self.p_data(), "p", 20)["points"][0]
        self.assertEqual(n100["lcl"], 0.0)  # 0.05 - 0.065383 is below 0

    def test_u_limits(self):
        # Sizes 10 and 40, counts 20 and 80: u-bar = 1000 / 500 = 2.
        chart = attr_chart(rows([(20, 10), (80, 40)] * 10), "u", 20)
        self.assertAlmostEqual(chart["center"], 2.0, places=12)
        a, b = chart["points"][0], chart["points"][1]
        self.assertAlmostEqual(a["ucl"], 3.341641, places=5)      # 2 + 3 sqrt(2 / 10)
        self.assertAlmostEqual(a["lcl"], 0.658359, places=5)
        self.assertAlmostEqual(b["ucl"], 2.670820, places=5)      # 2 + 3 sqrt(2 / 40)

    def test_point_on_limit_is_not_beyond(self):
        # u-bar = 4, size 1: UCL = 4 + 3 sqrt(4) = 10 exactly. Counts 10 and 11 test the edge.
        base = [(4, 1)] * 20
        self.assertEqual(attr_chart(rows(base + [(10, 1)]), "u", 20)["findings"], [])
        found = attr_chart(rows(base + [(11, 1)]), "u", 20)["findings"]
        self.assertEqual(found, [{"rule": "ATT1", "index": 21, "period": "P21", "side": "upper"}])


class TestAttrCli(Base):
    def attr(self, text, *extra, kind="p"):
        return call("attr", self.write("a.csv", text), "--type", kind, *extra)

    def clean(self, extra=""):
        return HEADER + "".join(f"P{i:02d},{5 if i % 2 else 4},100\n" for i in range(1, 25)) + extra

    def test_att1_on_sample(self):
        code, out, _ = call("attr", ATTRIBUTES, "--type", "p")
        self.assertEqual(code, 1)
        self.assertIn("ATT1 at P25", out)
        self.assertEqual(out.count("ATT1"), 1)

    def test_exit_0_and_exports(self):
        svg, js = self.path("svg"), self.path("a.json")
        code, out, _ = self.attr(self.clean(), "--svg-dir", svg, "--json", js)
        self.assertEqual(code, 0)
        self.assertIn("OK", out)
        with open(js) as f:
            data = json.load(f)
        self.assertEqual(list(data)[:3], ["schema", "source", "type"])
        self.assertEqual(data["schema"], "mlt-attributes/1")
        self.assertEqual(len(data["points"]), 24)
        with open(self.path("svg/a_p.svg"), encoding="utf-8") as f:
            self.assertTrue(f.read().startswith("<svg"))

    def test_att001_count_above_size(self):
        code, _, err = self.attr(self.clean("P25,101,100\n"))
        self.assertEqual((code, "ATT001" in err), (2, True))
        self.assertEqual(self.attr(self.clean("P25,101,100\n"), kind="u")[0], 1)  # fine for u (a point beyond)

    def test_att002_bad_count(self):
        for bad in ("-1", "2.5", "abc"):
            code, _, err = self.attr(self.clean(f"P25,{bad},100\n"))
            self.assertEqual(code, 2, bad)
            self.assertIn("ATT002" if bad != "abc" else "ATT004", err)
        self.assertEqual(self.attr(self.clean("P25,3.0,100\n"))[0], 0)  # a whole number as 3.0 is fine

    def test_att003_size_zero(self):
        code, _, err = self.attr(self.clean("P25,0,0\n"))
        self.assertEqual((code, "ATT003" in err), (2, True))

    def test_baseline_rules(self):
        code, _, err = self.attr(self.clean(), "--baseline", "19")
        self.assertEqual((code, "BASE001" in err), (2, True))
        code, _, err = self.attr(self.clean(), "--baseline", "30")
        self.assertEqual((code, "BASE001" in err), (2, True))

    def test_bad_header_and_missing_file(self):
        self.assertEqual(self.attr("a,b,c\n1,2,3\n")[0], 2)
        self.assertEqual(call("attr", self.path("none.csv"), "--type", "p")[0], 2)


if __name__ == "__main__":
    unittest.main()
