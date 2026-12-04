"""Subgroups, baseline limits, and chart data for X-bar/R and I-MR."""
from dataclasses import dataclass
from statistics import fmean, stdev

from . import constants as C

TYPE_LABEL = {"imr": "I-MR", "xbar-r": "X-bar/R", "xbar-s": "X-bar/S"}


class ChartError(Exception):
    def __init__(self, code, message):
        super().__init__(f"{code} {message}")
        self.code = code


@dataclass
class Chart:
    type: str
    subgroup_size: int
    points: list    # X-bar or I values, one per subgroup or point
    rpoints: list   # R or MR values; for I-MR the first item is None
    limits: dict    # {"x": {...}, "r": {...}}; the second key is "s" for X-bar/S
    # each limit entry is {cl, ucl, lcl}
    sigma_within: float
    sigma_rules: float
    values: list    # all individual values in the chart

    @property
    def range_key(self):
        """Key of the second panel in `limits`."""
        return "s" if self.type == "xbar-s" else "r"


def build_subgroups(records, size=None, allow_large=False):
    """Group record values. Return (groups, notes). `allow_large` accepts sizes up to 25 (X-bar/S)."""
    notes = []
    with_sg = [r.subgroup is not None for r in records]
    if records and all(with_sg):
        by_number = {}
        for r in records:
            by_number.setdefault(r.subgroup, []).append(r.value)
        groups = list(by_number.values())
    elif any(with_sg):
        raise ChartError("SUB001", "some records have a subgroup number and some do not")
    else:
        n = size or 1
        values = [r.value for r in records]
        groups = [values[i:i + n] for i in range(0, len(values), n)]
    if len(groups) > 1 and len(groups[-1]) < len(groups[0]) and all(len(g) == len(groups[0]) for g in groups[:-1]):
        notes.append(f"SUB002 final subgroup of {len(groups[-1])} dropped (size {len(groups[0])})")
        groups = groups[:-1]
    sizes = sorted({len(g) for g in groups})
    if len(sizes) > 1:
        raise ChartError("SUB001", f"subgroup sizes differ: {sizes}")
    top = C.MAX_SUBGROUP_S if allow_large else C.MAX_SUBGROUP
    if not groups or not C.MIN_SUBGROUP <= sizes[0] <= top:
        raise ChartError("SUB001", f"subgroup size must be {C.MIN_SUBGROUP} to {top}")
    return groups, notes


def imr_limits(values):
    """Limits from baseline individual values."""
    cl = fmean(values)
    mrbar = fmean(abs(b - a) for a, b in zip(values, values[1:]))
    sigma = mrbar / C.MR_D2
    return {
        "x": {"cl": cl, "ucl": cl + C.E2 * mrbar, "lcl": cl - C.E2 * mrbar},
        "r": {"cl": mrbar, "ucl": C.MR_D4 * mrbar, "lcl": C.MR_D3 * mrbar},
    }, sigma, sigma


def xbar_r_limits(groups):
    """Limits from baseline subgroups. Return (limits, sigma_within, sigma_rules)."""
    n = len(groups[0])
    xbb = fmean(fmean(g) for g in groups)
    rbar = fmean(max(g) - min(g) for g in groups)
    return {
        "x": {"cl": xbb, "ucl": xbb + C.A2[n] * rbar, "lcl": xbb - C.A2[n] * rbar},
        "r": {"cl": rbar, "ucl": C.D4[n] * rbar, "lcl": C.D3[n] * rbar},
    }, rbar / C.D2[n], C.A2[n] * rbar / 3


def xbar_s_limits(groups):
    """X-bar/S limits from baseline subgroups. Return (limits, sigma_within, sigma_rules)."""
    n = len(groups[0])
    xbb = fmean(fmean(g) for g in groups)
    sbar = fmean(stdev(g) for g in groups)
    return {
        "x": {"cl": xbb, "ucl": xbb + C.A3[n] * sbar, "lcl": xbb - C.A3[n] * sbar},
        "s": {"cl": sbar, "ucl": C.B4[n] * sbar, "lcl": C.B3[n] * sbar},
    }, sbar / C.C4[n], C.A3[n] * sbar / 3


def default_type(n):
    return "imr" if n == 1 else "xbar-r"


def compute_chart(groups, chart_type=None, baseline=C.BASELINE_DEFAULT):
    """Build chart data. Limits come from the first `baseline` subgroups only."""
    n = len(groups[0])
    chart_type = chart_type or default_type(n)
    if chart_type == "imr" and n != 1:
        raise ChartError("SUB001", f"I-MR needs subgroup size 1, found {n}")
    if chart_type == "xbar-r" and n < 2:
        raise ChartError("SUB001", "X-bar/R needs subgroup size 2 to 10")
    if chart_type == "xbar-s" and not 2 <= n <= C.MAX_SUBGROUP_S:
        raise ChartError("SUB001", f"X-bar/S needs subgroup size 2 to {C.MAX_SUBGROUP_S}")
    if chart_type == "xbar-r" and n > C.MAX_SUBGROUP:
        raise ChartError("SUB001", f"X-bar/R needs subgroup size 2 to {C.MAX_SUBGROUP}")
    if baseline < C.BASELINE_MIN:
        raise ChartError("BASE001", f"baseline {baseline} is below the minimum {C.BASELINE_MIN}")
    if len(groups) < baseline:
        raise ChartError("BASE001", f"baseline {baseline} needs {baseline} subgroups or points, found {len(groups)}")
    if chart_type == "imr":
        points = [g[0] for g in groups]
        rpoints = [None] + [abs(b - a) for a, b in zip(points, points[1:])]
        limits, sw, sr = imr_limits(points[:baseline])
    elif chart_type == "xbar-s":
        points = [fmean(g) for g in groups]
        rpoints = [stdev(g) for g in groups]
        limits, sw, sr = xbar_s_limits(groups[:baseline])
    else:
        points = [fmean(g) for g in groups]
        rpoints = [max(g) - min(g) for g in groups]
        limits, sw, sr = xbar_r_limits(groups[:baseline])
    values = [v for g in groups for v in g]
    return Chart(chart_type, n, points, rpoints, limits, sw, sr, values)
