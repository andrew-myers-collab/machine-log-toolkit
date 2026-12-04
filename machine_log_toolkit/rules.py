"""Western Electric rules WE1 to WE4, WE1R and WE1S, and Nelson rules NEL1 to NEL8. Indexes are 1-based."""
from . import constants as C

RULE_ORDER = ["WE1", "WE2", "WE3", "WE4", "WE1R", "WE1S",
              "NEL1", "NEL2", "NEL3", "NEL4", "NEL5", "NEL6", "NEL7", "NEL8"]
RANGE_RULES = ("WE1R", "WE1S")  # rules drawn on the R, MR, or S panel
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


def we1_range(rpoints, ucl, rule="WE1R"):
    """WE1 on the R, MR, or S panel: a point beyond UCL. None items are skipped."""
    return [{"rule": rule, "index": i + 1, "side": None}
            for i, r in enumerate(rpoints) if r is not None and r > ucl]


def _runs(keys, min_len, rule, extra=0):
    """Maximal runs of one equal non-None key. One hit per run: first index and run length.
    `extra` adds points to the length (a run of N steps spans N + 1 points)."""
    hits, start = [], 0
    for i in range(len(keys) + 1):
        if i < len(keys) and keys[i] is not None and i > start and keys[i] == keys[start]:
            continue
        if start < len(keys) and keys[start] is not None and i - start + extra >= min_len:
            side = keys[start] if keys[start] in ("upper", "lower", "rising", "falling") else None
            hits.append({"rule": rule, "first_index": start + 1, "run_length": i - start + extra, "side": side})
        start = i
    return hits


def nelson_rules(points, cl, sigma):
    """Run Nelson rules NEL1 to NEL8 on the X-bar or I points."""
    hits = [dict(h, rule="NEL1") for h in
            we1(points, cl + C.NEL1_SIGMA * sigma, cl - C.NEL1_SIGMA * sigma)]
    sides = ["upper" if x > cl else "lower" if x < cl else None for x in points]
    hits += _runs(sides, C.NEL2_RUN, "NEL2")
    steps = [b - a for a, b in zip(points, points[1:])]
    hits += _runs(["rising" if d > 0 else "falling" if d < 0 else None for d in steps], C.NEL3_RUN, "NEL3", 1)
    # An alternating chain has sign(step) * (-1)^j constant.
    hits += _runs([None if d == 0 else (d > 0) ^ (j % 2 == 1) for j, d in enumerate(steps)],
                  C.NEL4_RUN, "NEL4", 1)
    hits += _k_of_m(points, cl, C.NEL5_SIGMA * sigma, C.NEL5_K, C.NEL5_M, "NEL5")
    hits += _k_of_m(points, cl, C.NEL6_SIGMA * sigma, C.NEL6_K, C.NEL6_M, "NEL6")
    hits += _runs([True if abs(x - cl) < C.NEL7_SIGMA * sigma else None for x in points], C.NEL7_RUN, "NEL7")
    hits += _runs([True if abs(x - cl) > C.NEL8_SIGMA * sigma else None for x in points], C.NEL8_RUN, "NEL8")
    return sort_hits(hits)
