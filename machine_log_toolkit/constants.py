"""All chart constants and thresholds. No other module holds a constant value.

Source: D. C. Montgomery, Introduction to Statistical Quality Control
(table of factors for control charts); ISO 7870-2 tables agree.
"""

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

# Subgroup size limits for the charts.
MIN_SUBGROUP = 1
MAX_SUBGROUP = 10

# Baseline: number of subgroups or points that set the limits.
BASELINE_DEFAULT = 25
BASELINE_MIN = 20

# Western Electric rules (1956 handbook).
WE1_SIGMA = 3
WE2_SIGMA, WE2_K, WE2_M = 2, 2, 3
WE3_SIGMA, WE3_K, WE3_M = 1, 4, 5
WE4_RUN = 8

# Capability thresholds.
CPK_WARN = 1.33  # CAP001 below this
CPK_FAIL = 1.00  # CAP002 below this
