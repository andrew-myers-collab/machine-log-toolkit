import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from machine_log_toolkit.cli import main

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
LOG = os.path.join(SAMPLES, "presses.csv")
SPECS = os.path.join(SAMPLES, "specs.json")


def call(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def report(self, *extra, log=LOG):
        return call("report", log, "--specs", SPECS, "--baseline", "25", "--svg-dir", self.tmp, *extra)


class TestSvg(Base):
    def test_chart_parses_as_xml(self):
        code, out, _ = call("chart", LOG, "--characteristic", "wall_mm", "--type", "xbar-r",
                            "--specs", SPECS, "--out", self.tmp)
        self.assertEqual(code, 0)
        root = ET.parse(os.path.join(self.tmp, "wall_mm_xbar-r.svg")).getroot()
        self.assertEqual((root.get("width"), root.get("height")), ("800", "500"))
        self.assertIsNone(root.find("{http://www.w3.org/2000/svg}script"))

    def test_labels_for_planted_hits(self):
        call("chart", LOG, "--characteristic", "bore_mm", "--specs", SPECS, "--out", self.tmp)
        root = ET.parse(os.path.join(self.tmp, "bore_mm_imr.svg")).getroot()
        labels = {t.text for t in root.iter("{http://www.w3.org/2000/svg}text")}
        self.assertTrue({"WE1", "WE2", "WE3", "WE4"} <= labels)


class TestCli(Base):
    def clean_log(self):
        path = os.path.join(self.tmp, "clean.csv")
        lines = ["timestamp,machine,characteristic,subgroup,value"]
        for i in range(30):
            v = 100.0 + (0.05 if i % 2 == 0 else -0.05)
            lines.append(f"2026-11-10T08:{i:02d}:00,M04,length_mm,,{v}")
        with open(path, "w") as f:
            f.write("\n".join(lines) + "\n")
        return path

    def test_exit_0(self):
        code, out, _ = self.report(log=self.clean_log())
        self.assertEqual(code, 0)
        self.assertIn("length_mm  type I-MR  n 30", out)
        self.assertIn("OK", out)

    def test_exit_1_and_2(self):
        code, out, err = call("parse", LOG)
        self.assertEqual(code, 1)
        self.assertIn("rejected 4", out)
        self.assertEqual(len(re.findall(r"^line \d+: LOG00\d ", err, re.M)), 4)
        self.assertEqual(call("report", LOG)[0], 2)                      # --specs missing
        self.assertEqual(call("parse", LOG, "--format", "xml")[0], 2)
        self.assertEqual(self.report("--baseline", "10")[0], 2)          # BASE001

    def test_report_on_samples(self):
        code, out, _ = self.report()
        self.assertEqual(code, 1)
        bore = out.splitlines()[0]
        self.assertTrue(bore.startswith("bore_mm  type I-MR  n 60  Cp "))
        self.assertTrue(bore.endswith("WE1 at 30  WE2 at 37  WE3 at 44  WE4 from 50 (run 8)"))
        self.assertRegex(out, r"wall_mm  type X-bar/R .*WE1 at 30  WE1R at 35")
        self.assertRegex(out, r"shaft_mm .*CAP002\n")
        self.assertRegex(out, r"length_mm .*OK\n")
        self.assertIn("rejected lines: 4", out)


class TestExport(Base):
    def export(self, name="a.json"):
        path = os.path.join(self.tmp, name)
        code, out, _ = self.report("--json", path)
        with open(path, "rb") as f:
            return f.read(), out

    def test_schema_and_shape(self):
        raw, _ = self.export()
        data = json.loads(raw)
        self.assertEqual(list(data), ["schema", "source", "baseline", "characteristics"])
        self.assertEqual((data["schema"], data["source"], data["baseline"]), ("mlt-capability/1", "presses.csv", 25))
        c = data["characteristics"][0]
        self.assertEqual(list(c), ["name", "type", "subgroup_size", "n", "limits", "sigma_within", "spec",
                                   "capability", "flags", "rule_hits"])
        self.assertEqual(list(c["capability"]), ["mean", "cp", "cpk", "pp", "ppk"])
        self.assertIn({"rule": "WE4", "first_index": 50, "run_length": 8, "side": "lower"}, c["rule_hits"])
        wall = data["characteristics"][1]
        self.assertIn({"rule": "WE1R", "index": 35, "side": None}, wall["rule_hits"])

    def test_limits_and_cpk_match_text(self):
        raw, out = self.export()
        data = json.loads(raw)
        for c in data["characteristics"]:
            block = out.split(c["name"] + "  type", 1)[1]
            cpk = float(re.search(r"Cpk (\S+)", block).group(1))
            self.assertEqual(cpk, round(c["capability"]["cpk"], 3))
            ucl = float(re.search(r"UCL (\S+)", block).group(1))
            self.assertEqual(ucl, float(f"{c['limits']['x']['ucl']:.6g}"))

    def test_na_is_null(self):
        path = os.path.join(self.tmp, "flat.csv")
        rows = [f"2026-11-10T08:{i:02d}:00,M04,length_mm,,100.0" for i in range(25)]
        with open(path, "w") as f:
            f.write("timestamp,machine,characteristic,subgroup,value\n" + "\n".join(rows) + "\n")
        out_json = os.path.join(self.tmp, "flat.json")
        code, out, _ = self.report("--json", out_json, log=path)
        self.assertIn("Cpk n/a", out)
        with open(out_json) as f:
            cap = json.load(f)["characteristics"][0]["capability"]
        self.assertEqual([cap[k] for k in ("cp", "cpk", "pp", "ppk")], [None] * 4)
        self.assertEqual(code, 1)

    def test_two_runs_identical(self):
        self.assertEqual(self.export("a.json")[0], self.export("b.json")[0])


class TestGenerator(Base):
    def test_deterministic(self):
        gen = os.path.join(ROOT, "tools", "gen_samples.py")
        a, b = os.path.join(self.tmp, "a"), os.path.join(self.tmp, "b")
        for d in (a, b):
            subprocess.run([sys.executable, gen, d], check=True, capture_output=True)
        for name in os.listdir(a):
            with open(os.path.join(a, name), "rb") as fa, open(os.path.join(b, name), "rb") as fb:
                self.assertEqual(fa.read(), fb.read(), name)
            with open(os.path.join(a, name), "rb") as fa, open(os.path.join(SAMPLES, name), "rb") as fs:
                self.assertEqual(fa.read(), fs.read().replace(b"\r\n", b"\n"), name)


if __name__ == "__main__":
    unittest.main()
