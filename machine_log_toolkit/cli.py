"""Command line: parse, chart, report."""
import argparse
import json
import math
import os
import sys

from . import constants as C
from .capability import capability
from .charts import TYPE_LABEL, ChartError, build_subgroups, compute_chart
from .parsers import parse_file, write_csv
from .rules import RULE_ORDER, position, sort_hits, we1_range, we_rules
from .svg import render


class UsageError(Exception):
    pass


def load_specs(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise UsageError(f"cannot read specs {path}: {e}")
    if not isinstance(data, dict):
        raise UsageError("specs file must be a JSON object")
    specs = {}
    for name, s in data.items():
        try:
            lsl, usl = float(s["lsl"]), float(s["usl"])
        except (TypeError, KeyError, ValueError):
            raise UsageError(f"spec for {name}: lsl and usl are required numbers")
        if not (math.isfinite(lsl) and math.isfinite(usl) and lsl < usl):
            raise UsageError(f"spec for {name}: lsl must be less than usl")
        target = s.get("target")
        specs[name] = {"lsl": lsl, "usl": usl, "target": None if target is None else float(target)}
    return specs


def read_log(path, fmt):
    if not os.path.isfile(path):
        raise UsageError(f"log file not found: {path}")
    records, errors, fmt = parse_file(path, fmt)
    for no, code, msg in errors:
        print(f"line {no}: {code} {msg}", file=sys.stderr)
    return records, errors, fmt


def characteristics(records):
    return list(dict.fromkeys(r.characteristic for r in records))


def analyze(records, name, spec, chart_type, baseline, size):
    """Chart, rules, and capability for one characteristic."""
    groups, notes = build_subgroups([r for r in records if r.characteristic == name], size)
    chart = compute_chart(groups, chart_type, baseline)
    x = chart.limits["x"]
    hits = we_rules(chart.points, x["cl"], chart.sigma_rules, x["ucl"], x["lcl"])
    hits = sort_hits(hits + we1_range(chart.rpoints, chart.limits["r"]["ucl"]))
    cap, flags = capability(chart.values, chart.sigma_within, spec["lsl"], spec["usl"])
    flags += [n.split()[0] for n in notes]
    return {"name": name, "chart": chart, "hits": hits, "capability": cap, "flags": flags, "spec": spec, "notes": notes}


def svg_path(out_dir, result):
    return os.path.join(out_dir, f"{result['name']}_{result['chart'].type}.svg")


def write_svg(out_dir, result):
    os.makedirs(out_dir, exist_ok=True)
    s = result["spec"]
    title = f"{result['name']}  LSL {s['lsl']:g}  USL {s['usl']:g}"
    path = svg_path(out_dir, result)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(render(result["chart"], result["hits"], title))
    return path


def fmt_index(v):
    return "n/a" if v is None else f"{v:.3f}"


def hit_text(h):
    if h["rule"] == "WE4":
        return f"WE4 from {h['first_index']} (run {h['run_length']})"
    return f"{h['rule']} at {h['index']}"


def report_block(r):
    c, cap = r["chart"], r["capability"]
    hits = sorted(r["hits"], key=lambda h: (RULE_ORDER.index(h["rule"]), position(h)))
    tail = [hit_text(h) for h in hits] + r["flags"]
    lines = [f"{r['name']}  type {TYPE_LABEL[c.type]}  n {len(c.points)}  "
             f"Cp {fmt_index(cap['cp'])}  Cpk {fmt_index(cap['cpk'])}  " + ("  ".join(tail) or "OK")]
    xn, rn = ("I", "MR") if c.type == "imr" else ("X-bar", "R")
    for label, key in ((xn, "x"), (rn, "r")):
        lim = c.limits[key]
        lines.append(f"  {label:<6}CL {lim['cl']:.6g}  UCL {lim['ucl']:.6g}  LCL {lim['lcl']:.6g}")
    lines.append(f"  subgroup size {c.subgroup_size}  sigma_within {c.sigma_within:.6g}  mean {cap['mean']:.6g}  "
                 f"Pp {fmt_index(cap['pp'])}  Ppk {fmt_index(cap['ppk'])}")
    for note in r["notes"]:
        lines.append(f"  {note}")
    return "\n".join(lines)


def export(results, source, baseline):
    """Build the mlt-capability/1 export object (key order is fixed)."""
    chars = []
    for r in results:
        c = r["chart"]
        chars.append({
            "name": r["name"],
            "type": c.type,
            "subgroup_size": c.subgroup_size,
            "n": len(c.points),
            "limits": c.limits,
            "sigma_within": c.sigma_within,
            "spec": r["spec"],
            "capability": r["capability"],
            "flags": r["flags"],
            "rule_hits": r["hits"],
        })
    return {"schema": "mlt-capability/1", "source": os.path.basename(source), "baseline": baseline,
            "characteristics": chars}


def cmd_parse(a):
    records, errors, fmt = read_log(a.log, a.format)
    print(f"format {fmt}  records {len(records)}  rejected {len(errors)}")
    for name in characteristics(records):
        print(f"  {name}  {sum(r.characteristic == name for r in records)}")
    if a.out:
        write_csv(records, a.out)
        print(f"wrote {a.out}")
    return 1 if errors else 0


def cmd_chart(a):
    specs = load_specs(a.specs)
    records, _, _ = read_log(a.log, a.format)
    if a.characteristic not in characteristics(records):
        raise UsageError(f"characteristic {a.characteristic} not in log")
    if a.characteristic not in specs:
        raise UsageError(f"characteristic {a.characteristic} not in specs")
    r = analyze(records, a.characteristic, specs[a.characteristic], a.type, a.baseline, a.size)
    print(f"wrote {write_svg(a.out, r)}")
    return 0


def cmd_report(a):
    specs = load_specs(a.specs)
    records, errors, _ = read_log(a.log, a.format)
    results = []
    for name in characteristics(records):
        if name not in specs:
            print(f"{name}: no spec, skipped", file=sys.stderr)
            continue
        r = analyze(records, name, specs[name], None, a.baseline, a.size)
        write_svg(a.svg_dir, r)
        results.append(r)
        print(report_block(r))
    print(f"rejected lines: {len(errors)}")
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(export(results, a.log, a.baseline), f, indent=2)
            f.write("\n")
    ok = all(not r["hits"] and r["capability"]["cpk"] is not None and r["capability"]["cpk"] >= C.CPK_WARN
             for r in results)
    return 0 if ok else 1


def build_parser():
    p = argparse.ArgumentParser(prog="machine_log_toolkit", description="Machine log SPC toolkit")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("log")
        sp.add_argument("--format", choices=["auto", "csv", "jsonl", "kv"], default="auto")

    sp = sub.add_parser("parse", help="parse a log and list rejected lines")
    common(sp)
    sp.add_argument("--out", help="write accepted records to this CSV file")
    sp.set_defaults(func=cmd_parse)

    for name, func in (("chart", cmd_chart), ("report", cmd_report)):
        sp = sub.add_parser(name)
        common(sp)
        sp.add_argument("--specs", required=True)
        sp.add_argument("--baseline", type=int, default=C.BASELINE_DEFAULT)
        sp.add_argument("--size", type=int, help="subgroup size when the log has no subgroup column")
        sp.set_defaults(func=func)
        if name == "chart":
            sp.add_argument("--characteristic", required=True)
            sp.add_argument("--type", choices=["xbar-r", "imr"])
            sp.add_argument("--out", required=True, help="output folder for the SVG")
        else:
            sp.add_argument("--json", help="write the mlt-capability/1 export")
            sp.add_argument("--svg-dir", default="out", help="folder for SVG charts (default out)")
    return p


def main(argv=None):
    try:
        a = build_parser().parse_args(argv)
    except SystemExit as e:
        return e.code
    try:
        return a.func(a)
    except (UsageError, ChartError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
