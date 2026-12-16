"""Direct transport checks for all thirty flat CSV application imports.

The reused samples are synthetic fixtures. Tests verify that CSV preserves
their contract outcomes and unknown inputs, not field accuracy or policies.
"""

from copy import deepcopy
import csv
import io
import json
import unittest

from .application_csv import (
    ApplicationCsvError,
    CSV_SCHEMA_VERSION,
    MAX_BYTES,
    csv_schema,
    csv_template,
    parse_application_csv,
)
from .contracts import catalog, evaluate
from .test_contracts import sample_case, valid_examples


def csv_row(app_id="ai.sum_reconciliation", request_id="csv-1"):
    envelope, _, _ = sample_case(app_id)
    row = {
        "request_id": request_id, "profile_id": envelope["profile_id"],
        "subject": envelope["subject"], "occurred_at": envelope["occurred_at"],
        "sources_json": json.dumps(envelope["sources"]), "supersedes": "",
    }
    for field, value in envelope["inputs"].items():
        if value is None:
            row[field] = ""
        elif isinstance(value, bool):
            row[field] = "true" if value else "false"
        elif isinstance(value, list):
            row[field] = json.dumps(value, separators=(",", ":"))
        else:
            row[field] = str(value)
    return row


def csv_text(app_id, rows=None, columns=None):
    columns = columns or next(csv.reader(io.StringIO(csv_template(app_id))))
    rows = [csv_row(app_id)] if rows is None else rows
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row.get(column, "") for column in columns])
    return stream.getvalue()


class ApplicationCsvTests(unittest.TestCase):
    def assert_invalid(self, app_id, text, code=None, field=None, row=None):
        with self.assertRaises(ApplicationCsvError) as caught:
            parse_application_csv(app_id, text)
        error = caught.exception
        if code:
            self.assertEqual(error.code, code)
        if field:
            self.assertEqual(error.field, field)
        if row:
            self.assertEqual(error.row, row)
        return error

    def test_all_thirty_round_trip_with_identical_contract_results(self):
        descriptors = catalog()
        self.assertEqual(len(descriptors), 30)
        for descriptor in descriptors:
            app_id = descriptor["id"]
            with self.subTest(app=app_id):
                envelope, profile, context = sample_case(app_id)
                items = parse_application_csv(app_id, csv_text(app_id))
                self.assertEqual(len(items), 1)
                self.assertEqual(items[0]["request_id"], "csv-1")
                self.assertEqual(items[0]["payload"], envelope)
                result = evaluate(items[0]["payload"], profile, context)
                self.assertEqual(result, evaluate(envelope, profile, context))
                self.assertEqual(result["status"], valid_examples()[app_id]["expected_status"])

    def test_all_thirty_templates_are_header_only_and_describe_every_input(self):
        for app in catalog():
            app_id = app["id"]
            with self.subTest(app=app_id):
                schema = csv_schema(app_id)
                self.assertEqual(schema["schema_version"], CSV_SCHEMA_VERSION)
                self.assertEqual(schema["app_id"], app_id)
                columns = [column["name"] for column in schema["columns"]]
                self.assertEqual(list(csv.reader(io.StringIO(csv_template(app_id)))), [columns])
                self.assertEqual(columns[6:], [field["name"] for field in app["inputs"]])
                self.assertTrue(all(column["description"] for column in schema["columns"]))
                self.assertEqual([c["name"] for c in schema["columns"] if not c["required_header"]], ["supersedes"])
                self.assertFalse(any("default" in c for c in schema["columns"]))
                json.dumps(schema, allow_nan=False)
                self.assert_invalid(app_id, csv_template(app_id), "empty_csv")

    def test_each_application_preserves_blank_required_input_as_missing(self):
        for app in catalog():
            field = next(field for field in app["inputs"] if not field.get("nullable"))
            app_id = app["id"]
            with self.subTest(app=app_id, field=field["name"]):
                row = csv_row(app_id)
                row[field["name"]] = ""
                payload = parse_application_csv(app_id, csv_text(app_id, [row]))[0]["payload"]
                self.assertNotIn(field["name"], payload["inputs"])
                _, profile, context = sample_case(app_id)
                result = evaluate(payload, profile, context)
                self.assertEqual(result["status"], "insufficient_evidence")
                self.assertIn(field["name"], result["metrics"]["missing_fields"])

    def test_nullable_observation_stays_unknown_and_false_remains_explicit(self):
        app_id = "grid.warning_outcome"
        row = csv_row(app_id)
        row.update(prediction="false", observation="", observed_at="", observation_complete="false")
        payload = parse_application_csv(app_id, csv_text(app_id, [row]))[0]["payload"]
        self.assertIsNone(payload["inputs"]["observation"])
        self.assertIsNone(payload["inputs"]["observed_at"])
        self.assertIs(payload["inputs"]["prediction"], False)
        _, profile, context = sample_case(app_id)
        self.assertEqual(evaluate(payload, profile, context)["status"], "insufficient_evidence")
        row.update(observation="false", observed_at="2026-12-16T13:00:00Z", observation_complete="true")
        payload = parse_application_csv(app_id, csv_text(app_id, [row]))[0]["payload"]
        result = evaluate(payload, profile, context)
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["metrics"]["outcome"], "correct_quiet")

    def test_nullable_arrival_and_completion_link_are_preserved(self):
        app_id = "logistics.delivery_delay"
        row = csv_row(app_id)
        row.update(actual_arrival="", supersedes="record-previous")
        payload = parse_application_csv(app_id, csv_text(app_id, [row]))[0]["payload"]
        self.assertIsNone(payload["inputs"]["actual_arrival"])
        self.assertEqual(payload["supersedes"], "record-previous")
        row["supersedes"] = ""
        columns = [name for name in row if name != "supersedes"]
        payload = parse_application_csv(app_id, csv_text(app_id, [row], columns))[0]["payload"]
        self.assertNotIn("supersedes", payload)

    def test_decimal_json_tokens_are_not_rounded_through_binary_float(self):
        app_id = "ai.sum_reconciliation"
        row = csv_row(app_id)
        row.update(reported_total="0.300000000001", terms="[0.100000000001,0.2]")
        payload = parse_application_csv(app_id, csv_text(app_id, [row]))[0]["payload"]
        self.assertEqual(payload["inputs"]["terms"], ["0.100000000001", "0.2"])
        _, profile, context = sample_case(app_id)
        result = evaluate(payload, profile, context)
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["metrics"]["computed_total"], "0.300000000001")
        row.update(reported_total="3e-1", terms='["0.1",2e-1]')
        payload = parse_application_csv(app_id, csv_text(app_id, [row]))[0]["payload"]
        self.assertEqual(payload["inputs"]["reported_total"], "3e-1")
        self.assertEqual(payload["inputs"]["terms"], ["0.1", "2e-1"])
        self.assertEqual(evaluate(payload, profile, context)["status"], "accepted")

    def test_integer_counts_above_javascript_safe_range_are_exact(self):
        app_id = "quantum.shot_reconciliation"
        row = csv_row(app_id)
        row.update(reported_total="9007199254740993", counts="[9007199254740992,1]")
        payload = parse_application_csv(app_id, csv_text(app_id, [row]))[0]["payload"]
        self.assertIs(type(payload["inputs"]["reported_total"]), int)
        self.assertEqual(payload["inputs"]["reported_total"], 9007199254740993)
        self.assertEqual(payload["inputs"]["counts"], [9007199254740992, 1])
        _, profile, context = sample_case(app_id)
        self.assertEqual(evaluate(payload, profile, context)["status"], "accepted")

    def test_field_types_and_limits_reject_ambiguous_or_hostile_values(self):
        cases = [
            ("grid.warning_outcome", "prediction", ["True", "FALSE", "0", "1", "yes", "null", " true", "false "]),
            ("quantum.shot_reconciliation", "reported_total", ["1.0", "1e2", "true", "+1", "01", " 1", "1000000000000000001", "1" * 200]),
            ("ai.sum_reconciliation", "reported_total", ["NaN", "Infinity", "1e999999", "1e-13", "01", "1,2", " 0.3"]),
            ("ai.sum_reconciliation", "unit", [" ", " count", "count ", "a\tb", "a" * 121]),
            ("grid.warning_outcome", "observed_at", ["null", "2026-12-16", "2026-12-16T13:00:00", "2026-12-16 13:00:00Z"]),
        ]
        for app_id, field, values in cases:
            for value in values:
                with self.subTest(app=app_id, field=field, value=value):
                    row = csv_row(app_id)
                    row[field] = value
                    self.assert_invalid(app_id, csv_text(app_id, [row]), field=field, row=2)

    def test_list_json_rejects_booleans_nonfinite_objects_nulls_and_nested_lists(self):
        for value in ("[]", "null", "{}", "[true]", "[null]", "[[1]]", "[NaN]", "[Infinity]",
                      "[1e309]", '[{"a":1,"a":2}]', '[{"a":1}]', "[", "1", '"1"', json.dumps([1] * 65)):
            with self.subTest(value=value):
                row = csv_row()
                row["terms"] = value
                self.assert_invalid("ai.sum_reconciliation", csv_text("ai.sum_reconciliation", [row]), field="terms", row=2)
        for value in ('["1",99]', "[1.0,99]", "[1e0,99]", "[true,99]", "[-1,101]"):
            with self.subTest(value=value):
                row = csv_row("quantum.shot_reconciliation")
                row["counts"] = value
                self.assert_invalid("quantum.shot_reconciliation", csv_text("quantum.shot_reconciliation", [row]), field="counts")

    def test_source_ids_are_distinct_bounded_identifier_strings(self):
        bad = ("", "[]", "null", "{}", "[true]", "[1]", '["source-1","source-1"]',
               '["source 1"]', '[" source-1"]', '["source-1",{}]',
               json.dumps(["s-" + str(i) for i in range(33)]))
        for value in bad:
            with self.subTest(value=value):
                row = csv_row()
                row["sources_json"] = value
                self.assert_invalid("ai.sum_reconciliation", csv_text("ai.sum_reconciliation", [row]), field="sources_json", row=2)
        row = csv_row()
        row["sources_json"] = json.dumps(["s-" + str(i) for i in range(32)])
        payload = parse_application_csv("ai.sum_reconciliation", csv_text("ai.sum_reconciliation", [row]))[0]["payload"]
        self.assertEqual(len(payload["sources"]), 32)

    def test_unknown_or_duplicate_headers_and_missing_input_header_are_rejected(self):
        app_id = "ai.sum_reconciliation"
        headers = next(csv.reader(io.StringIO(csv_template(app_id))))
        variants = (headers + ["caller_history"], headers + [headers[0]],
                    [column for column in headers if column != "terms"],
                    [column for column in headers if column != "sources_json"],
                    [" " + headers[0], *headers[1:]])
        for columns in variants:
            with self.subTest(columns=columns):
                self.assert_invalid(app_id, csv_text(app_id, columns=columns), "invalid_csv_headers", "header", 1)
        parsed = parse_application_csv(app_id, csv_text(app_id, columns=list(reversed(headers))))
        self.assertEqual(parsed[0]["payload"], sample_case(app_id)[0])

    def test_truncated_extended_blank_and_malformed_rows_are_rejected(self):
        app_id = "ai.sum_reconciliation"
        header, row = csv_text(app_id).splitlines()
        for text in (header + "\n" + row + ",extra\n", header + "\nshort\n", header + "\n\n",
                     header + '\n"unfinished', header + '\n"quoted"unexpected,tail\n'):
            with self.subTest(text=text):
                self.assert_invalid(app_id, text, row=2)

    def test_each_common_value_must_be_valid_and_cannot_be_blank(self):
        for field in ("request_id", "profile_id", "subject", "occurred_at"):
            row = csv_row()
            row[field] = ""
            self.assert_invalid("ai.sum_reconciliation", csv_text("ai.sum_reconciliation", [row]), field=field, row=2)
        for field in ("request_id", "profile_id", "subject", "supersedes"):
            row = csv_row()
            row[field] = "private value!"
            error = self.assert_invalid("ai.sum_reconciliation", csv_text("ai.sum_reconciliation", [row]), field=field, row=2)
            self.assertNotIn("private value!", str(error))

    def test_duplicate_requests_fail_at_the_logical_row_without_echoing_identifier(self):
        row = csv_row(request_id="private-reference-123")
        error = self.assert_invalid("ai.sum_reconciliation", csv_text("ai.sum_reconciliation", [row, deepcopy(row)]),
                                    "duplicate_request_id", "request_id", 3)
        self.assertNotIn("private-reference-123", str(error))

    def test_one_hundred_rows_allowed_and_one_hundred_one_rejected(self):
        rows = [csv_row(request_id="csv-" + str(i)) for i in range(100)]
        text = csv_text("ai.sum_reconciliation", rows)
        self.assertEqual(len(parse_application_csv("ai.sum_reconciliation", text)), 100)
        rows.append(csv_row(request_id="csv-extra"))
        self.assert_invalid("ai.sum_reconciliation", csv_text("ai.sum_reconciliation", rows),
                            "csv_too_many_records", "csv", 102)

    def test_utf8_bom_newlines_and_input_encoding_bounds(self):
        text = csv_text("ai.sum_reconciliation")
        expected = parse_application_csv("ai.sum_reconciliation", text)
        for value in (text.encode("utf-8"), "\ufeff" + text,
                      b"\xef\xbb\xbf" + text.encode("utf-8"), text.replace("\n", "\r\n")):
            self.assertEqual(parse_application_csv("ai.sum_reconciliation", value), expected)
        self.assert_invalid("ai.sum_reconciliation", b"\xff", "invalid_csv_encoding")
        self.assert_invalid("ai.sum_reconciliation", "\ud800", "invalid_csv_encoding")
        self.assert_invalid("ai.sum_reconciliation", "a" * (MAX_BYTES + 1), "csv_too_large")
        self.assert_invalid("ai.sum_reconciliation", "ह" * (MAX_BYTES // 2), "csv_too_large")
        self.assert_invalid("ai.sum_reconciliation", text + "\x00", "invalid_csv")
        self.assert_invalid("ai.sum_reconciliation", None, "invalid_csv")

    def test_schema_is_independent_and_application_cannot_be_overridden(self):
        schema = csv_schema("grid.warning_outcome")
        schema["columns"][6]["name"] = "changed"
        self.assertEqual(csv_schema("grid.warning_outcome")["columns"][6]["name"], "prediction")
        self.assertEqual(catalog()[4]["inputs"][0]["name"], "prediction")
        for call in (csv_schema, csv_template, lambda app: parse_application_csv(app, "")):
            with self.assertRaises(ApplicationCsvError) as caught:
                call("private-unknown-application")
            self.assertEqual(caught.exception.code, "unknown_application")
            self.assertNotIn("private-unknown-application", str(caught.exception))
        headers = next(csv.reader(io.StringIO(csv_template("ai.sum_reconciliation"))))
        self.assert_invalid("ai.sum_reconciliation", csv_text("ai.sum_reconciliation", columns=headers + ["app_id"]),
                            "invalid_csv_headers")


if __name__ == "__main__":
    unittest.main()
