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
from contextlib import closing, contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
import errno
import os
from pathlib import Path
import re
import sqlite3
from typing import Any, Callable, Iterator
import uuid


SCHEMA_VERSION = 3
APPLICATION_ID = 0x524B4F50
ZERO_HASH = "0" * 64
APPLICATION_REPORT_LIMIT = 10_000
PREVIEW_DATABASE_LIMIT = 64 * 1024 * 1024
STATUSES = {"accepted", "needs_review", "insufficient_evidence"}
DECISIONS = {"acknowledged", "investigating", "resolved"}
SOURCE_KINDS = {
    "sensor", "forecast", "report", "assay", "registry", "fixture",
    "calibration", "manifest", "transaction", "observation", "other",
}
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_KINDS_V1 = {
    "profile.created": "profiles", "source.created": "sources",
    "record.ingested": "records", "review.recorded": "reviews",
}
_ENTITY_COLUMNS_V1 = {
    "profiles": ("id", "app_id", "created_at"),
    "sources": ("id", "kind", "subject", "created_at"),
    "records": ("id", "app_id", "profile_id", "subject", "occurred_at",
                "received_at", "request_id", "payload_digest", "supersedes"),
    "reviews": ("id", "record_id", "decision", "created_at"),
}
_KINDS_V2 = {**_KINDS_V1, "pilot.created": "pilots"}
_ENTITY_COLUMNS_V2 = {**_ENTITY_COLUMNS_V1, "pilots": (
    "id", "profile_id", "forecast_source_id", "observation_source_id", "created_at", "plan_digest",
)}
_KINDS = {**_KINDS_V2, "prediction.registered": "predictions", "prediction.outcome_recorded": "prediction_outcomes"}
_ENTITY_COLUMNS = {**_ENTITY_COLUMNS_V2,
    "predictions": ("id", "app_id", "profile_id", "subject", "group_id", "cohort_id", "target_key",
                    "forecast_source_id", "observation_source_id", "request_id", "payload_digest", "created_at"),
    "prediction_outcomes": ("id", "prediction_id", "source_id", "request_id", "payload_digest", "created_at"),
}
_SCHEMA_V1 = (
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
_PILOT_SCHEMA = (
    """CREATE TABLE pilots (
        id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id),
        forecast_source_id TEXT NOT NULL REFERENCES sources(id),
        observation_source_id TEXT NOT NULL REFERENCES sources(id),
        created_at TEXT NOT NULL, plan_digest TEXT NOT NULL,
        audit_seq INTEGER NOT NULL UNIQUE REFERENCES audit_events(seq),
        data TEXT NOT NULL)""",
)
_SCHEMA_V2 = _SCHEMA_V1 + _PILOT_SCHEMA
_PROSPECTIVE_SCHEMA = (
    """CREATE TABLE predictions (
        id TEXT PRIMARY KEY, app_id TEXT NOT NULL,
        profile_id TEXT NOT NULL REFERENCES profiles(id), subject TEXT NOT NULL,
        group_id TEXT NOT NULL, cohort_id TEXT NOT NULL, target_key TEXT NOT NULL UNIQUE,
        forecast_source_id TEXT NOT NULL REFERENCES sources(id),
        observation_source_id TEXT NOT NULL REFERENCES sources(id),
        request_id TEXT NOT NULL UNIQUE, payload_digest TEXT NOT NULL, created_at TEXT NOT NULL,
        audit_seq INTEGER NOT NULL UNIQUE REFERENCES audit_events(seq), data TEXT NOT NULL)""",
    """CREATE TABLE prediction_outcomes (
        id TEXT PRIMARY KEY, prediction_id TEXT NOT NULL UNIQUE REFERENCES predictions(id),
        source_id TEXT NOT NULL REFERENCES sources(id), request_id TEXT NOT NULL UNIQUE,
        payload_digest TEXT NOT NULL, created_at TEXT NOT NULL,
        audit_seq INTEGER NOT NULL UNIQUE REFERENCES audit_events(seq), data TEXT NOT NULL)""",
    "CREATE INDEX predictions_application ON predictions(app_id,audit_seq)",
    "CREATE INDEX predictions_group ON predictions(group_id,audit_seq)",
)
_SCHEMA = _SCHEMA_V2 + _PROSPECTIVE_SCHEMA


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


class LimitError(StoreError):
    status_code = 413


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


def _guards(connection: sqlite3.Connection, tables) -> None:
    for table in tables:
        for operation in ("UPDATE", "DELETE"):
            connection.execute(
                f"CREATE TRIGGER {table}_no_{operation.lower()} BEFORE {operation} "
                f"ON {table} BEGIN SELECT RAISE(ABORT, 'immutable evidence'); END"
            )


def _checkpoint_arguments(expected_count, expected_head) -> None:
    if expected_count is not None and (type(expected_count) is not int or expected_count < 0):
        raise ValidationError("Use a nonnegative checkpoint count.", "invalid_checkpoint")
    if expected_head is not None and (not isinstance(expected_head, str) or not _SHA256.fullmatch(expected_head)):
        raise ValidationError("Use a SHA-256 checkpoint head.", "invalid_checkpoint")


def _pilot_call(operation, *args):
    from .pilots import PilotError
    try:
        return operation(*args)
    except PilotError as error:
        raise ValidationError(str(error), error.code, field=error.field) from None


def _sync_directory(directory: Path) -> bool:
    if not hasattr(os, "O_DIRECTORY"):
        return False
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            os.fsync(descriptor)
            return True
        except OSError as error:
            if error.errno in {errno.EINVAL, errno.ENOTSUP}:
                return False
            raise
    finally:
        os.close(descriptor)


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


def _backup_destination(source: Path, target: Path) -> None:
    """Keep an export away from SQLite's source file and disposable auxiliaries."""
    try:
        resolved_source = source.resolve()
        resolved_target = target.resolve()
        reserved = {Path(str(resolved_source) + suffix) for suffix in ("", "-journal", "-wal", "-shm")}
        reserved.update(Path(str(source) + suffix).resolve() for suffix in ("", "-journal", "-wal", "-shm"))
        same_file = target.exists() and source.exists() and os.path.samefile(source, target)
    except (OSError, RuntimeError):
        raise ValidationError("Use a separate regular backup destination.", "invalid_backup_destination") from None
    if resolved_target in reserved or same_file:
        raise ValidationError("The backup must be separate from the source database and its SQLite auxiliary paths.",
                              "invalid_backup_destination")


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
                _guards(connection, (*_ENTITY_COLUMNS, "record_sources", "audit_events"))
                connection.execute(f"PRAGMA application_id = {APPLICATION_ID}")
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version in (1, 2) and application == APPLICATION_ID:
                raise IntegrityError("An older schema requires an explicit verified-backup migration before this service opens it.",
                                     "migration_required")
            elif version != SCHEMA_VERSION or application != APPLICATION_ID:
                raise IntegrityError("The database schema is not supported.", "unsupported_schema")
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _upgrade_schema_1(connection: sqlite3.Connection) -> None:
        for statement in _PILOT_SCHEMA:
            connection.execute(statement)
        _guards(connection, ("pilots",))
        Store._upgrade_schema_2(connection)

    @staticmethod
    def _upgrade_schema_2(connection: sqlite3.Connection) -> None:
        for statement in _PROSPECTIVE_SCHEMA:
            connection.execute(statement)
        _guards(connection, ("predictions", "prediction_outcomes"))
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @classmethod
    def migrate(cls, path: str | Path, backup_destination: str | Path, *,
                expected_version: int = 1, expected_count: int | None = None,
                expected_head: str | None = None) -> dict:
        """Explicit additive v1/v2→v3 migration with a verified, exclusive backup.

        A reserved write lock excludes other writers during verification, backup
        and DDL. A separate read-only connection copies the committed old snapshot;
        backing up the connection's own open write transaction would block.
        The old ledger is not appended, rewritten or rehashed by migration.
        """
        if type(expected_version) is not int or expected_version not in (1, 2):
            raise ValidationError("Only an explicitly expected schema 1 or 2 database can be migrated.", "invalid_migration_version")
        _checkpoint_arguments(expected_count, expected_head)
        source = Path(path).absolute()
        target = Path(backup_destination).absolute()
        _backup_destination(source, target)
        if source.is_symlink() or not source.is_file():
            raise UnavailableError("Use an existing regular database file.", "storage_unavailable")
        migrating = object.__new__(cls)
        migrating.path = source
        connection = None
        backup_created = backup_verified = False
        try:
            connection = migrating._connect()
            connection.execute("BEGIN IMMEDIATE")
            if (connection.execute("PRAGMA user_version").fetchone()[0] != expected_version
                    or connection.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID):
                raise IntegrityError("The source database is not the explicitly expected older application schema.", "unsupported_schema")
            verified = cls._verify(connection, expected_count, expected_head, schema_version=expected_version)
            if not verified["ok"]:
                raise IntegrityError("The older ledger failed verification; migration is disabled.", "ledger_integrity_failed")
            checkpoint = {"count": verified["count"], "head": verified["head"]}
            backup_created = _prepare_file(target, exclusive=True)
            with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=5.0)) as copy_source:
                with closing(sqlite3.connect(target, timeout=5.0, isolation_level=None)) as backup:
                    backup.row_factory = sqlite3.Row
                    backup.execute("PRAGMA synchronous = FULL")
                    copy_source.backup(backup)
                    backup.execute("BEGIN")
                    checked = cls._verify(backup, checkpoint["count"], checkpoint["head"], schema_version=expected_version)
                    if not checked["ok"]:
                        raise IntegrityError("The migration backup failed verification.", "backup_integrity_failed")
                    backup.commit()
            with target.open("rb") as durable_backup:
                os.fsync(durable_backup.fileno())
            directory_synced = _sync_directory(target.parent)
            backup_verified = True
            if expected_version == 1:
                cls._upgrade_schema_1(connection)
            else:
                cls._upgrade_schema_2(connection)
            after = cls._verify(connection, checkpoint["count"], checkpoint["head"])
            if not after["ok"]:
                raise IntegrityError("The additive migration did not preserve the verified evidence checkpoint.", "migration_verification_failed")
            connection.commit()
            return {"from_version": expected_version, "to_version": SCHEMA_VERSION,
                    "backup": {"path": str(target), "bytes": target.stat().st_size,
                               "schema_version": expected_version, "directory_synced": directory_synced,
                               "checkpoint": checkpoint},
                    "checkpoint": checkpoint}
        except StoreError:
            if connection is not None:
                connection.rollback()
            raise
        except (sqlite3.Error, OSError):
            if connection is not None:
                connection.rollback()
            raise UnavailableError("Migration could not complete. The source transaction was rolled back; retain any verified backup.",
                                   "migration_unavailable") from None
        except BaseException:
            if connection is not None:
                connection.rollback()
            raise
        finally:
            if connection is not None:
                connection.close()
            if backup_created and not backup_verified:
                try:
                    target.unlink(missing_ok=True)
                except OSError:
                    pass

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

    def add_pilot(self, plan: dict, actor: str) -> dict:
        from .pilots import create_plan, normalize_plan
        _actor(actor, {"admin"})
        requested = _pilot_call(normalize_plan, _copy(plan))
        with self._transaction(write=True) as connection:
            found = connection.execute("SELECT data FROM profiles WHERE id=?", (requested["profile_id"],)).fetchone()
            profile = json.loads(found["data"]) if found else None
            sources = {row["id"]: json.loads(row["data"]) for row in connection.execute("SELECT id,data FROM sources")}
            value = _pilot_call(create_plan, requested, profile, sources, self._now(), actor)
            self._insert(connection, "pilot.created", value)
        return value

    @staticmethod
    def _pilot(connection: sqlite3.Connection, pilot_id: str) -> dict:
        row = connection.execute("SELECT data FROM pilots WHERE id=?", (pilot_id,)).fetchone()
        if row is None:
            raise NotFoundError("The pilot plan does not exist.", "pilot_not_found")
        return json.loads(row["data"])

    def list_pilots(self) -> list[dict]:
        with self._transaction() as connection:
            if not self._verify(connection)["ok"]:
                raise IntegrityError("The evidence ledger failed verification.", "ledger_integrity_failed")
            return [json.loads(row["data"]) for row in connection.execute("SELECT data FROM pilots ORDER BY audit_seq")]

    def get_pilot(self, pilot_id: str) -> dict:
        _identifier(pilot_id, "pilot_id")
        with self._transaction() as connection:
            if not self._verify(connection)["ok"]:
                raise IntegrityError("The evidence ledger failed verification.", "ledger_integrity_failed")
            return self._pilot(connection, pilot_id)

    def pilot_report(self, pilot_id: str, *, expected_count: int | None = None,
                     expected_head: str | None = None) -> dict:
        from .pilots import PilotError, build_report
        _identifier(pilot_id, "pilot_id")
        _checkpoint_arguments(expected_count, expected_head)
        with self._transaction() as connection:
            verified = self._verify(connection, expected_count, expected_head)
            if not verified["ok"]:
                raise IntegrityError("The evidence ledger or requested checkpoint failed verification.", "ledger_integrity_failed")
            plan = self._pilot(connection, pilot_id)
            records = [json.loads(row["data"]) for row in connection.execute("SELECT data FROM records ORDER BY audit_seq")]
            checkpoint = {"count": verified["count"], "head": verified["head"]}
            try:
                return build_report(plan, records, self._now(), checkpoint)
            except (PilotError, TypeError, KeyError, AttributeError):
                raise IntegrityError("The retained pilot history cannot form a consistent report.", "pilot_history_invalid") from None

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
        from .prospective import ordinary_target_key
        reserved_target = ordinary_target_key(payload)
        if reserved_target is not None and connection.execute(
                "SELECT 1 FROM predictions WHERE target_key=?", (reserved_target,)).fetchone():
            raise ConflictError("This target belongs to a prospective registration; use its outcome endpoint.",
                                "prospective_target_reserved", field="inputs")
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

    def ingest_batch(self, items: list[dict], actor: str, evaluator: Callable, *,
                     row_offset: int | None = None) -> list[dict]:
        """Items are {payload: envelope, request_id: string}; all-or-nothing."""
        _actor(actor, {"admin", "operator"})
        if not isinstance(items, list) or not 1 <= len(items) <= 100:
            raise ValidationError("A batch must contain 1 to 100 items.", "invalid_batch")
        checked = []
        for index, item in enumerate(items):
            try:
                value = _fields(item, {"payload", "request_id"})
                checked.append((self._envelope(value["payload"]), _identifier(value["request_id"], "request_id")))
            except StoreError as error:
                if row_offset is not None:
                    error.row = row_offset + index
                raise
        with self._transaction(write=True) as connection:
            now = self._now()
            results = []
            for index, (payload, key) in enumerate(checked):
                try:
                    results.append(self._ingest(connection, payload, key, actor, evaluator, now))
                except StoreError as error:
                    if row_offset is not None:
                        error.row = row_offset + index
                    raise
            return results

    @classmethod
    def _checked_application_batch(cls, app_id: str, items: list[dict], actor: str) -> list[tuple]:
        """Validate application identity and distinct request IDs before storage."""
        from .contracts import catalog
        _actor(actor, {"admin", "operator"})
        if app_id not in {entry["id"] for entry in catalog()}:
            raise ValidationError("Select a registered application contract.", "unknown_application", field="app_id")
        if not isinstance(items, list) or not 1 <= len(items) <= 100:
            raise ValidationError("A batch must contain 1 to 100 items.", "invalid_batch")
        checked, keys = [], set()
        for number, item in enumerate(items, 2):
            try:
                value = _fields(item, {"payload", "request_id"})
                payload = cls._envelope(value["payload"])
                key = _identifier(value["request_id"], "request_id")
                if payload["app_id"] != app_id:
                    raise ValidationError("Every row must use the selected application.", "application_mismatch", field="app_id")
                if key in keys:
                    raise ValidationError("Each row must have a distinct request ID.", "duplicate_request_id", field="request_id")
                keys.add(key)
                checked.append((payload, key))
            except StoreError as error:
                error.row = number
                raise
        return checked

    @staticmethod
    def _audit_checkpoint(connection: sqlite3.Connection) -> dict:
        """Read the head within a transaction whose ledger has been verified."""
        last = connection.execute("SELECT seq, hash FROM audit_events ORDER BY seq DESC LIMIT 1").fetchone()
        return {"count": last["seq"], "head": last["hash"]} if last else {"count": 0, "head": ZERO_HASH}

    def commit_application_batch(self, app_id: str, items: list[dict], actor: str,
                                 evaluator: Callable, *, expected_count: int,
                                 expected_head: str) -> dict:
        """Commit against the reviewed ledger head, returning exact before/after receipts.

        The comparison, evaluation, inserts and resulting checkpoint share one
        write transaction. A changed ledger rejects the entire operation. The
        evaluator still uses the current clock; a preview never freezes time.
        """
        if (type(expected_count) is not int or expected_count < 0
                or not isinstance(expected_head, str) or not _SHA256.fullmatch(expected_head)):
            raise ValidationError("Supply a nonnegative audit count and lowercase SHA-256 head.",
                                  "invalid_checkpoint", field="checkpoint")
        checked = self._checked_application_batch(app_id, items, actor)
        with self._transaction(write=True) as connection:
            previous = self._audit_checkpoint(connection)
            if previous != {"count": expected_count, "head": expected_head}:
                raise ConflictError("The evidence ledger changed after preview. Review a fresh preview before import.",
                                    "checkpoint_changed", field="checkpoint")
            now = self._now()
            results = []
            for number, (payload, key) in enumerate(checked, 2):
                try:
                    results.append(self._ingest(connection, payload, key, actor, evaluator, now))
                except StoreError as error:
                    error.row = number
                    raise
            return {"app_id": app_id, "items": results, "previous_checkpoint": previous,
                    "checkpoint": self._audit_checkpoint(connection), "evaluated_at": now}

    def preview_application_batch(self, app_id: str, items: list[dict], actor: str,
                                  evaluator: Callable) -> dict:
        """Evaluate the complete ordered batch in an isolated in-memory snapshot.

        The persistent database is only read. Previewed rows do not reserve IDs,
        consume sequences or create audit events. Import evaluates again against
        its own transaction and clock, so a preview is not a commit guarantee.
        """
        checked = self._checked_application_batch(app_id, items, actor)
        with self._transaction() as connection:
            verified = self._verify(connection)
            if not verified["ok"]:
                raise IntegrityError("The evidence ledger failed verification.", "ledger_integrity_failed")
            size = (connection.execute("PRAGMA page_count").fetchone()[0]
                    * connection.execute("PRAGMA page_size").fetchone()[0])
            if size > PREVIEW_DATABASE_LIMIT:
                raise LimitError("Preview requires a workspace of at most 64 MiB.", "preview_database_limit")
            checkpoint = {"count": verified["count"], "head": verified["head"]}
            now = self._now()
            with closing(sqlite3.connect(":memory:", isolation_level=None)) as preview:
                preview.row_factory = sqlite3.Row
                connection.backup(preview)
                preview.execute("PRAGMA foreign_keys = ON")
                preview.execute("BEGIN IMMEDIATE")
                rows = []
                try:
                    for number, (payload, key) in enumerate(checked, 2):
                        try:
                            result = self._ingest(preview, payload, key, actor, evaluator, now)
                        except StoreError as error:
                            error.row = number
                            raise
                        rows.append({"row": number, "request_id": key, "replayed": result["replayed"],
                                     "result": result["record"]["result"]})
                finally:
                    preview.rollback()
            return {"preview": True, "app_id": app_id, "rows": rows,
                    "summary": {status: sum(row["result"]["status"] == status for row in rows)
                                for status in sorted(STATUSES)},
                    "checkpoint": checkpoint, "evaluated_at": now}

    def application_report(self, app_id: str, *, profile_id: str | None = None,
                           start: str | None = None, end: str | None = None) -> dict:
        """Build a complete application report and checkpoint from one read snapshot."""
        from .application_reports import ApplicationReportError, build_application_report
        from .contracts import catalog
        if app_id not in {entry["id"] for entry in catalog()}:
            raise ValidationError("Select a registered application contract.", "unknown_application", field="app_id")
        if profile_id is not None:
            _identifier(profile_id, "profile_id")
        with self._transaction() as connection:
            verified = self._verify(connection)
            if not verified["ok"]:
                raise IntegrityError("The evidence ledger failed verification.", "ledger_integrity_failed")
            retained = connection.execute(
                "SELECT data FROM records WHERE app_id=? ORDER BY audit_seq LIMIT ?",
                (app_id, APPLICATION_REPORT_LIMIT + 1),
            ).fetchall()
            if len(retained) > APPLICATION_REPORT_LIMIT:
                raise LimitError("This application exceeds the 10000-record report limit; use an offline export.",
                                 "application_report_limit")
            profiles = [json.loads(row["data"]) for row in connection.execute(
                "SELECT data FROM profiles WHERE app_id=? ORDER BY audit_seq", (app_id,)
            )]
            records = [self._decorate(connection, json.loads(row["data"])) for row in retained]
            checkpoint = {"count": verified["count"], "head": verified["head"]}
            try:
                return build_application_report(app_id, records, profiles, self._now(), checkpoint,
                                                profile_id=profile_id, start=start, end=end)
            except ApplicationReportError as error:
                if error.field in {"app_id", "profile_id", "start", "end", "filters"}:
                    raise ValidationError(str(error), error.code, field=error.field) from None
                raise IntegrityError("The retained application history cannot form a consistent report.",
                                     "application_history_invalid") from None

    def learning_report(self, app_id: str, *, profile_id: str | None = None,
                        learning_rate: str = "0.2", min_history: int = 5) -> dict:
        """Replay learning from one verified read snapshot without changing evidence."""
        from .application_reports import ApplicationReportError
        from .learning import LearningError, build_learning_report
        from .contracts import catalog
        if app_id not in {entry["id"] for entry in catalog()}:
            raise ValidationError("Select a registered application contract.", "unknown_application", field="app_id")
        if profile_id is not None:
            _identifier(profile_id, "profile_id")
        with self._transaction() as connection:
            verified = self._verify(connection)
            if not verified["ok"]:
                raise IntegrityError("The evidence ledger failed verification.", "ledger_integrity_failed")
            retained = connection.execute(
                "SELECT data FROM records WHERE app_id=? ORDER BY audit_seq LIMIT ?",
                (app_id, APPLICATION_REPORT_LIMIT + 1),
            ).fetchall()
            if len(retained) > APPLICATION_REPORT_LIMIT:
                raise LimitError("Learning reports support at most 10000 retained records; no history was truncated.",
                                 "learning_report_limit")
            profiles = [json.loads(row["data"]) for row in connection.execute(
                "SELECT data FROM profiles WHERE app_id=? ORDER BY audit_seq", (app_id,)
            )]
            records = [self._decorate(connection, json.loads(row["data"])) for row in retained]
            checkpoint = {"count": verified["count"], "head": verified["head"]}
            try:
                return build_learning_report(app_id, records, profiles, self._now(), checkpoint,
                                             profile_id=profile_id, learning_rate=learning_rate,
                                             min_history=min_history)
            except LearningError as error:
                raise ValidationError(str(error), error.code, field=error.field) from None
            except ApplicationReportError as error:
                if error.field in {"app_id", "profile_id", "learning_rate", "min_history", "config"}:
                    raise ValidationError(str(error), error.code, field=error.field) from None
                raise IntegrityError("The retained application history cannot form a consistent learning report.",
                                     "learning_history_invalid") from None

    def learning_preview(self, app_id: str, *, group_id: str, baseline: str | bool,
                         expected_count: int, expected_head: str, expected_state_digest: str,
                         learning_rate: str = "0.2", min_history: int = 5) -> dict:
        """Estimate a next input against the exact snapshot reviewed by the caller."""
        from .application_reports import ApplicationReportError
        from .learning import predict_from_state
        if (not isinstance(group_id, str) or not _SHA256.fullmatch(group_id)
                or type(expected_count) is not int or expected_count < 0
                or not isinstance(expected_head, str) or not _SHA256.fullmatch(expected_head)
                or not isinstance(expected_state_digest, str) or not _SHA256.fullmatch(expected_state_digest)):
            raise ValidationError("Supply a learning group and the complete reviewed ledger checkpoint.",
                                  "invalid_learning_checkpoint", field="checkpoint")
        report = self.learning_report(app_id, learning_rate=learning_rate, min_history=min_history)
        if report["checkpoint"] != {"count": expected_count, "head": expected_head}:
            raise ConflictError("The retained evidence changed. Refresh the learning report before previewing.",
                                "learning_checkpoint_changed", field="checkpoint")
        group = next((item for item in report["groups"] if item["id"] == group_id), None)
        if group is None:
            raise ValidationError("Select a learning group from the current report.",
                                  "learning_group_not_found", field="group_id")
        if group["state_digest"] != expected_state_digest:
            raise ConflictError("The model differs from the reviewed state. Use the same learning configuration and refresh the report.",
                                "learning_state_changed", field="expected_state_digest")
        try:
            prediction = predict_from_state(group, baseline)
        except ApplicationReportError as error:
            raise ValidationError(str(error), error.code, field=error.field) from None
        return {"preview": True, "app_id": app_id, "group_id": group_id,
                "generated_at": report["generated_at"], "checkpoint": report["checkpoint"],
                "config": report["config"], "prediction": prediction}

    @staticmethod
    def _prospective_call(operation, *args, **kwargs):
        from .prospective import ProspectiveError
        try:
            return operation(*args, **kwargs)
        except ProspectiveError as error:
            error_type = ConflictError if error.conflict else ValidationError
            raise error_type(str(error), error.code, field=error.field) from None

    def _prospective_now(self, connection: sqlite3.Connection) -> str:
        now = self._now()
        latest = max((_timestamp(row[0], "retained_time") for row in connection.execute(
            "SELECT created_at FROM audit_events")), default=None)
        if latest is not None and now < latest:
            raise UnavailableError("The host clock precedes retained evidence; prospective operations are paused.",
                                   "prospective_clock_regressed")
        return now

    @staticmethod
    def _prospective_snapshot(connection: sqlite3.Connection) -> tuple:
        from .prospective import LIMIT
        predictions = connection.execute("SELECT data FROM predictions ORDER BY audit_seq LIMIT ?", (LIMIT + 1,)).fetchall()
        if len(predictions) > LIMIT:
            raise LimitError("The prospective workspace exceeds its bounded prediction limit; export for offline review.",
                             "prospective_prediction_limit")
        return (
            {row["id"]: json.loads(row["data"]) for row in connection.execute("SELECT id,data FROM profiles")},
            {row["id"]: json.loads(row["data"]) for row in connection.execute("SELECT id,data FROM sources")},
            [json.loads(row["data"]) for row in predictions],
            [json.loads(row["data"]) for row in connection.execute("SELECT data FROM prediction_outcomes ORDER BY audit_seq")],
        )

    @staticmethod
    def _ordinary_target_guard(connection, app_id, proposal):
        from .prospective import ordinary_target_key, target_key
        key = target_key(app_id, proposal)
        for row in connection.execute("SELECT data FROM records WHERE app_id=? AND subject=?", (app_id, proposal["subject"])):
            if ordinary_target_key(json.loads(row["data"])) == key:
                raise ConflictError("This target already has ordinary retained evidence; choose a new future target.",
                                    "prospective_target_reserved", field="target")

    @staticmethod
    def _prospective_decorate(connection, prediction, now):
        from .prospective import decorate_prediction
        found = connection.execute("SELECT data FROM prediction_outcomes WHERE prediction_id=?", (prediction["id"],)).fetchone()
        return decorate_prediction(prediction, json.loads(found["data"]) if found else None, now)

    def prospective_preview(self, app_id: str, payload: dict) -> dict:
        """Review a future prediction without reserving a target or changing state."""
        from .prospective import build_preview, normalize_proposal
        proposal = self._prospective_call(normalize_proposal, app_id, payload)
        with self._transaction() as connection:
            checked = self._verify(connection)
            if not checked["ok"]:
                raise IntegrityError("The evidence ledger failed verification.", "ledger_integrity_failed")
            now = self._prospective_now(connection)
            profiles, sources, predictions, outcomes = self._prospective_snapshot(connection)
            self._ordinary_target_guard(connection, app_id, proposal)
            checkpoint = {"count": checked["count"], "head": checked["head"]}
            return self._prospective_call(build_preview, app_id, proposal, profiles.get(proposal["profile_id"]),
                                          sources, predictions, outcomes, now, checkpoint)

    def register_prediction(self, app_id: str, payload: dict, idempotency_key: str, actor: str) -> dict:
        """Lock source/adaptive channels before a future target, in one transaction."""
        from .prospective import LIMIT, _hash, build_preview, make_prediction, normalize_proposal, GUARDS
        _actor(actor, {"admin", "operator"})
        key = _identifier(idempotency_key, "idempotency_key")
        request = self._prospective_call(normalize_proposal, app_id, payload, registration=True)
        with self._transaction(write=True) as connection:
            existing = connection.execute("SELECT data FROM predictions WHERE request_id=?", (key,)).fetchone()
            if existing:
                prediction = json.loads(existing["data"])
                if prediction["app_id"] != app_id or prediction["payload_digest"] != _hash(request):
                    raise ConflictError("The request ID already identifies another prediction.", "idempotency_conflict")
                return {"prediction": self._prospective_decorate(connection, prediction, self._now()),
                        "replayed": True, "checkpoint": self._audit_checkpoint(connection)}
            checkpoint = self._audit_checkpoint(connection)
            if checkpoint != {"count": request["expected_count"], "head": request["expected_head"]}:
                raise ConflictError("The ledger changed after preview; review a fresh prediction.",
                                    "prospective_checkpoint_changed", field="checkpoint")
            now = self._prospective_now(connection)
            profiles, sources, predictions, outcomes = self._prospective_snapshot(connection)
            if len(predictions) >= LIMIT:
                raise LimitError("The prospective workspace has reached its prediction limit.", "prospective_prediction_limit")
            proposal = {field: value for field, value in request.items() if field not in GUARDS}
            self._ordinary_target_guard(connection, app_id, proposal)
            preview = self._prospective_call(build_preview, app_id, proposal, profiles.get(proposal["profile_id"]),
                                             sources, predictions, outcomes, now, checkpoint)
            if preview["state_digest"] != request["expected_state_digest"]:
                raise ConflictError("The model differs from the reviewed state; review a fresh prediction.",
                                    "prospective_state_changed", field="expected_state_digest")
            if preview["preview_digest"] != request["expected_preview_digest"]:
                raise ConflictError("The prediction inputs differ from the reviewed preview; review them again before registration.",
                                    "prospective_preview_changed", field="expected_preview_digest")
            prediction = make_prediction(preview, request, uuid.uuid4().hex, key, actor)
            self._insert(connection, "prediction.registered", prediction)
            return {"prediction": self._prospective_decorate(connection, prediction, now),
                    "replayed": False, "checkpoint": self._audit_checkpoint(connection)}

    def complete_prediction(self, prediction_id: str, payload: dict, idempotency_key: str, actor: str) -> dict:
        """Retain one complete outcome; never recalculate the locked prediction."""
        from .prospective import _hash, make_outcome, normalize_outcome
        _actor(actor, {"admin", "operator"})
        _identifier(prediction_id, "prediction_id")
        key = _identifier(idempotency_key, "idempotency_key")
        with self._transaction(write=True) as connection:
            found = connection.execute("SELECT data FROM predictions WHERE id=?", (prediction_id,)).fetchone()
            if found is None:
                raise NotFoundError("The prediction does not exist.", "prediction_not_found")
            prediction = json.loads(found["data"])
            value = self._prospective_call(normalize_outcome, prediction, payload)
            request_digest = _hash({"prediction_id": prediction_id, **value})
            existing = connection.execute("SELECT data FROM prediction_outcomes WHERE request_id=?", (key,)).fetchone()
            if existing:
                outcome = json.loads(existing["data"])
                if outcome["payload_digest"] != request_digest:
                    raise ConflictError("The request ID already identifies another outcome.", "idempotency_conflict")
                return {"prediction": self._prospective_decorate(connection, prediction, self._now()),
                        "outcome": outcome, "replayed": True, "checkpoint": self._audit_checkpoint(connection)}
            if connection.execute("SELECT 1 FROM prediction_outcomes WHERE prediction_id=?", (prediction_id,)).fetchone():
                raise ConflictError("This prediction already has its immutable outcome.", "prospective_outcome_exists")
            now = self._prospective_now(connection)
            profile = json.loads(connection.execute("SELECT data FROM profiles WHERE id=?", (prediction["profile_id"],)).fetchone()[0])
            outcome = self._prospective_call(make_outcome, prediction, value, profile, now, uuid.uuid4().hex, key, actor)
            self._insert(connection, "prediction.outcome_recorded", outcome)
            return {"prediction": self._prospective_decorate(connection, prediction, now),
                    "outcome": outcome, "replayed": False, "checkpoint": self._audit_checkpoint(connection)}

    def prospective_report(self, app_id: str, *, profile_id: str | None = None, data_mode: str | None = None) -> dict:
        """Report the complete retained prediction population and frozen losses."""
        from .prospective import build_report
        with self._transaction() as connection:
            checked = self._verify(connection)
            if not checked["ok"]:
                raise IntegrityError("The evidence ledger failed verification.", "ledger_integrity_failed")
            now = self._prospective_now(connection)
            profiles, sources, predictions, outcomes = self._prospective_snapshot(connection)
            if profile_id is not None and (profile_id not in profiles or profiles[profile_id]["app_id"] != app_id):
                raise ValidationError("Select a profile for this application.", "prospective_profile_mismatch", field="profile_id")
            return self._prospective_call(build_report, app_id, predictions, outcomes, now,
                                          {"count": checked["count"], "head": checked["head"]},
                                          profile_id=profile_id, data_mode=data_mode)

    def ingest_pilot_batch(self, pilot_id: str, items: list[dict], actor: str, evaluator: Callable) -> list[dict]:
        """Atomic ordinary ingestion constrained to one immutable pilot plan."""
        from .pilots import validate_envelope
        _actor(actor, {"admin", "operator"})
        _identifier(pilot_id, "pilot_id")
        if not isinstance(items, list) or not 1 <= len(items) <= 100:
            raise ValidationError("A batch must contain 1 to 100 items.", "invalid_batch")
        checked = []
        for item in items:
            value = _fields(item, {"payload", "request_id"})
            checked.append((self._envelope(value["payload"]), _identifier(value["request_id"], "request_id")))
        with self._transaction(write=True) as connection:
            plan, now = self._pilot(connection, pilot_id), self._now()
            for payload, _ in checked:
                _pilot_call(validate_envelope, plan, payload)
            results = []
            for payload, key in checked:
                result = self._ingest(connection, payload, key, actor, evaluator, now)
                # Existing idempotent records must satisfy the same source gate.
                _pilot_call(validate_envelope, plan, result["record"], result["record"]["result"])
                results.append(result)
            return results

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
                expected_head: str | None = None, *, schema_version: int = SCHEMA_VERSION) -> dict:
        errors = []
        previous = ZERO_HASH
        count = 0
        entity_columns = {1: _ENTITY_COLUMNS_V1, 2: _ENTITY_COLUMNS_V2, 3: _ENTITY_COLUMNS}.get(schema_version, _ENTITY_COLUMNS)
        kinds = {1: _KINDS_V1, 2: _KINDS_V2, 3: _KINDS}.get(schema_version, _KINDS)
        expected = {table: {} for table in entity_columns}
        if (connection.execute("PRAGMA user_version").fetchone()[0] != schema_version
                or connection.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID):
            errors.append("schema_identity_mismatch")
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if tables != set(entity_columns) | {"record_sources", "audit_events"}:
            errors.append("schema_table_mismatch")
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
                if (event["kind"] not in kinds or entity["id"] != event["entity_id"]
                        or entity["actor"] != event["actor"]
                        or entity.get("created_at", entity.get("received_at")) != event["created_at"]):
                    raise ValueError
                table = kinds[event["kind"]]
                if entity["id"] in expected[table]:
                    errors.append(f"duplicate_audited_entity:{count}")
                expected[table][entity["id"]] = (event["seq"], entity)
            except (ValueError, TypeError, KeyError, AttributeError):
                errors.append(f"invalid_event:{count}")
                previous = row["hash"]
        actual = {}
        for table, columns in entity_columns.items():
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
        if schema_version >= 2:
            from .pilots import PilotError, validate_stored_plan
            for plan in actual["pilots"].values():
                try:
                    validate_stored_plan(plan, actual["profiles"].get(plan["profile_id"]), actual["sources"])
                except (PilotError, TypeError, KeyError, AttributeError):
                    errors.append("pilot_contract_mismatch")
        if schema_version == 3 and not errors:
            from .prospective import validate_history
            try:
                validate_history(json.loads(row["data"]) for row in connection.execute("SELECT data FROM audit_events ORDER BY seq"))
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
                errors.append("prospective_contract_mismatch")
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
        _checkpoint_arguments(expected_count, expected_head)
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
        _backup_destination(self.path, target)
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
