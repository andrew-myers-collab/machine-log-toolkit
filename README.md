# machine-log-toolkit

[![ci](https://github.com/andrew-myers-collab/machine-log-toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/machine-log-toolkit/actions/workflows/ci.yml)

## Problem

Machines write measurement logs in different formats, and process-capability work needs one clean table first. This tool reads CSV, JSONL, and key=value logs into one record type and rejects bad lines with a reason. It draws X-bar/R and I-MR control charts as SVG, flags the four Western Electric rules, and computes Cp, Cpk, Pp, and Ppk. It uses the Python standard library only.

## Quick start

Python 3.11 or later. No install step.

```
python -m machine_log_toolkit report samples/presses.csv --specs samples/specs.json --baseline 25
python -m machine_log_toolkit parse samples/presses.kv --out records.csv
python -m machine_log_toolkit chart samples/presses.csv --characteristic wall_mm --type xbar-r --specs samples/specs.json --out out
python -m unittest discover -s tests
python tools/gen_samples.py          # rewrite samples/ (same bytes every run)
```

| Command | Exit codes |
|---|---|
| `parse LOG [--format auto\|csv\|jsonl\|kv] [--out records.csv]` | 0 all lines good, 1 a line was rejected, 2 usage error |
| `chart LOG --characteristic NAME [--type xbar-r\|imr] --specs SPECS.json [--baseline 25] [--size N] --out DIR` | 0, or 2 on usage or data error |
| `report LOG --specs SPECS.json [--baseline 25] [--size N] [--json OUT.json] [--svg-dir out]` | 0 no rule fired and Cpk >= 1.33 everywhere, 1 otherwise, 2 usage or data error |

Rejected lines go to stderr as `line N: LOGxxx message`. `report` writes one SVG per characteristic to `out/` (change with `--svg-dir`). `--size N` sets the subgroup size when the log has no subgroup column. If the chart type is not given, subgroup size 1 gives I-MR and 2 to 10 gives X-bar/R.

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

Capability: Cp = (USL - LSL) / 6 sigma_within; Cpk = min(USL - mean, mean - LSL) / 3 sigma_within; Pp and Ppk use the same formulas with s, the sample standard deviation (n-1) of all individual values. The mean is the mean of all points, not of the baseline. If a sigma is 0, the index is `n/a` (`null` in JSON).

## Rules and codes

| Code | Meaning |
|---|---|
| WE1 | One X or I point beyond UCL or LCL. A point on a limit is not beyond it. |
| WE2 | Two of three consecutive points beyond 2 sigma on the same side. Reported at the later point of the pair. |
| WE3 | Four of five consecutive points beyond 1 sigma on the same side. Reported at the last qualifying point. |
| WE4 | Eight consecutive points on the same side of CL (1956 handbook value; not the nine-point Nelson rule). One hit per run, with the first index and the full run length. A point on CL ends a run. |
| WE1R | One R or MR point beyond its UCL. |
| CAP001 | Cpk < 1.33 (warning). |
| CAP002 | Cpk < 1.00 (fail). Shown in place of CAP001. |
| CAP003 | Mean outside LSL..USL. |
| LOG001 | Required field missing or blank. |
| LOG002 | Value is not a finite number. |
| LOG003 | Timestamp is not ISO 8601. |
| LOG004 | Line does not match the selected format (also a bad subgroup number). |
| LOG005 | Duplicate (machine, characteristic, timestamp). |
| SUB001 | Subgroup sizes differ, or size outside 1 to 10, or chart type does not fit the size. |
| SUB002 | A final short subgroup was dropped (a note, not an error). |
| BASE001 | Baseline below 20, or fewer subgroups than the baseline. |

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

![bore_mm I-MR chart](docs/bore_mm_imr.svg)

`--json OUT.json` writes the `mlt-capability/1` export: the same limits, capability indices, flags, and rule hits as full-precision numbers, with fixed key order and no timestamp, so two runs give identical bytes.

## Design notes

- Limits come from the baseline only (the first `--baseline` subgroups or points, default 25, minimum 20). The rules run on all points. This keeps a later shift from widening the limits that should detect it.
- sigma_within (from R-bar or MR-bar) drives Cp and Cpk. The overall sample standard deviation drives Pp and Ppk. The two are never mixed. A drift or a shift makes Pp smaller than Cp.
- Records stay in file order; the tool assumes the log is in time order.
- Bad lines are rejected with a code, never fixed in silence.
- SVG is written as text: 800 x 500, no scripts, no external fonts.

## Limits

- Assumes normal, independent data. Autocorrelated or non-normal data gives wrong limits and wrong capability indices.
- Western Electric rules 1 to 4 only. No Nelson rules, CUSUM, EWMA, attribute charts (p, u), or non-normal capability.
- Subgroup sizes 1 to 10 only. No live streaming.
- The tool checks the rules and indices listed above. It does not claim compliance with ISO 7870-2, ISO 22514, or any other standard, and its output needs review by a qualified engineer.

## References

- ISO 7870-2:2023, Control charts, Part 2: Shewhart control charts (check for a newer edition).
- ISO 22514-1 and ISO 22514-2, Statistical methods in process management, capability and performance (check the current editions).
- Western Electric Company, *Statistical Quality Control Handbook*, 1956.
- D. C. Montgomery, *Introduction to Statistical Quality Control* (table of chart constants).

All data is synthetic. Machine names (M01 to M04) and characteristics are invented; `tools/gen_samples.py` creates them from a fixed seed (`random.Random(2026)`).

License: MIT.

## License

MIT. See [LICENSE](LICENSE).
