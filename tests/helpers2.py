"""Shared helpers for the v2 tests."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from statistics import NormalDist

from machine_log_toolkit.cli import main

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
PRESSES = os.path.join(SAMPLES, "presses.csv")
SPECS = os.path.join(SAMPLES, "specs.json")
ATTRIBUTES = os.path.join(SAMPLES, "attributes.csv")


def call(*argv):
    """Run the CLI in process. Return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def near_normal(n=31):
    """Normal quantiles in a fixed scrambled order (index * 11 mod (n + 1); 11 must not divide n + 1)."""
    q = [NormalDist().inv_cdf((i + 0.5) / n) for i in range(n)]
    return [q[(i * 11) % (n + 1) - 1] for i in range(1, n + 1)]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def path(self, name):
        return os.path.join(self.tmp, name)

    def write(self, name, text):
        with open(self.path(name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return self.path(name)

    def log(self, values, char="len_mm", subgroup=None, name="log.csv"):
        """Write a CSV log. `subgroup` is a size: each run of that many values shares a subgroup number."""
        lines = ["timestamp,machine,characteristic,subgroup,value"]
        for i, v in enumerate(values):
            sg = "" if subgroup is None else str(i // subgroup + 1)
            lines.append(f"2026-11-10T{i // 3600:02d}:{i // 60 % 60:02d}:{i % 60:02d},M01,{char},{sg},{v!r}")
        return self.write(name, "\n".join(lines) + "\n")

    def specs(self, char="len_mm", lsl=-10.0, usl=10.0):
        return self.write("specs.json", json.dumps({char: {"lsl": lsl, "usl": usl}}))

    def report(self, log, *extra, specs=None):
        return call("report", log, "--specs", specs or self.specs(), "--svg-dir", self.path("svg"), *extra)
