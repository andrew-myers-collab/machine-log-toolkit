"""CI helper. `demo`: run the demo and expect exit 1. `artifacts`: also check the generator and the SVG."""
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO = [sys.executable, "-m", "machine_log_toolkit", "report", "samples/presses.csv",
        "--specs", "samples/specs.json", "--baseline", "25"]


def run_demo():
    code = subprocess.run(DEMO, cwd=ROOT).returncode
    if code != 1:
        sys.exit(f"demo exit code {code}, expected 1")


def check_artifacts():
    gen = os.path.join(ROOT, "tools", "gen_samples.py")
    with tempfile.TemporaryDirectory() as tmp:
        for d in ("a", "b"):
            subprocess.run([sys.executable, gen, os.path.join(tmp, d)], check=True, stdout=subprocess.DEVNULL)
        for name in os.listdir(os.path.join(tmp, "a")):
            data = [open(os.path.join(p, name), "rb").read().replace(b"\r\n", b"\n")
                    for p in (os.path.join(tmp, "a"), os.path.join(tmp, "b"), os.path.join(ROOT, "samples"))]
            if not data[0] == data[1] == data[2]:
                sys.exit(f"generator output differs: {name}")
    svg = os.path.join(ROOT, "out", "bore_mm_imr.svg")
    ET.parse(svg)  # raises if the file is missing or not well-formed
    print(f"ok: generator deterministic, {svg} well-formed")


if __name__ == "__main__":
    run_demo()
    if sys.argv[1:] == ["artifacts"]:
        check_artifacts()
