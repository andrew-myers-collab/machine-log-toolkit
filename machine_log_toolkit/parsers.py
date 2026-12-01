"""Parse CSV, JSONL, and key=value machine logs into one record type."""
import csv
import json
import math
from collections import namedtuple
from datetime import datetime

Record = namedtuple("Record", "ts machine characteristic subgroup value")

CSV_HEADER = ["timestamp", "machine", "characteristic", "subgroup", "value"]
FORMATS = ("csv", "jsonl", "kv")


def detect_format(lines):
    """Return the format of the first non-blank line."""
    for line in lines:
        text = line.strip()
        if not text:
            continue
        if text.startswith("{"):
            return "jsonl"
        if "=" in text:
            return "kv"
        return "csv"
    return "csv"


def _pick(d, *keys):
    for k in keys:
        if k in d:
            return d[k]
    return None


def _missing(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


def _validate(ts, machine, char, sg, value):
    """Return (Record, None) or (None, (code, message))."""
    for name, v in (("timestamp", ts), ("machine", machine), ("characteristic", char), ("value", value)):
        if _missing(v):
            return None, ("LOG001", f"field '{name}' missing")
    try:
        if isinstance(value, bool):
            raise ValueError
        number = float(value)
    except (TypeError, ValueError):
        return None, ("LOG002", f"value {value!r} is not a number")
    if not math.isfinite(number):
        return None, ("LOG002", f"value {value!r} is not finite")
    if not isinstance(ts, str):
        return None, ("LOG003", f"timestamp {ts!r} is not ISO 8601")
    try:
        datetime.fromisoformat(ts.strip())
    except ValueError:
        return None, ("LOG003", f"timestamp {ts!r} is not ISO 8601")
    if _missing(sg):
        sg = None
    else:
        try:
            if isinstance(sg, bool) or (isinstance(sg, float) and not sg.is_integer()):
                raise ValueError
            sg = int(sg) if not isinstance(sg, str) else int(sg.strip())
            if sg < 1:
                raise ValueError
        except (TypeError, ValueError):
            return None, ("LOG004", f"subgroup {sg!r} is not a positive integer")
    return Record(ts.strip(), str(machine).strip(), str(char).strip(), sg, number), None


def _fields_jsonl(line):
    try:
        d = json.loads(line)
    except json.JSONDecodeError:
        return None, ("LOG004", "line is not valid JSON")
    if not isinstance(d, dict):
        return None, ("LOG004", "line is not a JSON object")
    return (_pick(d, "ts", "timestamp"), d.get("machine"), _pick(d, "char", "characteristic"),
            _pick(d, "sg", "subgroup"), d.get("value")), None


def _fields_kv(line):
    tokens = line.split()
    d = {}
    if tokens and "=" not in tokens[0]:
        d["ts"] = tokens.pop(0)
    for tok in tokens:
        key, sep, val = tok.partition("=")
        if not sep or not key:
            return None, ("LOG004", f"token {tok!r} is not key=value")
        d[key] = val
    return (_pick(d, "ts", "timestamp"), d.get("machine"), _pick(d, "char", "characteristic"),
            _pick(d, "sg", "subgroup"), d.get("value")), None


def parse_lines(lines, fmt="auto"):
    """Parse text lines. Return (records, errors, fmt); errors are (line_no, code, message)."""
    lines = list(lines)
    if fmt == "auto":
        fmt = detect_format(lines)
    if fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r}")
    records, errors, seen = [], [], set()
    header = None
    for no, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line:
            continue
        if fmt == "csv":
            row = next(csv.reader([line]))
            if header is None:
                header = [c.strip() for c in row]
                if not set(CSV_HEADER) <= set(header):
                    errors.append((no, "LOG004", "CSV header must be " + ",".join(CSV_HEADER)))
                    header = CSV_HEADER
                continue
            if len(row) != len(header):
                fields, err = None, ("LOG004", f"expected {len(header)} fields, found {len(row)}")
            else:
                d = dict(zip(header, row))
                fields, err = (d["timestamp"], d["machine"], d["characteristic"], d["subgroup"], d["value"]), None
        elif fmt == "jsonl":
            fields, err = _fields_jsonl(line)
        else:
            fields, err = _fields_kv(line)
        if err is None:
            rec, err = _validate(*fields)
        if err is None:
            key = (rec.machine, rec.characteristic, rec.ts)
            if key in seen:
                err = ("LOG005", f"duplicate of machine {rec.machine}, {rec.characteristic}, {rec.ts}")
            else:
                seen.add(key)
                records.append(rec)
        if err is not None:
            errors.append((no, err[0], err[1]))
    return records, errors, fmt


def parse_file(path, fmt="auto"):
    with open(path, encoding="utf-8-sig") as f:
        return parse_lines(f.read().splitlines(), fmt)


def write_csv(records, path):
    """Write records in the CSV log format."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(CSV_HEADER)
        for r in records:
            w.writerow([r.ts, r.machine, r.characteristic, "" if r.subgroup is None else r.subgroup, repr(r.value)])
