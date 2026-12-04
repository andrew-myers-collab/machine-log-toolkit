"""Attribute control charts: p (fraction nonconforming) and u (defects per unit)."""
import csv
from math import isfinite, sqrt

from . import constants as C


class AttrError(Exception):
    def __init__(self, code, message):
        super().__init__(f"{code} {message}")
        self.code = code


def read_attr(path, chart_type):
    """Read `period,count,size`. Return a list of (period, count, size). Raise AttrError."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
    except OSError as e:
        raise AttrError("ATT004", f"cannot read {path}: {e}")
    if not rows or [c.strip() for c in rows[0]] != ["period", "count", "size"]:
        raise AttrError("ATT004", "header must be period,count,size")
    out = []
    for no, row in enumerate(rows[1:], start=2):
        if not row:
            continue
        if len(row) != 3 or not row[0].strip():
            raise AttrError("ATT004", f"line {no}: expected period,count,size")
        try:
            count, size = float(row[1]), float(row[2])
        except ValueError:
            raise AttrError("ATT004", f"line {no}: count and size must be numbers")
        if not (isfinite(count) and isfinite(size)):
            raise AttrError("ATT004", f"line {no}: count and size must be finite")
        if count < 0 or count != int(count):
            raise AttrError("ATT002", f"line {no}: count {row[1].strip()} is negative or not an integer")
        if size <= 0:
            raise AttrError("ATT003", f"line {no}: size {row[2].strip()} must be above 0")
        if chart_type == "p" and count > size:
            raise AttrError("ATT001", f"line {no}: count {int(count)} is above size {row[2].strip()}")
        out.append((row[0].strip(), int(count), int(size) if size == int(size) else size))
    return out


def attr_chart(data, chart_type, baseline=C.ATT_BASELINE_DEFAULT):
    """Return a dict with the center line and one value and limit pair per period."""
    if baseline < C.BASELINE_MIN:
        raise AttrError("BASE001", f"baseline {baseline} is below the minimum {C.BASELINE_MIN}")
    if len(data) < baseline:
        raise AttrError("BASE001", f"baseline {baseline} needs {baseline} periods, found {len(data)}")
    base = data[:baseline]
    center = sum(d[1] for d in base) / sum(d[2] for d in base)
    points, findings = [], []
    for i, (period, count, size) in enumerate(data):
        value = count / size
        width = C.ATT_SIGMA * sqrt((center * (1 - center) if chart_type == "p" else center) / size)
        ucl, lcl = center + width, max(0.0, center - width)
        beyond = "upper" if value > ucl else "lower" if value < lcl else None
        points.append({"period": period, "count": count, "size": size, "value": value,
                       "ucl": ucl, "lcl": lcl})
        if beyond:
            findings.append({"rule": "ATT1", "index": i + 1, "period": period, "side": beyond})
    return {"type": chart_type, "baseline": baseline, "center": center, "points": points, "findings": findings}
