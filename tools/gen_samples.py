"""Write the synthetic sample logs to samples/ (or to the folder given as the first argument).

All data is synthetic. The same seed gives the same bytes on every run.
"""
import json
import os
import random
import sys
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from machine_log_toolkit.charts import imr_limits, xbar_r_limits  # noqa: E402

SPECS = {
    "bore_mm": {"lsl": 11.98, "usl": 12.02, "target": 12.0},
    "wall_mm": {"lsl": 2.96, "usl": 3.04, "target": 3.0},
    "shaft_mm": {"lsl": 9.97, "usl": 10.03, "target": 10.0},
    "length_mm": {"lsl": 99.5, "usl": 100.5, "target": 100.0},
}
START = datetime(2026, 11, 10, 6, 0, 0)


def r6(v):
    return round(v, 6)


def baseline_points(rng, mean, sigma, count=25):
    # Signs alternate; magnitude is 0.2 to 0.9 of the true sigma.
    return [r6(mean + (1 if i % 2 == 0 else -1) * rng.uniform(0.2, 0.9) * sigma) for i in range(count)]


def filler(rng, cl, sh, i):
    # Point i (1-based) alternates sides with 0.2 to 0.8 sigma-hat.
    return cl + (1 if i % 2 == 0 else -1) * rng.uniform(0.2, 0.8) * sh


def imr_series(rng, mean, sigma, planted=None):
    pts = baseline_points(rng, mean, sigma)
    limits, sh, _ = imr_limits(pts)
    cl = limits["x"]["cl"]
    for i in range(26, 61):
        v = filler(rng, cl, sh, i)
        if planted and i in planted:
            v = planted[i](rng, cl, sh)
        pts.append(r6(v))
    return pts


def above(k):
    return lambda rng, cl, sh: cl + k * sh


def above_small(rng, cl, sh):
    return cl + rng.uniform(0.4, 0.8) * sh


def below_small(rng, cl, sh):
    return cl - rng.uniform(0.2, 0.8) * sh


# bore_mm planted points. Points 29 and 31 sit above CL so the MR next to point 30 stays below its UCL.
BORE = {29: above_small, 30: above(4.0), 31: above_small, 35: above(0.0), 36: above(2.6), 37: above(2.6),
        41: above(1.5), 42: above(1.5), 43: above(1.5), 44: above(1.5), 45: above(0.2), 46: below_small,
        49: above_small, 58: above_small}
BORE.update({i: above(-0.5) for i in range(50, 58)})


def shape(rng, sigma, n=5):
    # Zero-mean subgroup pattern: alternating signs, 0.2 to 0.9 sigma.
    d = [(1 if j % 2 == 0 else -1) * rng.uniform(0.2, 0.9) * sigma for j in range(n)]
    m = sum(d) / n
    return [x - m for x in d]


def wall_groups(rng, mean=3.0, sigma=0.010, n=5):
    sm = sigma / n ** 0.5
    groups = []
    for i in range(25):
        off = (1 if i % 2 == 0 else -1) * rng.uniform(0.2, 0.9) * sm
        groups.append([r6(mean + off + d) for d in shape(rng, sigma, n)])
    limits, _, sh = xbar_r_limits(groups)
    cl, ucl_r = limits["x"]["cl"], limits["r"]["ucl"]
    for i in range(26, 41):
        if i == 30:
            m = cl + 4.0 * sh
        else:
            m = filler(rng, cl, sh, i) if i != 35 else cl - 0.3 * sh
        if i == 35:
            # One value pushed up; the others move down so the mean stays m and the range is 1.5 * UCL_R.
            big = 1.5 * ucl_r
            groups.append([r6(m + 0.8 * big)] + [r6(m - 0.2 * big)] * (n - 1))
        else:
            groups.append([r6(m + d) for d in shape(rng, sigma, n)])
    return groups


def build_rows():
    rng = random.Random(2026)
    rows = []  # (ts, machine, char, sg, value_text)

    def add_series(machine, char, values, t0, sg_list=None):
        for k, v in enumerate(values):
            ts = (t0 + timedelta(minutes=k)).isoformat()
            rows.append((ts, machine, char, None if sg_list is None else sg_list[k], f"{v:.6f}"))

    add_series("M01", "bore_mm", imr_series(rng, 12.000, 0.004, BORE), START)
    groups = wall_groups(rng)
    flat = [v for g in groups for v in g]
    sgs = [i + 1 for i, g in enumerate(groups) for _ in g]
    add_series("M02", "wall_mm", flat, START + timedelta(hours=2), sgs)
    add_series("M03", "shaft_mm", imr_series(rng, 10.020, 0.006), START + timedelta(hours=6))
    add_series("M04", "length_mm", imr_series(rng, 100.0, 0.08), START + timedelta(hours=8))
    return rows


def attribute_rows():
    """30 periods of defect counts (p about 0.05). Period 25 is planted high. Own generator, seed 2026."""
    rng = random.Random(2026)
    rows = ["period,count,size"]
    for i in range(1, 31):
        size = rng.randint(80, 120)
        count = sum(rng.random() < 0.05 for _ in range(size))
        if i == 25:
            count = round(size * 0.20)
        rows.append(f"P{i:02d},{count},{size}")
    return rows


def write(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    rows = build_rows()

    def csv_line(r):
        return ",".join([r[0], r[1], r[2], "" if r[3] is None else str(r[3]), r[4]])

    lines = ["timestamp,machine,characteristic,subgroup,value"] + [csv_line(r) for r in rows]
    # Planted parse defects (CSV only). Each is an extra line, so good records match the other formats.
    lines.insert(12, "2026-11-10T06:10:30,M01,bore_mm,,")                 # LOG001 blank value
    lines.insert(300, "2026-11-10T12:05:30,M03,shaft_mm,,NaN")            # LOG002 not finite
    lines.insert(320, "10/11/2026,M04,length_mm,,100.010000")             # LOG003 not ISO 8601
    lines.insert(331, lines[330])                                         # LOG005 duplicate line
    files = {"presses.csv": "\n".join(lines) + "\n"}

    jl = []
    for r in rows:
        d = {"ts": r[0], "machine": r[1], "char": r[2]}
        if r[3] is not None:
            d["sg"] = r[3]
        d["value"] = float(r[4])
        jl.append(json.dumps(d, separators=(",", ":")))
    files["presses.jsonl"] = "\n".join(jl) + "\n"

    kv = [" ".join([r[0], f"machine={r[1]}", f"char={r[2]}"] + ([] if r[3] is None else [f"sg={r[3]}"])
                   + [f"value={r[4]}"]) for r in rows]
    files["presses.kv"] = "\n".join(kv) + "\n"
    files["specs.json"] = json.dumps(SPECS, indent=2) + "\n"
    files["attributes.csv"] = "\n".join(attribute_rows()) + "\n"

    for name, text in files.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return sorted(files)


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "samples")
    for name in write(target):
        print(os.path.join(target, name))
