"""Normality (Anderson-Darling) and independence (lag-1 autocorrelation) checks."""
from math import log, sqrt
from statistics import NormalDist, fmean, stdev

from . import constants as C

TINY = 1e-300  # keeps log() finite when a tail probability rounds to 0


def anderson_darling(values):
    """AD* for a normal fit with estimated mean and s. Return None when s is 0."""
    n = len(values)
    s = stdev(values)
    if s == 0:
        return None
    m = fmean(values)
    cdf = NormalDist().cdf
    z = sorted((v - m) / s for v in values)
    total = sum((2 * i - 1) * (log(max(cdf(z[i - 1]), TINY)) + log(max(1 - cdf(z[n - i]), TINY)))
                for i in range(1, n + 1))
    a2 = -n - total / n
    return a2 * (1 + 0.75 / n + 2.25 / n ** 2)


def lag1(values):
    """Lag-1 autocorrelation r1. Return None when all values are equal."""
    m = fmean(values)
    den = sum((x - m) ** 2 for x in values)
    if den == 0:
        return None
    return sum((a - m) * (b - m) for a, b in zip(values, values[1:])) / den


def assumptions(points):
    """Return {"ad_star", "r1", "flags"} for the points in time order."""
    n = len(points)
    if n < C.DAT_MIN_N:
        return {"ad_star": None, "r1": None, "flags": ["DAT003"]}
    ad, r1 = anderson_darling(points), lag1(points)
    flags = []
    if ad is not None and ad > C.AD_STAR_CRIT:
        flags.append("DAT001")
    if r1 is not None and abs(r1) > C.R1_SIGMAS / sqrt(n):
        flags.append("DAT002")
    return {"ad_star": ad, "r1": r1, "flags": flags}


def assumptions_line(a):
    """The report line for one characteristic."""
    if a["flags"] == ["DAT003"]:
        return "  assumptions  DAT003 too few points"
    f = lambda v: "n/a" if v is None else f"{v:.2f}"  # noqa: E731
    return "  assumptions  " + "  ".join([f"AD* {f(a['ad_star'])}", f"r1 {f(a['r1'])}"] + a["flags"])
