import ast
import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import json
import hashlib

import benchmark as b


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.conf = json.loads(b.MANIFEST.read_text())
        self.spec = dict(horizon=2, metric="MAE", development_start="0004", holdout_start="0007")
        self.a = self.conf["correction_alpha_percent"]

    def test_ties_and_negative_exactness(self):
        self.assertEqual([b.rounded(n, 2) for n in [-5, -3, -1, 1, 3, 5]], [-2, -2, 0, 0, 2, 2])
        self.assertEqual(b.encode("1.2345", 1000), 1234)
        self.assertEqual(b.encode("-1.2355", 1000), -1236)
        self.assertIsNone(b.encode("NA", 1000))
        with self.assertRaises(ValueError):
            b.encode("Infinity", 1000)

    def test_zero_cut_and_causal_suffix(self):
        y = [17, None, 20, -70, 100, 2, 3, 4]
        f = dict(b.causal_forecasts(y, self.spec, 1000, self.a))
        for row in f.values():
            self.assertEqual(row["cut_0"], row["persistence"])
        for origin in range(len(y)):
            changed = y[:origin+1] + [999999]*(len(y)-origin-1)
            new = dict(b.causal_forecasts(changed, self.spec, 1000, self.a))
            self.assertEqual(f[origin+2], new[origin+2])

    def test_missing_outcome_and_origin_are_not_zero(self):
        y = [0, 1, 2, None, 4, 5, 6, 7, None, 9]
        times = [f"{i:04}" for i in range(len(y))]
        result = b.score(y, times, self.spec, self.conf)
        self.assertEqual(result["development"]["missing_origin"], 1)
        self.assertEqual(result["holdout"]["missing_outcome"], 1)
        for phase in ["development", "holdout"]:
            r = result[phase]
            self.assertEqual(r["planned"], r["paired"]+r["missing_outcome"]+r["missing_origin"])
            self.assertEqual(r["loss_denominator"], 1000*r["paired"])

    def test_holdout_does_not_select_models(self):
        y = [10, 20, 40, 30, 45, 51, 90, 8, 9, 1]
        times = [f"{i:04}" for i in range(len(y))]
        first = b.score(y, times, self.spec, self.conf)
        second = b.score(y[:7]+[99999, -777, 900000], times, self.spec, self.conf)
        for key in ["development", "selected_baseline", "selected_candidate"]:
            self.assertEqual(first[key], second[key])

    def test_exact_brier(self):
        spec = dict(self.spec, horizon=1, metric="Brier", lower_bound=0, upper_bound=1)
        y = [0, 0, 0, 1000, 0, 1000, 0, 1000, 0, 1000]
        r = b.score(y, [f"{i:04}" for i in range(len(y))], spec, self.conf)
        self.assertEqual(r["holdout"]["loss_numerator"]["persistence"], 3_000_000)
        self.assertEqual(r["holdout"]["loss_denominator"], 3_000_000)

    def test_unmodified_source_and_tamper_rejection(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/"x.csv"
            original = b"date,precipitation\n2015-01-01,0\n2015-01-03,13\n"
            p.write_bytes(original)
            spec = dict(self.conf["datasets"][3], filename=p.name,
                        sha256=hashlib.sha256(original).hexdigest())
            dates, values = b.read_archive(Path(folder), spec, 1000)
            self.assertEqual(dates, ["2015-01-01", "2015-01-02", "2015-01-03"])
            self.assertEqual(values, [[0, None, 1000]])
            p.write_bytes(original+b"2015-01-04,0\n")
            with self.assertRaisesRegex(ValueError, "source hash mismatch"):
                b.read_archive(Path(folder), spec, 1000)

    def test_certificate_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/"cert.json"
            p.write_text('{"certificate_sha256":"altered"}')
            with patch.object(b, "run", return_value={"certificate_sha256":"actual"}):
                with self.assertRaisesRegex(ValueError, "certificate replay mismatch"):
                    b.verify(Path(folder), p)

    def test_matrix_covers_existing_catalog(self):
        source = b.HERE.parents[1]/"recognition_ops"/"contracts.py"
        # Read the catalog structurally so this test has no service dependencies.
        tree = ast.parse(source.read_text())
        ids = {node.args[0].value for node in ast.walk(tree)
               if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
               and node.func.id == "_app" and isinstance(node.args[0], ast.Constant)}
        with (b.HERE/"application_matrix.tsv").open(newline="") as f:
            matrix = list(csv.DictReader(f, delimiter="\t"))
        self.assertEqual(len(matrix), 30)
        self.assertEqual(len(ids), 30)
        self.assertEqual({r["contract_id"] for r in matrix}, ids)
        self.assertTrue(all(all(r.values()) for r in matrix))
        for spec in self.conf["datasets"]:
            self.assertIn(spec["application"], ids)


if __name__ == "__main__":
    unittest.main()
