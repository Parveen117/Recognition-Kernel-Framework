"""Local operator workflows against real temporary ledgers and synthetic data."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .__main__ import main
from . import application_cli
from .application_csv import MAX_BYTES, csv_template
from .contracts import catalog
from .store import Store
from .test_application_csv import csv_row, csv_text
from .test_contracts import NOW, sample_case, valid_examples


class ApplicationCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "evidence.sqlite3"
        self.now = "2026-12-16T10:00:00Z"
        self.store = Store(self.path, clock=lambda: self.now)
        _, _, context = sample_case()
        for source in context["sources"].values():
            self.store.add_source({key: value for key, value in source.items()
                                   if key not in {"created_at", "actor"}}, "admin")
        self.now = NOW
        self.serial = 0

    def prepare(self, app_id="ai.sum_reconciliation", changes=None, *, rows=None, raw=None):
        self.serial += 1
        _, profile, _ = sample_case(app_id)
        profile["id"] = f"policy-{self.serial}"
        self.store.add_profile(profile, "admin")
        row = csv_row(app_id, request_id=f"request-{self.serial}")
        row["profile_id"] = profile["id"]
        row.update(changes or {})
        values = [row] if rows is None else [{**row, **updates} for updates in rows]
        raw = csv_text(app_id, values).encode("utf-8") if raw is None else raw
        path = self.root / f"input-{self.serial}.csv"
        path.write_bytes(raw)
        return path, row

    def call(self, command, app_id, output, *, db=None, **options):
        arguments = [command, "--app-id", app_id, "--output", str(output)]
        if command != "application-template":
            arguments.extend(["--db", str(self.path if db is None else db)])
        for name, value in options.items():
            arguments.extend(["--" + name.replace("_", "-"), str(value)])
        stdout, stderr = io.StringIO(), io.StringIO()
        # Only the factory clock is injected. Parsing, SQLite preflight,
        # transaction, evaluation and private output writing remain real.
        with patch("applications.recognition_ops.application_cli.Store", return_value=self.store), \
             redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(arguments)
        return code, stdout.getvalue(), stderr.getvalue()

    def preview(self, app_id, csv_path, name="preview.json"):
        output = self.root / name
        code, stdout, stderr = self.call("application-preview", app_id, output, csv=csv_path)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(stderr, "")
        self.assertNotIn(str(csv_path), stdout)
        self.assertNotIn("asset-1", stdout)
        self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        return json.loads(output.read_text())

    def commit(self, app_id, csv_path, preview, name="receipt.json", **changes):
        options = {"csv": csv_path, "expected_sha256": preview["input"]["sha256"],
                   "expected_count": preview["checkpoint"]["count"],
                   "expected_head": preview["checkpoint"]["head"]}
        options.update(changes)
        output = self.root / name
        code, stdout, stderr = self.call("application-import", app_id, output, **options)
        return code, stdout, stderr, output

    def test_all_thirty_template_preview_import_recovery_and_reports(self):
        for entry in catalog():
            app_id = entry["id"]
            with self.subTest(app=app_id):
                csv_path, _ = self.prepare(app_id)
                template_path = self.root / f"{app_id}.csv"
                code, _, stderr = self.call("application-template", app_id, template_path)
                self.assertEqual(code, 0, stderr)
                self.assertEqual(template_path.read_text(), csv_template(app_id))
                self.assertEqual(template_path.stat().st_mode & 0o777, 0o600)

                before = self.store.verify()
                before_bytes = self.path.read_bytes()
                preview = self.preview(app_id, csv_path, f"{app_id}-preview.json")
                self.assertEqual(self.store.verify(), before)
                self.assertEqual(self.path.read_bytes(), before_bytes)
                self.assertEqual(preview["input"], {"sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
                                                  "bytes": csv_path.stat().st_size, "rows": 1})
                code, stdout, stderr, output = self.commit(app_id, csv_path, preview, f"{app_id}-receipt.json")
                self.assertEqual(code, 0, stderr)
                self.assertNotIn("source-1", stdout)
                self.assertNotIn(str(self.path), stdout)
                receipt = json.loads(output.read_text())
                self.assertEqual(output.stat().st_mode & 0o777, 0o600)
                self.assertEqual(receipt["input"], preview["input"])
                self.assertEqual(receipt["previous_checkpoint"], preview["checkpoint"])
                self.assertEqual(receipt["checkpoint"]["count"], before["count"] + 1)
                self.assertEqual(receipt["items"][0]["record"]["result"], preview["rows"][0]["result"])
                self.assertFalse(receipt["items"][0]["replayed"])

                fresh = self.preview(app_id, csv_path, f"{app_id}-retry-preview.json")
                self.assertTrue(fresh["rows"][0]["replayed"])
                code, _, stderr, replayed = self.commit(app_id, csv_path, fresh, f"{app_id}-retry.json")
                self.assertEqual(code, 0, stderr)
                replayed_result = json.loads(replayed.read_text())
                self.assertTrue(replayed_result["items"][0]["replayed"])
                self.assertEqual(replayed_result["checkpoint"], receipt["checkpoint"])

                report_path = self.root / f"{app_id}-report.json"
                code, _, stderr = self.call("application-report", app_id, report_path)
                self.assertEqual(code, 0, stderr)
                report = json.loads(report_path.read_text())
                self.assertEqual(report_path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(report["checkpoint"], receipt["checkpoint"])
                self.assertEqual(report["counts"]["current"], 1)
                self.assertEqual(report["counts"][valid_examples()[app_id]["expected_status"]], 1)
                self.assertEqual(report["population_coverage"], "unknown")

    def test_exact_decimals_and_raw_bom_crlf_digest_survive(self):
        app_id = "ai.sum_reconciliation"
        path, row = self.prepare(app_id, {"reported_total": "9007199254740993.3",
                                          "terms": "[9007199254740993,0.1,0.2]"})
        raw = b"\xef\xbb\xbf" + csv_text(app_id, [row]).replace("\n", "\r\n").encode("utf-8")
        path.write_bytes(raw)
        preview = self.preview(app_id, path)
        self.assertEqual(preview["input"]["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(preview["rows"][0]["result"]["metrics"]["computed_total"], "9007199254740993.3")
        code, _, stderr, output = self.commit(app_id, path, preview)
        self.assertEqual(code, 0, stderr)
        record = json.loads(output.read_text())["items"][0]["record"]
        self.assertEqual(record["inputs"]["terms"], [9007199254740993, "0.1", "0.2"])
        self.assertEqual(record["result"]["status"], "accepted")

    def test_changed_csv_digest_fails_before_any_write(self):
        app_id = "ai.sum_reconciliation"
        path, _ = self.prepare(app_id)
        preview = self.preview(app_id, path)
        before = self.store.export()
        path.write_bytes(path.read_bytes() + b"\n")
        code, stdout, stderr, output = self.commit(app_id, path, preview)
        self.assertEqual(code, 2)
        self.assertIn("differ from the reviewed digest", stderr)
        self.assertEqual(stdout, "")
        self.assertFalse(output.exists())
        self.assertEqual(self.store.export(), before)

    def test_stale_checkpoint_is_rejected_and_no_receipt_is_left(self):
        app_id = "ai.sum_reconciliation"
        path, _ = self.prepare(app_id)
        preview = self.preview(app_id, path)
        self.store.add_source({"id": "additional-source", "kind": "report", "reference": "synthetic:extra"}, "admin")
        before = self.store.export()
        code, _, stderr, output = self.commit(app_id, path, preview)
        self.assertEqual(code, 2, stderr)
        self.assertIn("changed after preview", stderr.lower())
        self.assertFalse(output.exists())
        self.assertEqual(self.store.export(), before)

    def test_invalid_last_row_rolls_back_without_leaking_its_source(self):
        app_id = "ai.sum_reconciliation"
        secret = "private-missing-source"
        path, _ = self.prepare(app_id, rows=[{}, {"request_id": "last", "sources_json": json.dumps([secret])}])
        before = self.store.export()
        checkpoint = self.store.verify()
        review = {"input": {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}, "checkpoint": checkpoint}
        code, stdout, stderr, output = self.commit(app_id, path, review)
        self.assertEqual(code, 2)
        self.assertIn("CSV row 3", stderr)
        self.assertNotIn(secret, stdout + stderr)
        self.assertFalse(output.exists())
        self.assertEqual(self.store.export(), before)

    def test_existing_output_file_link_or_database_never_causes_import(self):
        app_id = "ai.sum_reconciliation"
        path, _ = self.prepare(app_id)
        preview = self.preview(app_id, path)
        preserved = self.root / "receipt.json"
        preserved.write_text("private-existing-content")
        link = self.root / "link.json"
        link.symlink_to(preserved)
        before = self.store.export()
        for name in ("receipt.json", "link.json", self.path.name, path.name):
            with self.subTest(output=name):
                code, stdout, stderr, _ = self.commit(app_id, path, preview, name)
                self.assertEqual(code, 2)
                self.assertTrue("already exists" in stderr or "SQLite storage files" in stderr)
                self.assertNotIn("private-existing-content", stdout + stderr)
                self.assertEqual(self.store.export(), before)
        self.assertEqual(preserved.read_text(), "private-existing-content")
        self.assertTrue(link.is_symlink())

    def test_missing_destination_directory_never_causes_import(self):
        app_id = "ai.sum_reconciliation"
        path, _ = self.prepare(app_id)
        preview = self.preview(app_id, path)
        before = self.store.export()
        code, stdout, stderr, output = self.commit(app_id, path, preview, "private-missing-directory/receipt.json")
        self.assertEqual(code, 2)
        self.assertNotIn("private-missing-directory", stdout + stderr)
        self.assertFalse(output.parent.exists())
        self.assertEqual(self.store.export(), before)

    def test_sqlite_auxiliary_paths_are_rejected_before_any_import_or_output(self):
        app_id = "ai.sum_reconciliation"
        path, _ = self.prepare(app_id)
        preview = self.preview(app_id, path)
        before = self.store.export()
        before_bytes = self.path.read_bytes()
        alias = self.root / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        for suffix in ("-journal", "-wal", "-shm"):
            for parent in (self.root, alias):
                output = parent / (self.path.name + suffix)
                with self.subTest(output=str(output)):
                    code, _, stderr, _ = self.commit(app_id, path, preview, output)
                    self.assertEqual(code, 2)
                    self.assertIn("SQLite storage files", stderr)
                    self.assertFalse(output.exists())
                    for command in ("application-preview", "application-report"):
                        options = {"csv": path} if command == "application-preview" else {}
                        code, _, stderr = self.call(command, app_id, output, **options)
                        self.assertEqual(code, 2, stderr)
                        self.assertFalse(output.exists())
                    self.assertEqual(self.store.export(), before)
                    self.assertEqual(self.path.read_bytes(), before_bytes)

    def test_receipt_write_failure_reports_committed_state_and_recovers_idempotently(self):
        app_id = "ai.sum_reconciliation"
        path, _ = self.prepare(app_id)
        preview = self.preview(app_id, path)
        before = self.store.verify()
        with patch("applications.recognition_ops.application_cli._flush_output",
                   side_effect=OSError("private-device-diagnostic")):
            code, stdout, stderr, output = self.commit(app_id, path, preview)
        self.assertEqual(code, 3)
        self.assertEqual(stdout, "")
        self.assertIn("import committed", stderr)
        self.assertIn("fresh preview", stderr)
        self.assertNotIn("private-device-diagnostic", stderr)
        self.assertFalse(output.exists())
        committed = self.store.verify()
        self.assertEqual(committed["count"], before["count"] + 1)
        fresh = self.preview(app_id, path, "recovery-preview.json")
        self.assertTrue(fresh["rows"][0]["replayed"])
        code, _, stderr, recovered = self.commit(app_id, path, fresh, "recovered.json")
        self.assertEqual(code, 0, stderr)
        self.assertTrue(json.loads(recovered.read_text())["items"][0]["replayed"])
        self.assertEqual(self.store.verify(), committed)

    def test_receipt_disappearance_or_replacement_after_commit_is_not_reported_as_success(self):
        app_id = "ai.sum_reconciliation"
        real_flush = application_cli._flush_output
        for operation in ("disappear", "replace"):
            with self.subTest(operation=operation):
                path, _ = self.prepare(app_id)
                preview = self.preview(app_id, path, f"{operation}-preview.json")
                before = self.store.verify()
                target = self.root / f"{operation}-receipt.json"

                def changed_path(output):
                    real_flush(output)
                    target.unlink()
                    if operation == "replace":
                        target.write_text("private-replacement-content")

                with patch("applications.recognition_ops.application_cli._flush_output", side_effect=changed_path):
                    code, stdout, stderr, _ = self.commit(app_id, path, preview, target)
                self.assertEqual(code, 3)
                self.assertEqual(stdout, "")
                self.assertIn("import committed", stderr)
                self.assertNotIn("private-replacement-content", stderr)
                self.assertEqual(self.store.verify()["count"], before["count"] + 1)
                if operation == "replace":
                    self.assertEqual(target.read_text(), "private-replacement-content")
                else:
                    self.assertFalse(target.exists())

    def test_input_limits_regular_file_requirement_and_encoding_fail_closed(self):
        app_id = "ai.sum_reconciliation"
        valid, _ = self.prepare(app_id)
        oversized = self.root / "oversized.csv"
        oversized.write_bytes(b"x" * (MAX_BYTES + 1))
        invalid = self.root / "private-invalid-encoding.csv"
        invalid.write_bytes(b"\xff")
        link = self.root / "input-link.csv"
        link.symlink_to(valid)
        paths = [oversized, invalid, link, self.root, self.root / "private-absent-input.csv"]
        if hasattr(os, "mkfifo"):
            pipe = self.root / "pipe.csv"
            os.mkfifo(pipe)
            paths.append(pipe)
        before = self.store.export()
        for index, path in enumerate(paths):
            with self.subTest(input=path.name):
                output = self.root / f"failed-{index}.json"
                code, stdout, stderr = self.call("application-preview", app_id, output, csv=path)
                self.assertEqual(code, 2)
                self.assertNotIn(str(path), stdout + stderr)
                self.assertFalse(output.exists())
                self.assertEqual(self.store.export(), before)

    def test_missing_empty_and_unrelated_databases_are_not_initialized(self):
        app_id = "ai.sum_reconciliation"
        path, _ = self.prepare(app_id)
        empty = self.root / "empty.sqlite3"
        empty.write_bytes(b"")
        unrelated = self.root / "unrelated.sqlite3"
        unrelated.write_bytes(b"private-unrelated-file")
        for index, database in enumerate((self.root / "missing.sqlite3", self.root / "absent/db.sqlite3", empty, unrelated)):
            with self.subTest(database=database.name):
                before = database.read_bytes() if database.exists() else None
                output = self.root / f"database-failed-{index}.json"
                code, stdout, stderr = self.call("application-preview", app_id, output, csv=path, db=database)
                self.assertEqual(code, 2)
                self.assertFalse(output.exists())
                self.assertNotIn(str(database), stdout + stderr)
                self.assertNotIn("private-unrelated-file", stdout + stderr)
                self.assertEqual(database.read_bytes() if database.exists() else None, before)
        self.assertFalse((self.root / "absent").exists())

    def test_report_profile_and_half_open_time_filters_reach_real_report(self):
        app_id = "ai.sum_reconciliation"
        path, row = self.prepare(app_id, rows=[{}, {"request_id": "later", "occurred_at": "2026-12-16T13:06:00Z"}])
        preview = self.preview(app_id, path)
        code, _, stderr, _ = self.commit(app_id, path, preview)
        self.assertEqual(code, 0, stderr)
        report_path = self.root / "filtered.json"
        code, _, stderr = self.call("application-report", app_id, report_path,
            profile_id=row["profile_id"], start="2026-12-16T13:06:00Z", end="2026-12-16T13:07:00Z")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(json.loads(report_path.read_text())["counts"]["current"], 1)
        invalid = self.root / "invalid-report.json"
        code, _, _ = self.call("application-report", app_id, invalid, start="2026-12-16T13:06:00")
        self.assertEqual(code, 2)
        self.assertFalse(invalid.exists())

    def test_template_needs_no_database_and_unknown_application_has_no_output(self):
        path = self.root / "template.csv"
        with patch("applications.recognition_ops.application_cli.Store") as factory:
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = main(["application-template", "--app-id", "food.cold_chain_excursion", "--output", str(path)])
            self.assertEqual(code, 0)
            factory.assert_not_called()
        output = self.root / "unknown.csv"
        code, stdout, stderr = self.call("application-template", "private-unknown-application", output)
        self.assertEqual(code, 2)
        self.assertNotIn("private-unknown-application", stdout + stderr)
        self.assertFalse(output.exists())

    def test_required_approval_arguments_and_invalid_values_never_echo_private_inputs(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(["application-import", "--private-secret", "private-argument-value"])
        self.assertEqual(code, 2)
        self.assertNotIn("private-argument-value", stdout.getvalue() + stderr.getvalue())
        app_id = "ai.sum_reconciliation"
        path, _ = self.prepare(app_id)
        preview = self.preview(app_id, path)
        before = self.store.export()
        for index, options in enumerate(({"expected_count": -1}, {"expected_head": "private-invalid-head"},
                                         {"expected_sha256": "private-invalid-digest"})):
            with self.subTest(options=options):
                code, stdout, stderr, output = self.commit(app_id, path, preview, f"invalid-{index}.json", **options)
                self.assertEqual(code, 2)
                self.assertNotIn("private-invalid", stdout + stderr)
                self.assertFalse(output.exists())
                self.assertEqual(self.store.export(), before)


if __name__ == "__main__":
    unittest.main()
