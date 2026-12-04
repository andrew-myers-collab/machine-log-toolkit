# machine-log-toolkit

[![ci](https://github.com/andrew-myers-collab/machine-log-toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/machine-log-toolkit/actions/workflows/ci.yml)

## Problem

Machines write measurement logs in different formats, and process-capability work needs one clean table first. This tool reads CSV, JSONL, and key=value logs into one record type and rejects bad lines with a reason. It draws X-bar/R, X-bar/S, and I-MR control charts as SVG, flags the Western Electric rules (and optionally the Nelson rules), computes Cp, Cpk, Pp, and Ppk, checks normality and independence on request, and charts p and u attribute data. It uses the Python standard library only.

## Quick start

Python 3.11 or later. No install step.

```
python -m machine_log_toolkit report samples/presses.csv --specs samples/specs.json --baseline 25
python -m machine_log_toolkit parse samples/presses.kv --out records.csv
python -m machine_log_toolkit chart samples/presses.csv --characteristic wall_mm --type xbar-r --specs samples/specs.json --out out
python -m unittest discover -s tests
python tools/gen_samples.py          # rewrite samples/ (same bytes every run)
python tools/ci_check.py demo-v2     # run the v2 features on the samples (assumptions, Nelson, X-bar/S, attr)
```

| Command | Exit codes |
|---|---|
| `parse LOG [--format auto\|csv\|jsonl\|kv] [--out records.csv]` | 0 all lines good, 1 a line was rejected, 2 usage error |
| `chart LOG --characteristic NAME [--type xbar-r\|imr\|xbar-s] [--rules we\|nelson\|both] --specs SPECS.json [--baseline 25] [--size N] --out DIR` | 0, or 2 on usage or data error |
| `report LOG --specs SPECS.json [--baseline 25] [--size N] [--type xbar-s] [--rules we\|nelson\|both] [--assumptions] [--json OUT.json] [--svg-dir out]` | 0 no rule fired and Cpk >= 1.33 everywhere, 1 otherwise, 2 usage or data error |
| `attr FILE.csv --type p\|u [--baseline 20] [--json OUT.json] [--svg-dir DIR]` | 0 no point beyond a limit, 1 a point beyond, 2 input error |

Rejected lines go to stderr as `line N: LOGxxx message`. `report` writes one SVG per characteristic to `out/` (change with `--svg-dir`). `--size N` sets the subgroup size when the log has no subgroup column. If the chart type is not given, subgroup size 1 gives I-MR and 2 to 10 gives X-bar/R.

New options (all off by default; without them the output, SVG files, exit codes, and `mlt-capability/1` export are the same as before):

- `--assumptions` (report) adds one line per characteristic, for example `  assumptions  AD* 0.41  r1 0.12`, plus the codes that fire. The checks run on the I values or the subgroup means in file order. They do not change the exit code. The export gets an `"assumptions": {"ad_star", "r1", "flags"}` key per characteristic only with this flag.
- `--rules we|nelson|both` (report and chart) picks the rule set for the X or I panel. `we` is the default. The R, MR, and S panel rule (WE1R, WE1S) always runs. `nelson` and `both` leave out nothing: NEL1, NEL5, and NEL6 use the same thresholds as WE1, WE2, and WE3, so `both` lists them twice.
- `--type xbar-s` (chart and report) draws X-bar/S and accepts subgroup sizes 2 to 25. Without it, sizes above 10 stay SUB001. With `report --type xbar-s`, a characteristic with subgroup size 1 stays I-MR.
- `attr` reads a CSV with the header `period,count,size`. Exit 1 if a point is beyond a limit. `--json` writes `mlt-attributes/1` (keys `schema, source, type, baseline, center, points, findings`). `--svg-dir` is optional; no SVG is written without it.

## Input formats

```
CSV    timestamp,machine,characteristic,subgroup,value
       2026-11-10T08:00:00,M01,bore_mm,1,12.003
JSONL  {"ts":"2026-11-10T08:00:00","machine":"M01","char":"bore_mm","sg":1,"value":12.003}
KV     2026-11-10T08:00:00 machine=M01 char=bore_mm sg=1 value=12.003
Specs  {"bore_mm":{"lsl":11.98,"usl":12.02,"target":12.0}}
```

JSONL also accepts `timestamp`, `characteristic`, and `subgroup` as keys. The subgroup is optional. Auto detect: the first non-blank line starts with `{` (JSONL), contains `=` (KV), or else is CSV.

## Constants and formulas

Factors from Montgomery, *Introduction to Statistical Quality Control*; the ISO 7870-2 tables agree. All of them are in `machine_log_toolkit/constants.py` and nowhere else.

| n | A2 | D3 | D4 | d2 |
|---|---|---|---|---|
| 2 | 1.880 | 0 | 3.267 | 1.128 |
| 3 | 1.023 | 0 | 2.574 | 1.693 |
| 4 | 0.729 | 0 | 2.282 | 2.059 |
| 5 | 0.577 | 0 | 2.114 | 2.326 |
| 6 | 0.483 | 0 | 2.004 | 2.534 |
| 7 | 0.419 | 0.076 | 1.924 | 2.704 |
| 8 | 0.373 | 0.136 | 1.864 | 2.847 |
| 9 | 0.337 | 0.184 | 1.816 | 2.970 |
| 10 | 0.308 | 0.223 | 1.777 | 3.078 |

| Chart | Center line | Limits | sigma_within | sigma for rules |
|---|---|---|---|---|
| X-bar | x-bar-bar (baseline) | x-bar-bar +/- A2 R-bar | R-bar / d2(n) | A2 R-bar / 3 |
| R | R-bar | D3 R-bar, D4 R-bar | | |
| I | mean of baseline | CL +/- E2 MR-bar, E2 = 3/d2 = 2.660 | MR-bar / 1.128 | MR-bar / 1.128 |
| MR | MR-bar | 0, 3.267 MR-bar | | |

X-bar/S constants are computed in `constants.py` from the formulas, not typed in: `c4(n) = sqrt(2/(n-1)) Gamma(n/2) / Gamma((n-1)/2)`, `A3 = 3 / (c4 sqrt n)`, `B3 = max(0, 1 - 3 sqrt(1 - c4^2) / c4)`, `B4 = 1 + 3 sqrt(1 - c4^2) / c4`, for n = 2 to 25. The tests compare n = 5, 10, 25 with the Montgomery table to 3 decimals.

| Chart | Center line | Limits | sigma_within | sigma for rules |
|---|---|---|---|---|
| X-bar (S) | x-bar-bar (baseline) | x-bar-bar +/- A3 s-bar | s-bar / c4(n) | A3 s-bar / 3 |
| S | s-bar | B3 s-bar, B4 s-bar | | |
| p | p-bar = sum d / sum n (baseline) | p-bar +/- 3 sqrt(p-bar (1 - p-bar) / n_i), LCL at least 0 | | |
| u | u-bar = sum c / sum n (baseline) | u-bar +/- 3 sqrt(u-bar / n_i), LCL at least 0 | | |

The `--assumptions` statistics: `AD* = A2 (1 + 0.75/n + 2.25/n^2)` with `A2 = -n - (1/n) sum (2i-1)[ln F(z_i) + ln(1 - F(z_(n+1-i)))]` on the sorted z-scores (mean and s estimated, F is the normal CDF); `r1 = sum (x_i - m)(x_(i+1) - m) / sum (x_i - m)^2`. Attribute charts: the baseline is the first `--baseline` periods (default 20, minimum 20); every period is then tested against its own limits.

Capability: Cp = (USL - LSL) / 6 sigma_within; Cpk = min(USL - mean, mean - LSL) / 3 sigma_within; Pp and Ppk use the same formulas with s, the sample standard deviation (n-1) of all individual values. The mean is the mean of all points, not of the baseline. If a sigma is 0, the index is `n/a` (`null` in JSON).

## Rules and codes

| Code | Meaning |
|---|---|
| WE1 | One X or I point beyond UCL or LCL. A point on a limit is not beyond it. |
| WE2 | Two of three consecutive points beyond 2 sigma on the same side. Reported at the later point of the pair. |
| WE3 | Four of five consecutive points beyond 1 sigma on the same side. Reported at the last qualifying point. |
| WE4 | Eight consecutive points on the same side of CL (1956 handbook value; NEL2 is the nine-point Nelson version). One hit per run, with the first index and the full run length. A point on CL ends a run. |
| WE1R | One R or MR point beyond its UCL. |
| WE1S | One S point beyond its UCL (X-bar/S charts; replaces WE1R there). |
| NEL1 | One point beyond 3 sigma. |
| NEL2 | Nine in a row on one side of CL. One hit per run (first index, run length). |
| NEL3 | Six in a row steadily rising or falling (each step strictly up, or strictly down). One hit per run. |
| NEL4 | Fourteen in a row alternating up and down. One hit per run. |
| NEL5 | Two of three beyond 2 sigma, same side. Reported at the last qualifying point. |
| NEL6 | Four of five beyond 1 sigma, same side. Reported at the last qualifying point. |
| NEL7 | Fifteen in a row within 1 sigma of CL, either side (strictly inside). One hit per run. |
| NEL8 | Eight in a row beyond 1 sigma of CL, either side. One hit per run. |
| DAT001 | Anderson-Darling AD* above 0.752 (5 % critical value, estimated mean and s): the data may not be normal (warning). |
| DAT002 | Lag-1 autocorrelation \|r1\| above 2 / sqrt(n): the data may not be independent (warning). |
| DAT003 | Fewer than 8 points; the checks are skipped (note). |
| ATT1 | An attribute chart point beyond a limit. A point on a limit is not beyond it. |
| ATT001 | Count above size on a p chart. |
| ATT002 | Count negative or not an integer. |
| ATT003 | Size 0 or below. |
| ATT004 | Attribute file unreadable, wrong header, or a row is not `period,count,size` with numbers. |
| CAP001 | Cpk < 1.33 (warning). |
| CAP002 | Cpk < 1.00 (fail). Shown in place of CAP001. |
| CAP003 | Mean outside LSL..USL. |
| LOG001 | Required field missing or blank. |
| LOG002 | Value is not a finite number. |
| LOG003 | Timestamp is not ISO 8601. |
| LOG004 | Line does not match the selected format (also a bad subgroup number). |
| LOG005 | Duplicate (machine, characteristic, timestamp). |
| SUB001 | Subgroup sizes differ, or size outside 1 to 10 (2 to 25 with `--type xbar-s`), or chart type does not fit the size. |
| SUB002 | A final short subgroup was dropped (a note, not an error). |
| BASE001 | Baseline below 20, or fewer subgroups, points, or periods than the baseline (also for `attr`). |

## Sample output

```
$ python -m machine_log_toolkit report samples/presses.csv --specs samples/specs.json --baseline 25
line 13: LOG001 field 'value' missing
line 301: LOG002 value 'NaN' is not finite
line 321: LOG003 timestamp '10/11/2026' is not ISO 8601
line 332: LOG005 duplicate of machine M04, length_mm, 2026-11-10T14:06:00
bore_mm  type I-MR  n 60  Cp 1.627  Cpk 1.553  WE1 at 30  WE2 at 37  WE3 at 44  WE4 from 50 (run 8)
  I     CL 11.9999  UCL 12.0122  LCL 11.9876
  MR    CL 0.00462092  UCL 0.0150965  LCL 0
  subgroup size 1  sigma_within 0.00409656  mean 12.0009  Pp 1.733  Ppk 1.654
wall_mm  type X-bar/R  n 40  Cp 2.221  Cpk 2.205  WE1 at 30  WE1R at 35
  X-bar CL 2.99995  UCL 3.008  LCL 2.99189
  R     CL 0.0139629  UCL 0.0295176  LCL 0
  subgroup size 5  sigma_within 0.00600298  mean 3.00029  Pp 1.907  Ppk 1.894
shaft_mm  type I-MR  n 60  Cp 1.877  Cpk 0.617  CAP002
  I     CL 10.0201  UCL 10.0361  LCL 10.0042
  MR    CL 0.00600988  UCL 0.0196343  LCL 0
  subgroup size 1  sigma_within 0.0053279  mean 10.0201  Pp 3.117  Ppk 1.024
length_mm  type I-MR  n 60  Cp 2.032  Cpk 2.031  OK
  I     CL 99.9976  UCL 100.244  LCL 99.7515
  MR    CL 0.0925244  UCL 0.302277  LCL 0
  subgroup size 1  sigma_within 0.0820252  mean 100  Pp 3.657  Ppk 3.655
rejected lines: 4
```

Exit code 1. `n` is the number of plotted points (subgroups for X-bar/R).

Attribute chart on the synthetic sample (`python -m machine_log_toolkit attr samples/attributes.csv --type p`, exit 1):

```
attr p  periods 30  baseline 20  p-bar 0.0504587
  ATT1 at P25  p 0.197674  UCL 0.121269
```

![bore_mm I-MR chart](docs/bore_mm_imr.svg)

`--json OUT.json` writes the `mlt-capability/1` export: the same limits, capability indices, flags, and rule hits as full-precision numbers, with fixed key order and no timestamp, so two runs give identical bytes.

## Design notes

- Limits come from the baseline only (the first `--baseline` subgroups or points, default 25, minimum 20). The rules run on all points. This keeps a later shift from widening the limits that should detect it.
- sigma_within (from R-bar or MR-bar) drives Cp and Cpk. The overall sample standard deviation drives Pp and Ppk. The two are never mixed. A drift or a shift makes Pp smaller than Cp.
- Records stay in file order; the tool assumes the log is in time order.
- Bad lines are rejected with a code, never fixed in silence.
- SVG is written as text: 800 x 500, no scripts, no external fonts.

## Limits

- The limits and the capability indices still assume normal, independent data. `--assumptions` only warns (DAT001, DAT002); it does not correct anything. The Anderson-Darling critical value is a fixed 5 % value for estimated mean and s, and the checks need at least 8 points.
- The sample logs alternate above and below the center line by design, so Nelson NEL4 and NEL7 fire on them and DAT002 shows a negative r1. This is a property of the synthetic data.
- No CUSUM, EWMA, or non-normal capability. No live streaming.
- Attribute charts: p and u only, no np or c, and no Laney correction for overdispersion. The u chart accepts any positive size (area of opportunity).
- The tool checks the rules and indices listed above. It does not claim compliance with ISO 7870-2, ISO 22514, or any other standard, and its output needs review by a qualified engineer.

## References

- ISO 7870-2:2023, Control charts, Part 2: Shewhart control charts (edition 2). The tool computes the statistics listed above; it does not claim conformity to this or any other standard.
- ISO 22514-1 and ISO 22514-2, Statistical methods in process management, capability and performance (check the current editions).
- W. Nelson, "The Shewhart Control Chart - Tests for Special Causes", Journal of Quality Technology 16(4), 1984.
- R. B. D'Agostino and M. A. Stephens (eds.), *Goodness-of-Fit Techniques*, 1986 (Anderson-Darling critical value 0.752).
- Western Electric Company, *Statistical Quality Control Handbook*, 1956.
- D. C. Montgomery, *Introduction to Statistical Quality Control* (table of chart constants).

All data is synthetic. Machine names (M01 to M04) and characteristics are invented; `tools/gen_samples.py` creates them from a fixed seed (`random.Random(2026)`).

License: MIT.

## License

MIT. See [LICENSE](LICENSE).
