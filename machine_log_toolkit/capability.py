"""Capability indices Cp, Cpk (within sigma) and Pp, Ppk (overall sigma)."""
from statistics import fmean, stdev

from . import constants as C


def capability(values, sigma_within, lsl, usl):
    """Return (dict of mean, cp, cpk, pp, ppk, flags). An index is None when its sigma is 0."""
    mean = fmean(values)
    s = stdev(values) if len(values) > 1 else 0.0
    near = min(usl - mean, mean - lsl)
    cp = (usl - lsl) / (6 * sigma_within) if sigma_within > 0 else None
    cpk = near / (3 * sigma_within) if sigma_within > 0 else None
    pp = (usl - lsl) / (6 * s) if s > 0 else None
    ppk = near / (3 * s) if s > 0 else None
    flags = []
    if cpk is not None and cpk < C.CPK_FAIL:
        flags.append("CAP002")
    elif cpk is not None and cpk < C.CPK_WARN:
        flags.append("CAP001")
    if not lsl <= mean <= usl:
        flags.append("CAP003")
    return {"mean": mean, "cp": cp, "cpk": cpk, "pp": pp, "ppk": ppk}, flags
