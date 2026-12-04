import json
import math
import unittest

from helpers2 import Base, PRESSES, SPECS, call, near_normal
from machine_log_toolkit.assumptions import assumptions, assumptions_line


def permute(values):
    n = len(values)
    return [values[(i * 11) % (n + 1) - 1] for i in range(1, n + 1)]


class TestAssumptions(Base):
    def test_near_normal_passes(self):
        a = assumptions(near_normal())
        self.assertEqual(a["flags"], [])
        self.assertLess(a["ad_star"], 0.752)
        self.assertLess(abs(a["r1"]), 2 / math.sqrt(31))

    def test_skewed_fires_dat001(self):
        skew = permute([-math.log(1 - (i + 0.5) / 31) for i in range(31)])
        a = assumptions(skew)
        self.assertIn("DAT001", a["flags"])
        self.assertGreater(a["ad_star"], 0.752)

    def test_ar1_fires_dat002(self):
        e, x = near_normal() * 2, [0.0]
        for v in e[:61]:
            x.append(0.8 * x[-1] + v)
        a = assumptions(x[1:])
        self.assertIn("DAT002", a["flags"])
        self.assertGreater(a["r1"], 2 / math.sqrt(61))

    def test_alternating_fires_dat002_negative(self):
        e = near_normal()
        a = assumptions([(-1) ** i * (1 + 0.05 * e[i]) for i in range(30)])
        self.assertIn("DAT002", a["flags"])
        self.assertLess(a["r1"], 0)

    def test_too_few_points_dat003(self):
        a = assumptions(near_normal()[:5])
        self.assertEqual(a, {"ad_star": None, "r1": None, "flags": ["DAT003"]})
        self.assertEqual(assumptions_line(a), "  assumptions  DAT003 too few points")

    def test_no_flag_gives_old_text(self):
        _, plain, _ = call("report", PRESSES, "--specs", SPECS, "--baseline", "25", "--svg-dir", self.path("a"))
        self.assertNotIn("assumptions", plain)
        code, flagged, _ = call("report", PRESSES, "--specs", SPECS, "--baseline", "25", "--svg-dir",
                                self.path("b"), "--assumptions")
        self.assertEqual(code, 1)
        stripped = [ln for ln in flagged.splitlines() if not ln.startswith("  assumptions")]
        self.assertEqual("\n".join(stripped) + "\n", plain)
        self.assertEqual(sum(ln.startswith("  assumptions  AD* ") for ln in flagged.splitlines()), 4)

    def test_export_key_only_with_flag(self):
        log = self.log(near_normal() + near_normal())
        specs = self.specs()
        a, b = self.path("a.json"), self.path("b.json")
        _, out, _ = self.report(log, "--json", a, specs=specs)
        self.report(log, "--json", b, "--assumptions", specs=specs)
        with open(a) as f:
            plain = json.load(f)["characteristics"][0]
        with open(b) as f:
            flagged = json.load(f)["characteristics"][0]
        self.assertNotIn("assumptions", plain)
        self.assertEqual(list(flagged["assumptions"]), ["ad_star", "r1", "flags"])
        flagged.pop("assumptions")
        self.assertEqual(flagged, plain)
        self.assertNotIn("assumptions", out)


if __name__ == "__main__":
    unittest.main()
