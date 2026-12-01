"""Western Electric rules WE1 to WE4 and WE1R. Indexes are 1-based."""
from . import constants as C

RULE_ORDER = ["WE1", "WE2", "WE3", "WE4", "WE1R"]
SIDES = (("upper", 1), ("lower", -1))


def position(hit):
    return hit.get("index", hit.get("first_index"))


def sort_hits(hits):
    return sorted(hits, key=lambda h: (position(h), RULE_ORDER.index(h["rule"])))


def _k_of_m(points, cl, dist, k, m, rule):
    """k of m consecutive points beyond cl +/- dist on one side.
    Report the last qualifying point of each firing window, once."""
    hits = {}
    for side, sign in SIDES:
        beyond = [sign * (x - cl) > dist for x in points]
        for end in range(m - 1, len(points)):
            q = [i for i in range(end - m + 1, end + 1) if beyond[i]]
            if len(q) >= k:
                hits[(q[-1], side)] = {"rule": rule, "index": q[-1] + 1, "side": side}
    return list(hits.values())


def we1(points, ucl, lcl):
    hits = []
    for i, x in enumerate(points):
        if x > ucl:
            hits.append({"rule": "WE1", "index": i + 1, "side": "upper"})
        elif x < lcl:
            hits.append({"rule": "WE1", "index": i + 1, "side": "lower"})
    return hits


def we4(points, cl):
    """Runs of WE4_RUN or more points on one side of CL. A point on CL ends a run."""
    hits, side, start, length = [], None, 0, 0

    def close():
        if side and length >= C.WE4_RUN:
            hits.append({"rule": "WE4", "first_index": start + 1, "run_length": length, "side": side})

    for i, x in enumerate(points):
        s = "upper" if x > cl else "lower" if x < cl else None
        if s is not None and s == side:
            length += 1
        else:
            close()
            side, start, length = s, i, 1
    close()
    return hits


def we_rules(points, cl, sigma, ucl=None, lcl=None):
    """Run WE1 to WE4 on the X-bar or I points."""
    ucl = cl + C.WE1_SIGMA * sigma if ucl is None else ucl
    lcl = cl - C.WE1_SIGMA * sigma if lcl is None else lcl
    hits = we1(points, ucl, lcl)
    hits += _k_of_m(points, cl, C.WE2_SIGMA * sigma, C.WE2_K, C.WE2_M, "WE2")
    hits += _k_of_m(points, cl, C.WE3_SIGMA * sigma, C.WE3_K, C.WE3_M, "WE3")
    hits += we4(points, cl)
    return sort_hits(hits)


def we1_range(rpoints, ucl):
    """WE1 on the R or MR panel: a point beyond UCL. None items are skipped."""
    return [{"rule": "WE1R", "index": i + 1, "side": None}
            for i, r in enumerate(rpoints) if r is not None and r > ucl]
