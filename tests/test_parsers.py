import os
import unittest

from machine_log_toolkit.parsers import Record, detect_format, parse_file, parse_lines

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
HEADER = "timestamp,machine,characteristic,subgroup,value"
GOOD = Record("2026-11-10T08:00:00", "M01", "bore_mm", 1, 12.003)


def codes(errors):
    return [e[1] for e in errors]


class TestFormats(unittest.TestCase):
    def test_csv_good_line(self):
        recs, errs, _ = parse_lines([HEADER, "2026-11-10T08:00:00,M01,bore_mm,1,12.003"], "csv")
        self.assertEqual((recs, errs), ([GOOD], []))

    def test_jsonl_good_line(self):
        line = '{"ts":"2026-11-10T08:00:00","machine":"M01","char":"bore_mm","sg":1,"value":12.003}'
        recs, errs, _ = parse_lines([line], "jsonl")
        self.assertEqual((recs, errs), ([GOOD], []))

    def test_kv_good_line(self):
        recs, errs, _ = parse_lines(["2026-11-10T08:00:00 machine=M01 char=bore_mm sg=1 value=12.003"], "kv")
        self.assertEqual((recs, errs), ([GOOD], []))

    def test_auto_detect(self):
        self.assertEqual(detect_format(["", '{"ts":1}']), "jsonl")
        self.assertEqual(detect_format(["2026-11-10T08:00:00 machine=M01"]), "kv")
        self.assertEqual(detect_format([HEADER]), "csv")


class TestDefects(unittest.TestCase):
    def check(self, line, code):
        _, errs, _ = parse_lines([HEADER, line], "csv")
        self.assertEqual(codes(errs), [code])
        self.assertEqual(errs[0][0], 2)

    def test_log001_field_missing(self):
        self.check("2026-11-10T08:00:00,,bore_mm,1,12.0", "LOG001")

    def test_log002_not_finite(self):
        self.check("2026-11-10T08:00:00,M01,bore_mm,1,NaN", "LOG002")
        self.check("2026-11-10T08:00:00,M01,bore_mm,1,abc", "LOG002")

    def test_log003_timestamp(self):
        self.check("10/11/2026,M01,bore_mm,1,12.0", "LOG003")

    def test_log004_wrong_format(self):
        _, errs, _ = parse_lines(["2026-11-10T08:00:00 machine=M01 char=x value=1"], "jsonl")
        self.assertEqual(codes(errs), ["LOG004"])
        self.check("2026-11-10T08:00:00,M01,bore_mm,12.0", "LOG004")

    def test_log005_duplicate(self):
        line = "2026-11-10T08:00:00,M01,bore_mm,1,12.0"
        recs, errs, _ = parse_lines([HEADER, line, line], "csv")
        self.assertEqual(len(recs), 1)
        self.assertEqual(errs[0][:2], (3, "LOG005"))


class TestSamples(unittest.TestCase):
    def test_three_formats_equal(self):
        csv_recs, csv_errs, _ = parse_file(os.path.join(SAMPLES, "presses.csv"))
        jl_recs, jl_errs, f1 = parse_file(os.path.join(SAMPLES, "presses.jsonl"))
        kv_recs, kv_errs, f2 = parse_file(os.path.join(SAMPLES, "presses.kv"))
        self.assertEqual((f1, f2), ("jsonl", "kv"))
        self.assertEqual(sorted(codes(csv_errs)), ["LOG001", "LOG002", "LOG003", "LOG005"])
        self.assertEqual(jl_errs + kv_errs, [])
        self.assertEqual(csv_recs, jl_recs)
        self.assertEqual(csv_recs, kv_recs)
        self.assertEqual(len(csv_recs), 60 * 3 + 40 * 5)


if __name__ == "__main__":
    unittest.main()
