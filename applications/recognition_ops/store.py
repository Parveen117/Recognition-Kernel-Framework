"""Transactional evidence storage for the single-host Recognition Ops pilot.

Every mutation checks the existing ledger and its database projections, then
appends an immutable entity and an audit event in one BEGIN IMMEDIATE transaction.
This deliberately costs O(n) per write; a batch checks the ledger once. SQLite
uses its DELETE rollback journal, foreign keys, a busy timeout and full syncing.

Hashes detect changes relative to an intact ledger. An independently retained
count/head checkpoint is required to detect a consistent rewrite or truncation
of the entire database. An archive of this database alone is not such an anchor.
"""

from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
from typing import Any, Callable, Iterator
import uuid


SCHEMA_VERSION = 1
APPLICATION_ID = 0x524B4F50
ZERO_HASH = "0" * 64
STATUSES = {"accepted", "needs_review", "insufficient_evidence"}
DECISIONS = {"acknowledged", "investigating", "resolved"}
SOURCE_KINDS = {
    "sensor", "forecast", "report", "assay", "registry", "fixture",
    "calibration", "manifest", "transaction", "observation", "other",
}
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_KINDS = {
    "profile.created": "profiles", "source.created": "sources",
    "record.ingested": "records", "review.recorded": "reviews",
}
_ENTITY_COLUMNS = {
    "profiles": ("id", "app_id", "created_at"),
    "sources": ("id", "kind", "subject", "created_at"),
    "records": ("id", "app_id", "profile_id", "subject", "occurred_at",
                "received_at", "request_id", "payload_digest", "supersedes"),
    "reviews": ("id", "record_id", "decision", "created_at"),
}
_SCHEMA = (
    """CREATE TABLE audit_events (
        seq INTEGER PRIMARY KEY, kind TEXT NOT NULL, entity_id TEXT NOT NULL,
        actor TEXT NOT NULL, created_at TEXT NOT NULL, previous_hash TEXT NOT NULL,
        hash TEXT NOT NULL, data TEXT NOT NULL, UNIQUE(kind, entity_id))""",
    """CREATE TABLE profiles (
        id TEXT PRIMARY KEY, app_id TEXT NOT NULL, created_at TEXT NOT NULL,
        audit_seq INTEGER NOT NULL UNIQUE REFERENCES audit_events(seq),
        data TEXT NOT NULL)""",
    """CREATE TABLE sources (
        id TEXT PRIMARY KEY, kind TEXT NOT NULL, subject TEXT, created_at TEXT NOT NULL,
        audit_seq INTEGER NOT NULL UNIQUE REFERENCES audit_events(seq),
        data TEXT NOT NULL)""",
    """CREATE TABLE records (
        id TEXT PRIMARY KEY, app_id TEXT NOT NULL,
        profile_id TEXT NOT NULL REFERENCES profiles(id), subject TEXT NOT NULL,
        occurred_at TEXT NOT NULL, received_at TEXT NOT NULL,
        request_id TEXT NOT NULL UNIQUE, payload_digest TEXT NOT NULL,
        supersedes TEXT UNIQUE REFERENCES records(id), status TEXT NOT NULL
        CHECK(status IN ('accepted', 'needs_review', 'insufficient_evidence')),
        audit_seq INTEGER NOT NULL UNIQUE REFERENCES audit_events(seq),
        data TEXT NOT NULL)""",
    """CREATE TABLE record_sources (
        record_id TEXT NOT NULL REFERENCES records(id),
        source_id TEXT NOT NULL REFERENCES sources(id), position INTEGER NOT NULL,
        PRIMARY KEY(record_id, source_id), UNIQUE(record_id, position))""",
    """CREATE TABLE reviews (
        id TEXT PRIMARY KEY, record_id TEXT NOT NULL REFERENCES records(id),
        decision TEXT NOT NULL CHECK(decision IN ('acknowledged','investigating','resolved')),
        created_at TEXT NOT NULL,
        audit_seq INTEGER NOT NULL UNIQUE REFERENCES audit_events(seq),
        data TEXT NOT NULL)""",
    "CREATE INDEX records_history ON records(app_id, subject, audit_seq)",
    "CREATE INDEX records_status ON records(status, audit_seq)",
    "CREATE INDEX reviews_record ON reviews(record_id, audit_seq)",
)


class StoreError(ValueError):
    """A safe error for API/CLI callers; never includes database or input text."""

    status_code = 400

    def __init__(self, message: str, code: str = "store_error", *, field: str | None = None):
        super().__init__(message)
        self.code = code
        self.field = field


class ValidationError(StoreError):
    status_code = 422


class ConflictError(StoreError):
    status_code = 409


class NotFoundError(StoreError):
    status_code = 404


class IntegrityError(StoreError):
    status_code = 409


class UnavailableError(StoreError):
    status_code = 503


def _canonical(value: Any) -> str:
    def check(item: Any, depth: int = 0) -> None:
        if depth > 32:
            raise ValueError
        if isinstance(item, dict):
            if not all(isinstance(key, str) for key in item):
                raise ValueError
            for child in item.values():
                check(child, depth + 1)
        elif isinstance(item, list):
            for child in item:
                check(child, depth + 1)
        elif item is None or isinstance(item, (str, bool, int)):
            return
        elif isinstance(item, float) and math.isfinite(item):
            return
        else:
            raise ValueError

    try:
        check(value)
        result = json.dumps(value, sort_keys=True, separators=(",", ":"),
                            ensure_ascii=False, allow_nan=False)
        if len(result.encode("utf-8")) > 1_000_000:
            raise ValueError
        return result
    except (TypeError, ValueError, RecursionError, UnicodeError):
        raise ValidationError("Use bounded, finite JSON values.", "invalid_json") from None


def _copy(value: Any) -> Any:
    return json.loads(_canonical(value))


def _identifier(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValidationError("Use a valid identifier.", "invalid_identifier", field=field)
    return value


def _text(value: Any, field: str, maximum: int, *, empty: bool = False) -> str:
    if (not isinstance(value, str) or len(value) > maximum
            or (not empty and not value.strip()) or "\x00" in value):
        raise ValidationError("Use text within the permitted length.", "invalid_text", field=field)
    return value


def _timestamp(value: Any, field: str) -> str:
    try:
        if not isinstance(value, str) or len(value) > 48:
            raise ValueError
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    except (ValueError, OverflowError, TypeError):
        raise ValidationError("Use an ISO datetime with an explicit timezone.",
                              "invalid_datetime", field=field) from None


def _fields(value: Any, required: set[str], optional: set[str] | None = None) -> dict:
    if (not isinstance(value, dict) or not required <= value.keys()
            or value.keys() - required - (optional or set())):
        raise ValidationError("The request has missing or unsupported fields.", "invalid_fields")
    return _copy(value)


def _actor(actor: str, allowed: set[str]) -> str:
    if not isinstance(actor, str) or actor not in allowed:
        raise StoreError("The server role cannot perform this action.", "role_not_allowed")
    return actor


def _prepare_file(path: Path, *, exclusive: bool = False) -> bool:
    """Secure new paths without changing permissions on pre-existing paths."""
    missing = []
    parent = path.parent
    while not parent.exists():
        missing.append(parent)
        parent = parent.parent
    for directory in reversed(missing):
        try:
            directory.mkdir(mode=0o700)
        except FileExistsError:
            if not directory.is_dir():
                raise UnavailableError("The evidence directory is unavailable.", "storage_unavailable") from None
    if path.is_symlink():
        raise UnavailableError("Use a regular database file.", "storage_unavailable")
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
    except FileExistsError:
        if exclusive:
            raise ConflictError("The backup destination already exists.", "backup_exists") from None
        if not path.is_file():
            raise UnavailableError("Use a regular database file.", "storage_unavailable") from None
        return False
    except OSError:
        raise UnavailableError("The evidence file is unavailable.", "storage_unavailable") from None
    else:
        os.close(fd)
        return True


class Store:
    def __init__(self, path: str | Path, clock: Callable[[], str] | None = None):
        if str(path) == ":memory:":
            raise ValidationError("Use a persistent database path.", "invalid_database_path")
        self.path = Path(path).absolute()
        self.clock = clock or (lambda: datetime.now(timezone.utc).isoformat())
        try:
            _prepare_file(self.path)
            self._initialize()
        except StoreError:
            raise
        except (OSError, sqlite3.Error):
            raise UnavailableError("The evidence database is unavailable.", "storage_unavailable") from None

    def _now(self) -> str:
        return _timestamp(self.clock(), "server_time")

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 5000")
            connection.execute("PRAGMA journal_mode = DELETE")
            connection.execute("PRAGMA synchronous = FULL")
        except BaseException:
            connection.close()
            raise
        return connection

    def _initialize(self) -> None:
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            application = connection.execute("PRAGMA application_id").fetchone()[0]
            tables = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            if version == 0 and application == 0 and not tables:
                for statement in _SCHEMA:
                    connection.execute(statement)
                for table in (*_ENTITY_COLUMNS, "record_sources", "audit_events"):
                    for operation in ("UPDATE", "DELETE"):
                        connection.execute(
                            f"CREATE TRIGGER {table}_no_{operation.lower()} BEFORE {operation} "
                            f"ON {table} BEGIN SELECT RAISE(ABORT, 'immutable evidence'); END"
                        )
                connection.execute(f"PRAGMA application_id = {APPLICATION_ID}")
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version != SCHEMA_VERSION or application != APPLICATION_ID:
                raise IntegrityError("The database schema is not supported.", "unsupported_schema")
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    @contextmanager
    def _transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        connection = None
        try:
            connection = self._connect()
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            if write and not self._verify(connection)["ok"]:
                raise IntegrityError("The evidence ledger failed verification. Writes are disabled.",
                                     "ledger_integrity_failed")
            yield connection
            connection.commit()
        except StoreError:
            if connection is not None:
                connection.rollback()
            raise
        except sqlite3.IntegrityError:
            if connection is not None:
                connection.rollback()
            raise ConflictError("The operation conflicts with existing evidence.", "evidence_conflict") from None
        except (sqlite3.Error, OSError):
            if connection is not None:
                connection.rollback()
            raise UnavailableError("The evidence database is unavailable or busy. Retry later.",
                                   "storage_unavailable") from None
        except BaseException:
            if connection is not None:
                connection.rollback()
            raise
        finally:
            if connection is not None:
                connection.close()

    def readiness(self) -> bool:
        try:
            with self._transaction() as connection:
                return (connection.execute("PRAGMA application_id").fetchone()[0] == APPLICATION_ID
                        and connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
                        and connection.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0] >= 0)
        except StoreError:
            return False

    @staticmethod
    def _append(connection: sqlite3.Connection, kind: str, entity: dict) -> int:
        last = connection.execute("SELECT seq, hash FROM audit_events ORDER BY seq DESC LIMIT 1").fetchone()
        sequence, previous = (last["seq"] + 1, last["hash"]) if last else (1, ZERO_HASH)
        event = {"seq": sequence, "kind": kind, "entity_id": entity["id"],
                 "entity": entity, "actor": entity["actor"],
                 "created_at": entity.get("created_at", entity.get("received_at")),
                 "previous_hash": previous}
        event["hash"] = hashlib.sha256(_canonical(event).encode("utf-8")).hexdigest()
        connection.execute(
            "INSERT INTO audit_events(seq,kind,entity_id,actor,created_at,previous_hash,hash,data) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (sequence, kind, entity["id"], event["actor"], event["created_at"], previous,
             event["hash"], _canonical(event)),
        )
        return sequence

    @staticmethod
    def _insert(connection: sqlite3.Connection, kind: str, entity: dict) -> None:
        table = _KINDS[kind]
        sequence = Store._append(connection, kind, entity)
        columns = list(_ENTITY_COLUMNS[table])
        values = [entity.get(column) for column in columns]
        if table == "records":
            columns.append("status")
            values.append(entity["result"]["status"])
        columns.extend(("audit_seq", "data"))
        values.extend((sequence, _canonical(entity)))
        connection.execute(
            f"INSERT INTO {table}({','.join(columns)}) VALUES({','.join('?' for _ in columns)})",
            values,
        )
        if table == "records":
            connection.executemany(
                "INSERT INTO record_sources(record_id,source_id,position) VALUES(?,?,?)",
                [(entity["id"], source, number) for number, source in enumerate(entity["sources"])],
            )

    def add_profile(self, profile: dict, actor: str) -> dict:
        _actor(actor, {"admin"})
        value = _fields(profile, {"id", "app_id", "name", "policy"})
        _identifier(value["id"], "id")
        _identifier(value["app_id"], "app_id")
        _text(value["name"], "name", 160)
        if not isinstance(value["policy"], dict):
            raise ValidationError("Use a policy object.", "invalid_policy", field="policy")
        from .contracts import validate_policy
        try:
            value["policy"] = _copy(validate_policy(value["app_id"], value["policy"]))
        except ValueError:
            raise ValidationError("The profile policy does not satisfy the application contract.",
                                  "invalid_policy", field="policy") from None
        with self._transaction(write=True) as connection:
            value.update(created_at=self._now(), actor=actor)
            self._insert(connection, "profile.created", value)
        return value

    def add_source(self, source: dict, actor: str) -> dict:
        _actor(actor, {"admin"})
        value = _fields(source, {"id", "kind", "reference"}, {"digest", "subject"})
        _identifier(value["id"], "id")
        if not isinstance(value["kind"], str) or value["kind"] not in SOURCE_KINDS:
            raise ValidationError("Use a supported source kind.", "invalid_source_kind", field="kind")
        _text(value["reference"], "reference", 2048)
        value.setdefault("digest", None)
        value.setdefault("subject", None)
        if value["subject"] is not None:
            _identifier(value["subject"], "subject")
        if value["digest"] is not None and (not isinstance(value["digest"], str)
                                            or not _SHA256.fullmatch(value["digest"])):
            raise ValidationError("Use a lowercase SHA-256 digest.", "invalid_digest", field="digest")
        with self._transaction(write=True) as connection:
            value.update(created_at=self._now(), actor=actor)
            self._insert(connection, "source.created", value)
        return value

    def _list_entities(self, table: str) -> list[dict]:
        with self._transaction() as connection:
            return [json.loads(row["data"]) for row in connection.execute(
                f"SELECT data FROM {table} ORDER BY audit_seq"
            )]

    def list_profiles(self) -> list[dict]:
        return self._list_entities("profiles")

    def list_sources(self) -> list[dict]:
        return self._list_entities("sources")

    @staticmethod
    def _envelope(payload: dict) -> dict:
        value = _fields(payload, {"app_id", "profile_id", "subject", "occurred_at", "sources", "inputs"},
                        {"supersedes"})
        for field in ("app_id", "profile_id", "subject"):
            _identifier(value[field], field)
        value["occurred_at"] = _timestamp(value["occurred_at"], "occurred_at")
        if (not isinstance(value["sources"], list) or len(value["sources"]) > 100
                or any(not isinstance(item, str) for item in value["sources"])):
            raise ValidationError("Use a bounded list of source identifiers.", "invalid_sources", field="sources")
        for source in value["sources"]:
            _identifier(source, "sources")
        if len(set(value["sources"])) != len(value["sources"]):
            raise ValidationError("Source identifiers must be distinct.", "duplicate_source", field="sources")
        if not isinstance(value["inputs"], dict):
            raise ValidationError("Use an inputs object.", "invalid_inputs", field="inputs")
        if value.get("supersedes") is None:
            value.pop("supersedes", None)
        else:
            _identifier(value["supersedes"], "supersedes")
        return value

    @staticmethod
    def _decorate(connection: sqlite3.Connection, record: dict) -> dict:
        value = _copy(record)
        review = connection.execute(
            "SELECT data FROM reviews WHERE record_id=? ORDER BY audit_seq DESC LIMIT 1",
            (value["id"],),
        ).fetchone()
        child = connection.execute("SELECT id FROM records WHERE supersedes=?", (value["id"],)).fetchone()
        value["review"] = json.loads(review["data"]) if review else None
        value["superseded_by"] = child["id"] if child else None
        return value

    def _ingest(self, connection: sqlite3.Connection, payload: dict, key: str,
                actor: str, evaluator: Callable, now: str) -> dict:
        digest = hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()
        existing = connection.execute("SELECT data,payload_digest FROM records WHERE request_id=?", (key,)).fetchone()
        if existing:
            if existing["payload_digest"] != digest:
                raise ConflictError("The idempotency key already identifies different evidence.", "idempotency_conflict")
            return {"record": self._decorate(connection, json.loads(existing["data"])), "replayed": True}
        found = connection.execute("SELECT data FROM profiles WHERE id=?", (payload["profile_id"],)).fetchone()
        if found is None:
            raise NotFoundError("The profile does not exist.", "profile_not_found")
        profile = json.loads(found["data"])
        if profile["app_id"] != payload["app_id"]:
            raise ValidationError("The profile belongs to a different application.", "profile_app_mismatch")
        sources = {row["id"]: json.loads(row["data"]) for row in connection.execute("SELECT id,data FROM sources")}
        if any(source not in sources for source in payload["sources"]):
            raise ValidationError("Register each declared source before ingestion.", "source_not_registered", field="sources")
        previous = [json.loads(row["data"]) for row in connection.execute(
            "SELECT data FROM records WHERE app_id=? AND subject=? ORDER BY audit_seq",
            (payload["app_id"], payload["subject"]),
        )]
        if payload.get("supersedes"):
            original = next((record for record in previous if record["id"] == payload["supersedes"]), None)
            if (original is None or original["profile_id"] != payload["profile_id"]
                    or original["result"]["status"] != "insufficient_evidence"):
                raise ValidationError("Only matching pending evidence can be completed.", "invalid_supersedes")
            if connection.execute("SELECT 1 FROM records WHERE supersedes=?", (payload["supersedes"],)).fetchone():
                raise ConflictError("This pending record already has a completion.", "already_superseded")
        context = {"now": now, "sources": sources, "previous_records": previous}
        try:
            # The trusted history grows across bounded records. Do not apply a
            # per-request size/depth limit to the whole database snapshot.
            result = _copy(evaluator(_copy(payload), _copy(profile), deepcopy(context)))
        except StoreError:
            raise
        except ValueError as error:
            code = getattr(error, "code", "invalid_evidence")
            field = getattr(error, "field", None)
            if not isinstance(code, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", code):
                code = "invalid_evidence"
            if not isinstance(field, str) or not re.fullmatch(r"[A-Za-z0-9_.]{1,80}", field):
                field = None
            raise ValidationError("The evidence inputs do not satisfy the application contract.", code, field=field) from None
        except Exception:
            raise UnavailableError("The evidence evaluator is unavailable.", "evaluation_unavailable") from None
        if (not isinstance(result, dict) or not isinstance(result.get("status"), str)
                or result["status"] not in STATUSES
                or not isinstance(result.get("reason_codes"), list)
                or not all(isinstance(code, str) for code in result["reason_codes"])
                or not isinstance(result.get("metrics"), dict)
                or not isinstance(result.get("contract_version"), str)
                or not result["contract_version"]):
            raise ValidationError("The evaluator returned an invalid result.", "invalid_evaluation")
        record = {"id": uuid.uuid4().hex, **payload, "result": result, "received_at": now,
                  "actor": actor, "request_id": key, "payload_digest": digest}
        self._insert(connection, "record.ingested", record)
        return {"record": self._decorate(connection, record), "replayed": False}

    def ingest(self, payload: dict, idempotency_key: str, actor: str, evaluator: Callable) -> dict:
        _actor(actor, {"admin", "operator"})
        key = _identifier(idempotency_key, "idempotency_key")
        value = self._envelope(payload)
        with self._transaction(write=True) as connection:
            return self._ingest(connection, value, key, actor, evaluator, self._now())

    def ingest_batch(self, items: list[dict], actor: str, evaluator: Callable) -> list[dict]:
        """Items are {payload: envelope, request_id: string}; all-or-nothing."""
        _actor(actor, {"admin", "operator"})
        if not isinstance(items, list) or not 1 <= len(items) <= 100:
            raise ValidationError("A batch must contain 1 to 100 items.", "invalid_batch")
        checked = []
        for item in items:
            value = _fields(item, {"payload", "request_id"})
            checked.append((self._envelope(value["payload"]), _identifier(value["request_id"], "request_id")))
        with self._transaction(write=True) as connection:
            now = self._now()
            return [self._ingest(connection, payload, key, actor, evaluator, now)
                    for payload, key in checked]

    def get_record(self, record_id: str) -> dict:
        _identifier(record_id, "record_id")
        with self._transaction() as connection:
            row = connection.execute("SELECT data FROM records WHERE id=?", (record_id,)).fetchone()
            if row is None:
                raise NotFoundError("The evidence record does not exist.", "record_not_found")
            return self._decorate(connection, json.loads(row["data"]))

    def list_records(self, limit: int = 50, offset: int = 0, app_id: str | None = None,
                     status: str | None = None, subject: str | None = None) -> dict:
        if type(limit) is not int or not 1 <= limit <= 100 or type(offset) is not int or offset < 0:
            raise ValidationError("Use a valid limit and offset.", "invalid_pagination")
        clauses, values = [], []
        for column, value in (("app_id", app_id), ("subject", subject)):
            if value is not None:
                _identifier(value, column)
                clauses.append(f"{column}=?")
                values.append(value)
        if status is not None:
            if not isinstance(status, str) or status not in STATUSES:
                raise ValidationError("Use a supported evidence status.", "invalid_status")
            clauses.append("status=?")
            values.append(status)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._transaction() as connection:
            total = connection.execute("SELECT COUNT(*) FROM records" + where, values).fetchone()[0]
            rows = connection.execute("SELECT data FROM records" + where + " ORDER BY audit_seq DESC LIMIT ? OFFSET ?",
                                      (*values, limit, offset)).fetchall()
            return {"items": [self._decorate(connection, json.loads(row["data"])) for row in rows], "total": total}

    def review_record(self, record_id: str, decision: str, note: str, actor: str) -> dict:
        _actor(actor, {"admin", "operator"})
        _identifier(record_id, "record_id")
        if not isinstance(decision, str) or decision not in DECISIONS:
            raise ValidationError("Use a supported review decision.", "invalid_decision")
        _text(note, "note", 500, empty=True)
        with self._transaction(write=True) as connection:
            if not connection.execute("SELECT 1 FROM records WHERE id=?", (record_id,)).fetchone():
                raise NotFoundError("The evidence record does not exist.", "record_not_found")
            review = {"id": uuid.uuid4().hex, "record_id": record_id, "decision": decision,
                      "note": note, "actor": actor, "created_at": self._now()}
            self._insert(connection, "review.recorded", review)
            return review

    def summary(self) -> dict:
        with self._transaction() as connection:
            records = [json.loads(row["data"]) for row in connection.execute("SELECT data FROM records ORDER BY audit_seq")]
            superseded = {record["supersedes"] for record in records if record.get("supersedes")}
            active = [record for record in records if record["id"] not in superseded]
            statuses = Counter(record["result"]["status"] for record in active)
            reviewed = {row[0] for row in connection.execute("SELECT DISTINCT record_id FROM reviews")}
            windows = {}
            for record in active:
                if record["app_id"] != "grid.warning_outcome":
                    continue
                inputs = record["inputs"]
                try:
                    window = (_timestamp(inputs.get("forecast_window_start"), "window"),
                              _timestamp(inputs.get("forecast_window_end"), "window"))
                except ValidationError:
                    window = (record["id"],)
                windows[(record["subject"], *window)] = record
            grid = {name: 0 for name in ("hit", "missed_warning", "false_warning", "correct_quiet", "pending")}
            for record in windows.values():
                outcome = record["result"]["metrics"].get("outcome")
                if record["result"]["status"] == "insufficient_evidence" or outcome not in grid:
                    outcome = "pending"
                grid[outcome] += 1
            grid["evaluated"] = sum(grid[name] for name in ("hit", "missed_warning", "false_warning", "correct_quiet"))
            positive = grid["hit"] + grid["false_warning"]
            occurred = grid["hit"] + grid["missed_warning"]
            grid["precision"] = grid["hit"] / positive if positive else None
            grid["recall"] = grid["hit"] / occurred if occurred else None
            return {"records": len(records), "active_records": len(active), "superseded": len(superseded),
                    **{status: statuses[status] for status in sorted(STATUSES)},
                    "unreviewed": sum(record["result"]["status"] == "needs_review" and record["id"] not in reviewed
                                      for record in active),
                    "profiles": connection.execute("SELECT COUNT(*) FROM profiles").fetchone()[0],
                    "sources": connection.execute("SELECT COUNT(*) FROM sources").fetchone()[0], "grid": grid}

    @staticmethod
    def _verify(connection: sqlite3.Connection, expected_count: int | None = None,
                expected_head: str | None = None) -> dict:
        errors = []
        previous = ZERO_HASH
        count = 0
        expected = {table: {} for table in _ENTITY_COLUMNS}
        if (connection.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION
                or connection.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID):
            errors.append("schema_identity_mismatch")
        for row in connection.execute("SELECT * FROM audit_events ORDER BY seq"):
            count += 1
            try:
                event = json.loads(row["data"])
                if (set(event) != {"seq", "kind", "entity_id", "entity", "actor", "created_at", "previous_hash", "hash"}
                        or type(event["seq"]) is not int
                        or _canonical(event) != row["data"]):
                    raise ValueError
                if any(event[key] != row[key] for key in ("seq", "kind", "entity_id", "actor", "created_at", "previous_hash", "hash")):
                    raise ValueError
                body = {key: value for key, value in event.items() if key != "hash"}
                if (event["seq"] != count or event["previous_hash"] != previous
                        or hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest() != event["hash"]):
                    errors.append(f"event_chain_mismatch:{count}")
                previous = event["hash"]
                entity = event["entity"]
                if (event["kind"] not in _KINDS or entity["id"] != event["entity_id"]
                        or entity["actor"] != event["actor"]
                        or entity.get("created_at", entity.get("received_at")) != event["created_at"]):
                    raise ValueError
                table = _KINDS[event["kind"]]
                if entity["id"] in expected[table]:
                    errors.append(f"duplicate_audited_entity:{count}")
                expected[table][entity["id"]] = (event["seq"], entity)
            except (ValueError, TypeError, KeyError, AttributeError):
                errors.append(f"invalid_event:{count}")
                previous = row["hash"]
        actual = {}
        for table, columns in _ENTITY_COLUMNS.items():
            actual[table] = {}
            for row in connection.execute(f"SELECT * FROM {table}"):
                try:
                    entity = json.loads(row["data"])
                    actual[table][row["id"]] = entity
                    recorded = expected[table].get(row["id"])
                    if (recorded is None or recorded[0] != row["audit_seq"]
                            or _canonical(recorded[1]) != row["data"]
                            or _canonical(entity) != row["data"]
                            or any(entity.get(column) != row[column] for column in columns)):
                        errors.append(f"projection_mismatch:{table}")
                    if table == "records":
                        envelope = {key: entity[key] for key in ("app_id", "profile_id", "subject", "occurred_at", "sources", "inputs")}
                        if entity.get("supersedes"):
                            envelope["supersedes"] = entity["supersedes"]
                        if (hashlib.sha256(_canonical(envelope).encode("utf-8")).hexdigest() != entity["payload_digest"]
                                or entity["result"]["status"] != row["status"]):
                            errors.append("record_payload_mismatch")
                except (ValueError, TypeError, KeyError, AttributeError):
                    errors.append(f"invalid_projection:{table}")
            if actual[table].keys() != expected[table].keys():
                errors.append(f"entity_inventory_mismatch:{table}")
        links = set()
        for entity in actual["records"].values():
            try:
                profile = actual["profiles"].get(entity["profile_id"])
                if not profile or profile["app_id"] != entity["app_id"]:
                    errors.append("record_profile_mismatch")
                links.update((entity["id"], source, position) for position, source in enumerate(entity["sources"]))
            except (KeyError, TypeError, AttributeError):
                errors.append("invalid_record_references")
        if links != {tuple(row) for row in connection.execute("SELECT record_id,source_id,position FROM record_sources")}:
            errors.append("source_link_projection_mismatch")
        if connection.execute("PRAGMA foreign_key_check").fetchone():
            errors.append("foreign_key_mismatch")
        if expected_count is not None and count != expected_count:
            errors.append("external_count_mismatch")
        if expected_head is not None and previous != expected_head:
            errors.append("external_head_mismatch")
        head = previous if isinstance(previous, str) and _SHA256.fullmatch(previous) else None
        return {"ok": not errors, "count": count, "head": head,
                "errors": list(dict.fromkeys(errors))[:100],
                "external_checkpoint_checked": expected_count is not None or expected_head is not None}

    def verify(self, expected_count: int | None = None, expected_head: str | None = None) -> dict:
        if expected_count is not None and (type(expected_count) is not int or expected_count < 0):
            raise ValidationError("Use a nonnegative checkpoint count.", "invalid_checkpoint")
        if expected_head is not None and (not isinstance(expected_head, str) or not _SHA256.fullmatch(expected_head)):
            raise ValidationError("Use a SHA-256 checkpoint head.", "invalid_checkpoint")
        try:
            with self._transaction() as connection:
                return self._verify(connection, expected_count, expected_head)
        except StoreError:
            return {"ok": False, "count": 0, "head": None, "errors": ["database_unreadable"],
                    "external_checkpoint_checked": expected_count is not None or expected_head is not None}

    def export(self) -> dict:
        with self._transaction() as connection:
            checkpoint = self._verify(connection)
            if not checkpoint["ok"]:
                raise IntegrityError("The evidence ledger failed verification.", "ledger_integrity_failed")
            return {"schema_version": SCHEMA_VERSION,
                    **{table: [json.loads(row["data"]) for row in connection.execute(f"SELECT data FROM {table} ORDER BY audit_seq")]
                       for table in _ENTITY_COLUMNS},
                    "events": [json.loads(row["data"]) for row in connection.execute("SELECT data FROM audit_events ORDER BY seq")],
                    "checkpoint": {"count": checkpoint["count"], "head": checkpoint["head"]},
                    "scope": "Content integrity only; retain the checkpoint independently to detect a complete rewrite or truncation."}

    def backup(self, destination: str | Path) -> dict:
        target = Path(destination).absolute()
        created = False
        try:
            with self._transaction() as connection:
                checkpoint = self._verify(connection)
                if not checkpoint["ok"]:
                    raise IntegrityError("The evidence ledger failed verification.", "ledger_integrity_failed")
                created = _prepare_file(target, exclusive=True)
                backup_connection = sqlite3.connect(target, timeout=5.0)
                try:
                    connection.backup(backup_connection)
                finally:
                    backup_connection.close()
                return {"path": str(target), "bytes": target.stat().st_size,
                        "checkpoint": {"count": checkpoint["count"], "head": checkpoint["head"]}}
        except BaseException:
            if created:
                try:
                    target.unlink(missing_ok=True)
                except OSError:
                    pass
            raise
