"""Catalog-driven, exact flat-CSV transport for all operational applications.

The URL fixes the application; each row names an existing policy and sources.
Empty application cells preserve missing evidence: nullable cells become None,
while other empty cells omit that input. No measurement, threshold or boolean is
invented. Semantic chronology, source registration and retained-history checks
remain with the existing contract and transactional store.
"""

from copy import deepcopy
import csv
import io
import json
import re

from .contracts import (
    ValidationError as ContractError,
    _identifier,
    _parse_field,
    _timestamp,
    catalog,
)


CSV_SCHEMA_VERSION = "recognition-application-csv-1"
MAX_BYTES = 1_048_576
MAX_RECORDS = 100
COMMON_COLUMNS = (
    "request_id", "profile_id", "subject", "occurred_at", "sources_json", "supersedes",
)
_INTEGER = re.compile(r"-?(?:0|[1-9][0-9]*)\Z")


class ApplicationCsvError(ValueError):
    """A bounded diagnostic naming only declared columns and logical CSV rows."""

    status_code = 422

    def __init__(self, code, field, message, row=None):
        self.code = code
        self.field = field
        self.row = row
        super().__init__(message)


def _fail(code, field, message, row=None):
    raise ApplicationCsvError(code, field, message, row) from None


def _definition(app_id):
    if isinstance(app_id, str):
        for descriptor in catalog():
            if descriptor["id"] == app_id:
                return descriptor
    _fail("unknown_application", "app_id", "Select a registered application contract.")


_TYPE_DESCRIPTIONS = {
    "identifier": "Use 1 to 120 ASCII characters: start with a letter or digit, then letters, digits, periods, colons, hyphens or underscores.",
    "number": "A finite JSON-style decimal token of at most 80 characters, preserved as text. An optional minus, fraction and e/E exponent are allowed; a leading plus, padded integer zeros and surrounding whitespace are rejected. Magnitude must not exceed 1e18 and the decimal exponent after applying any e/E exponent must be at least -12.",
    "integer": "An exact JSON-style integer token, with an optional minus and no padded leading zeros. No decimal point, exponent, boolean, leading plus or surrounding whitespace; magnitude at most 1e18.",
    "boolean": "Exactly true or false in lowercase. An empty cell is never converted to false.",
    "datetime": "An ISO 8601 timestamp of 20 to 40 characters with T and an explicit UTC offset, such as Z; surrounding whitespace is rejected.",
    "number_list": "A JSON array of 1 to 64 finite decimal tokens or decimal strings. Fractional and exponent tokens retain their exact text; integer tokens remain exact integers. Each value uses the number limits: at most 80 characters, magnitude at most 1e18 and decimal exponent at least -12. Booleans, nulls, objects and nested arrays are rejected.",
    "integer_list": "A JSON array of 1 to 64 integer tokens, each of magnitude at most 1e18. Numeric strings, decimal points, exponents, booleans, nulls, objects and nested arrays are rejected.",
    "identifier_list": "Encode identifiers as JSON strings; each follows the identifier character and length rules. An empty array, repeated identifiers and nonstring values are rejected.",
    "string": "Nonempty text of at most 120 characters, without control characters or surrounding spaces.",
}


def csv_schema(app_id):
    """Describe exact columns and cell rules without inserting sample policies."""
    descriptor = _definition(app_id)
    columns = []
    common = (
        ("request_id", "identifier", "request", "reject", "A unique stable request identifier; preserve it when retrying the same evidence."),
        ("profile_id", "identifier", "envelope", "reject", "The identifier of an existing immutable policy for this application."),
        ("subject", "identifier", "envelope", "reject", "The pseudonymous subject scope used by the evidence and retained history."),
        ("occurred_at", "datetime", "envelope", "reject", "The record event timestamp, with T and an explicit UTC offset; the contract rejects future events."),
        ("sources_json", "identifier_list", "envelope", "reject", "A JSON array of 1 to 32 distinct registered source identifier strings."),
        ("supersedes", "identifier", "envelope", "omit", "Optional previous record identifier for a supported completion; an empty cell omits the link."),
    )
    for name, kind, location, blank, description in common:
        description += " " + _TYPE_DESCRIPTIONS[kind]
        if kind == "identifier_list":
            description += " " + _TYPE_DESCRIPTIONS["identifier"]
        columns.append({"name": name, "label": name.replace("_", " ").capitalize(),
                        "type": kind, "location": location,
                        "required_header": name != "supersedes",
                        "blank_behavior": blank, "description": description})
    for field in descriptor["inputs"]:
        column = deepcopy(field)
        column.update(location="inputs", required_header=True,
                      blank_behavior="null" if field.get("nullable") else "omit")
        detail = _TYPE_DESCRIPTIONS.get(field["type"], _TYPE_DESCRIPTIONS["string"])
        existing = field.get("description", "")
        column["description"] = " ".join(part for part in (existing, detail) if part)
        columns.append(column)
    return {
        "schema_version": CSV_SCHEMA_VERSION,
        "app_id": descriptor["id"],
        "title": descriptor["title"],
        "contract_version": descriptor["contract_version"],
        "encoding": "UTF-8; one leading byte-order mark is permitted",
        "delimiter": ",",
        "max_bytes": MAX_BYTES,
        "max_records": MAX_RECORDS,
        "columns": columns,
        "missing_input_rule": "Empty nonnullable application cells omit that input and are evaluated as insufficient evidence. Empty nullable cells become null. Whitespace is not empty.",
        "header_rule": "Every documented column is required except supersedes; order may vary. Duplicate or unknown columns are rejected.",
        "row_rule": "Use 1 to 100 rows with distinct request IDs. Diagnostic row numbers count logical CSV rows, including the header as row 1.",
        "policy_rule": "Register explicit policies and sources before import. The template supplies no policy defaults or field measurements.",
        "boundary": descriptor["boundary"],
    }


def csv_template(app_id):
    """Return a header-only UTF-8 CSV template with no fabricated evidence."""
    output = io.StringIO(newline="")
    csv.writer(output, lineterminator="\n").writerow(
        column["name"] for column in csv_schema(app_id)["columns"]
    )
    return output.getvalue()


def _validated(call, field, row):
    try:
        return call()
    except ContractError as error:
        _fail(error.code, field, str(error), row)


def _json_cell(value, field, row):
    def pairs(items):
        output = {}
        for key, child in items:
            if key in output:
                raise ValueError
            output[key] = child
        return output

    def invalid(_value):
        raise ValueError

    try:
        # JSON fractional/exponent tokens are kept as strings, never binary floats.
        return json.loads(value, parse_float=str, object_pairs_hook=pairs,
                          parse_constant=invalid)
    except (ValueError, TypeError, RecursionError):
        _fail("invalid_csv_json", field, "Use a valid JSON array without nonfinite values or duplicate object keys.", row)


def _input_cell(value, descriptor, row):
    field = descriptor["name"]
    kind = descriptor["type"]
    if kind == "boolean":
        if value not in ("true", "false"):
            _fail("invalid_boolean", field, "Use exactly true or false in lowercase.", row)
        parsed = value == "true"
    elif kind == "integer":
        if not _INTEGER.fullmatch(value):
            _fail("invalid_integer", field, "Use an exact integer token without a decimal point or exponent.", row)
        if len(value) > 20:
            _fail("number_out_of_range", field, "Integer magnitude must not exceed 1e18.", row)
        parsed = int(value)
    elif kind in ("number_list", "integer_list"):
        parsed = _json_cell(value, field, row)
    else:
        parsed = value
    # Share the declared bounds, options and field semantics with the evaluator.
    # Keep the transport representation rather than its Decimal/datetime result.
    _validated(lambda: _parse_field(parsed, descriptor, "inputs." + field), field, row)
    return parsed


def _sources(value, row):
    parsed = _json_cell(value, "sources_json", row)
    if not isinstance(parsed, list) or not 1 <= len(parsed) <= 32:
        _fail("invalid_sources", "sources_json", "Use a JSON array of 1 to 32 distinct source identifier strings.", row)
    for source in parsed:
        _validated(lambda: _identifier(source, "sources"), "sources_json", row)
    if len(set(parsed)) != len(parsed):
        _fail("duplicate_source", "sources_json", "Declare each source identifier only once.", row)
    return parsed


def _decode(raw):
    if not isinstance(raw, (str, bytes)):
        _fail("invalid_csv", "csv", "Supply UTF-8 CSV text.")
    try:
        if isinstance(raw, bytes):
            if len(raw) > MAX_BYTES:
                _fail("csv_too_large", "csv", "CSV input must not exceed 1 MiB.")
            text = raw.decode("utf-8-sig")
        else:
            if len(raw.encode("utf-8")) > MAX_BYTES:
                _fail("csv_too_large", "csv", "CSV input must not exceed 1 MiB.")
            text = raw.removeprefix("\ufeff")
    except UnicodeError:
        _fail("invalid_csv_encoding", "csv", "Supply valid UTF-8 CSV text.")
    if "\x00" in text:
        _fail("invalid_csv", "csv", "CSV text must not contain NUL characters.")
    return text


def parse_application_csv(app_id, raw):
    """Return ordinary batch items; this function performs no reads or writes.

    Header row 1 is mandatory. Empty rows and structurally truncated rows are
    malformed; a structurally complete row may explicitly leave inputs unknown.
    Caller transactions perform policy, provenance and chronology evaluation.
    """
    descriptor = _definition(app_id)
    text = _decode(raw)
    expected = set(COMMON_COLUMNS) | {field["name"] for field in descriptor["inputs"]}
    required = expected - {"supersedes"}
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    current_row = 1
    try:
        columns = next(reader, [])
        if (len(columns) != len(set(columns)) or not required <= set(columns)
                or set(columns) - expected):
            _fail("invalid_csv_headers", "header", "Use each documented column once; all columns except supersedes are required.", 1)
        items, requests = [], set()
        current_row = 2
        for row_number, values in enumerate(reader, 2):
            current_row = row_number
            if len(items) >= MAX_RECORDS:
                _fail("csv_too_many_records", "csv", "A CSV batch may contain at most 100 records.", row_number)
            if len(values) != len(columns):
                _fail("invalid_csv_row", "csv", "Every row must contain exactly one cell for each header column.", row_number)
            row = dict(zip(columns, values))
            for field in ("request_id", "profile_id", "subject"):
                _validated(lambda: _identifier(row[field], field), field, row_number)
            if row["request_id"] in requests:
                _fail("duplicate_request_id", "request_id", "Each row must have a distinct request identifier.", row_number)
            requests.add(row["request_id"])
            _validated(lambda: _timestamp(row["occurred_at"], "occurred_at"), "occurred_at", row_number)
            inputs = {}
            for field in descriptor["inputs"]:
                name, value = field["name"], row[field["name"]]
                if value == "":
                    if field.get("nullable"):
                        inputs[name] = None
                else:
                    inputs[name] = _input_cell(value, field, row_number)
            payload = {
                "app_id": descriptor["id"], "profile_id": row["profile_id"],
                "subject": row["subject"], "occurred_at": row["occurred_at"],
                "sources": _sources(row["sources_json"], row_number), "inputs": inputs,
            }
            if row.get("supersedes", "") != "":
                _validated(lambda: _identifier(row["supersedes"], "supersedes"), "supersedes", row_number)
                payload["supersedes"] = row["supersedes"]
            items.append({"request_id": row["request_id"], "payload": payload})
            current_row = row_number + 1
    except csv.Error:
        _fail("invalid_csv", "csv", "Use correctly quoted CSV cells within the documented bounds.", current_row)
    if not items:
        _fail("empty_csv", "csv", "Supply between one and 100 data rows.")
    return items
