"""All chart constants and thresholds. No other module holds a constant value.

Source: D. C. Montgomery, Introduction to Statistical Quality Control
(table of factors for control charts); ISO 7870-2 tables agree.
"""
from math import exp, lgamma, sqrt

# Factors for subgroup size n = 2..10. Values are not rounded further.
A2 = {2: 1.880, 3: 1.023, 4: 0.729, 5: 0.577, 6: 0.483, 7: 0.419, 8: 0.373, 9: 0.337, 10: 0.308}
D3 = {2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.076, 8: 0.136, 9: 0.184, 10: 0.223}
D4 = {2: 3.267, 3: 2.574, 4: 2.282, 5: 2.114, 6: 2.004, 7: 1.924, 8: 1.864, 9: 1.816, 10: 1.777}
D2 = {2: 1.128, 3: 1.693, 4: 2.059, 5: 2.326, 6: 2.534, 7: 2.704, 8: 2.847, 9: 2.970, 10: 3.078}

# I-MR uses moving ranges of two points (n = 2). E2 = 3/d2 (about 2.660).
E2 = 3 / D2[2]
MR_D4 = D4[2]
MR_D3 = D3[2]
MR_D2 = D2[2]

# X-bar/S factors for n = 2..25, computed from the formulas (not rounded).
#   c4 = sqrt(2/(n-1)) * Gamma(n/2) / Gamma((n-1)/2)
#   A3 = 3 / (c4 sqrt n);  B3 = max(0, 1 - 3 sqrt(1-c4^2)/c4);  B4 = 1 + 3 sqrt(1-c4^2)/c4
C4 = {n: sqrt(2 / (n - 1)) * exp(lgamma(n / 2) - lgamma((n - 1) / 2)) for n in range(2, 26)}
A3 = {n: 3 / (C4[n] * sqrt(n)) for n in C4}
B3 = {n: max(0.0, 1 - 3 * sqrt(1 - C4[n] ** 2) / C4[n]) for n in C4}
B4 = {n: 1 + 3 * sqrt(1 - C4[n] ** 2) / C4[n] for n in C4}

# Subgroup size limits for the charts.
MIN_SUBGROUP = 1
MAX_SUBGROUP = 10
MAX_SUBGROUP_S = 25  # only with --type xbar-s

# Baseline: number of subgroups or points that set the limits.
BASELINE_DEFAULT = 25
BASELINE_MIN = 20

# Western Electric rules (1956 handbook).
WE1_SIGMA = 3
WE2_SIGMA, WE2_K, WE2_M = 2, 2, 3
WE3_SIGMA, WE3_K, WE3_M = 1, 4, 5
WE4_RUN = 8

# Nelson rules (Nelson, J. Quality Technology 16(4), 1984). Run lengths and sigma multiples.
NEL1_SIGMA = 3
NEL2_RUN = 9
NEL3_RUN = 6
NEL4_RUN = 14
NEL5_SIGMA, NEL5_K, NEL5_M = 2, 2, 3
NEL6_SIGMA, NEL6_K, NEL6_M = 1, 4, 5
NEL7_RUN, NEL7_SIGMA = 15, 1
NEL8_RUN, NEL8_SIGMA = 8, 1

# Assumption checks (--assumptions).
DAT_MIN_N = 8
AD_STAR_CRIT = 0.752  # 5 % critical value, estimated mean and s (D'Agostino and Stephens, 1986)
R1_SIGMAS = 2         # DAT002 when |r1| > R1_SIGMAS / sqrt(n)

# Attribute charts (p and u).
ATT_BASELINE_DEFAULT = 20
ATT_SIGMA = 3

# Capability thresholds.
CPK_WARN = 1.33  # CAP001 below this
CPK_FAIL = 1.00  # CAP002 below this
