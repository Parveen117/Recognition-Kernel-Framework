"""Local application workflows for an operator who can access the database.

These commands use local filesystem authority, not HTTP role credentials. They
never enroll sources or policies. A reviewed CSV digest and ledger checkpoint
are mandatory for import, which evaluates again using the commit-time clock.
"""

from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys

from .application_csv import ApplicationCsvError, MAX_BYTES, csv_template, parse_application_csv
from .contracts import evaluate
from .store import APPLICATION_ID, SCHEMA_VERSION, Store, StoreError


COMMANDS = frozenset({"application-template", "application-preview", "application-import", "application-report"})
_SHA256 = re.compile(r"[a-f0-9]{64}\Z")


class ApplicationCliError(ValueError):
    """A fixed diagnostic that does not contain paths or supplied evidence."""


class CommittedOutputError(ApplicationCliError):
    """The database committed, but the independent receipt file was not saved."""


def add_commands(commands) -> None:
    """Add application subcommands to the existing maintenance entry point."""
    template = commands.add_parser("application-template", help="Write an empty application CSV template")
    template.add_argument("--app-id", required=True)
    template.add_argument("--output", required=True, type=Path)
    for name, help_text in (
        ("application-preview", "Evaluate a CSV batch without changing retained evidence"),
        ("application-import", "Commit a CSV batch against its reviewed digest and checkpoint"),
        ("application-report", "Export an application report from a verified database snapshot"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--db", required=True, type=Path)
        command.add_argument("--app-id", required=True)
        command.add_argument("--output", required=True, type=Path)
        if name in {"application-preview", "application-import"}:
            command.add_argument("--csv", required=True, type=Path)
        if name == "application-import":
            command.add_argument("--expected-sha256", required=True)
            command.add_argument("--expected-count", required=True, type=int)
            command.add_argument("--expected-head", required=True)
        if name == "application-report":
            command.add_argument("--profile-id")
            command.add_argument("--start", help="Inclusive UTC event boundary with explicit offset")
            command.add_argument("--end", help="Exclusive UTC event boundary with explicit offset")


def _read_csv(path: Path) -> bytes:
    """Bound the read even if a regular file grows; never wait on a pipe."""
    descriptor = None
    try:
        if path.is_symlink():
            raise ApplicationCliError("Use a regular CSV file, not a symbolic link or pipe.")
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ApplicationCliError("Use a regular CSV file, not a symbolic link or pipe.")
        if metadata.st_size > MAX_BYTES:
            raise ApplicationCliError("CSV input must not exceed 1 MiB.")
        with os.fdopen(descriptor, "rb") as source:
            descriptor = None
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ApplicationCliError("CSV input must not exceed 1 MiB.")
        return raw
    except OSError:
        raise ApplicationCliError("The CSV input could not be read. Use an accessible regular file.") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _existing_store(path: Path) -> Store:
    """Reject missing, empty and unrelated files before opening the live store."""
    try:
        if path.is_symlink() or not path.is_file():
            raise ApplicationCliError("Use an existing regular evidence database; this command will not create one.")
        # Read-only SQLite opening prevents an empty existing file from being
        # initialized as a new ledger by the service's ordinary Store factory.
        with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as connection:
            identity = connection.execute("PRAGMA application_id").fetchone()[0]
            version = connection.execute("PRAGMA user_version").fetchone()[0]
        if identity != APPLICATION_ID or version != SCHEMA_VERSION:
            raise ApplicationCliError("Use a supported initialized evidence database; migration is a separate command.")
        return Store(path)
    except (OSError, sqlite3.Error):
        raise ApplicationCliError("The existing evidence database could not be opened.") from None


def _flush_output(output) -> None:
    output.flush()
    os.fsync(output.fileno())


def _protect_database_output(database: Path, output: Path) -> None:
    """SQLite owns its database and auxiliary paths throughout a transaction."""
    try:
        database = database.resolve()
        destination = output.resolve()
    except (OSError, RuntimeError):
        raise ApplicationCliError("The database or output path could not be resolved safely.") from None
    protected = {database, *(Path(str(database) + suffix) for suffix in ("-journal", "-wal", "-shm"))}
    if destination in protected:
        raise ApplicationCliError("Choose an output path separate from the database and its SQLite storage files.")


@contextmanager
def _reserved_output(path: Path):
    """Reserve one private destination before work; never overwrite a file."""
    descriptor = None
    output = None
    identity = None
    completed = False
    try:
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            metadata = os.fstat(descriptor)
            identity = (metadata.st_dev, metadata.st_ino)
            output = os.fdopen(descriptor, "w", encoding="utf-8", newline="\n")
            descriptor = None
        except FileExistsError:
            raise ApplicationCliError("The output already exists. Choose a new output path; files are never overwritten.") from None
        except OSError:
            raise ApplicationCliError("The private output could not be created. Use an accessible existing destination directory.") from None
        try:
            yield output
            _flush_output(output)
            output.close()
            metadata = path.lstat()
            if (not stat.S_ISREG(metadata.st_mode)
                    or (metadata.st_dev, metadata.st_ino) != identity):
                raise ApplicationCliError("The private output path changed while the result was being saved.")
            completed = True
        except (OSError, UnicodeError):
            raise ApplicationCliError("The private output could not be saved.") from None
    finally:
        if output is not None:
            try:
                output.close()
            except OSError:
                pass
        if descriptor is not None:
            os.close(descriptor)
        if not completed and identity is not None:
            # Remove only the file this operation created, including a partial
            # receipt. A replacement made by another local process is retained.
            try:
                metadata = path.lstat()
                if (metadata.st_dev, metadata.st_ino) == identity:
                    path.unlink()
            except OSError:
                pass


def _write_json(output, value) -> None:
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n"
    except (ValueError, TypeError, RecursionError):
        raise ApplicationCliError("The application result could not be encoded.") from None
    output.write(encoded)


def _validated_input(args):
    raw = _read_csv(args.csv)
    digest = hashlib.sha256(raw).hexdigest()
    if args.command == "application-import":
        if (not _SHA256.fullmatch(args.expected_sha256)
                or type(args.expected_count) is not int or args.expected_count < 0
                or not _SHA256.fullmatch(args.expected_head)):
            raise ApplicationCliError("Use the CSV SHA-256 and complete nonnegative ledger checkpoint from a reviewed preview.")
        if digest != args.expected_sha256:
            raise ApplicationCliError("The CSV bytes differ from the reviewed digest. Preview this file again before importing.")
    items = parse_application_csv(args.app_id, raw)
    return items, {"sha256": digest, "bytes": len(raw), "rows": len(items)}


def _execute(args) -> None:
    if args.command == "application-template":
        template = csv_template(args.app_id)
        with _reserved_output(args.output) as output:
            output.write(template)
        print("Application CSV template written. Register explicit sources and policy before preview or import.")
        return

    items = metadata = None
    _protect_database_output(args.db, args.output)
    if args.command in {"application-preview", "application-import"}:
        items, metadata = _validated_input(args)
    store = _existing_store(args.db)
    committed = False
    try:
        # Reserve before the mutating call, so an existing output or inaccessible
        # destination cannot cause an import without its intended receipt path.
        with _reserved_output(args.output) as output:
            if args.command == "application-preview":
                result = store.preview_application_batch(args.app_id, items, "operator", evaluate)
                result["input"] = metadata
            elif args.command == "application-import":
                result = store.commit_application_batch(args.app_id, items, "operator", evaluate,
                    expected_count=args.expected_count, expected_head=args.expected_head)
                committed = True
                result["input"] = metadata
            elif args.command == "application-report":
                result = store.application_report(args.app_id, profile_id=args.profile_id,
                                                  start=args.start, end=args.end)
            else:
                raise ApplicationCliError("Select a supported application command.")
            _write_json(output, result)
    except ApplicationCliError:
        if committed:
            raise CommittedOutputError(
                "The import committed, but its receipt could not be saved. Preserve the database. "
                "Create a fresh preview, then retry the same CSV and request IDs with its new checkpoint "
                "and a new output path; retained requests are replayed without duplicate records.") from None
        raise
    if args.command == "application-preview":
        print("Application preview written. Retained evidence was not changed; review the private file before import.")
    elif args.command == "application-import":
        print("Application import committed and private receipt written.")
    else:
        print("Application report written from a verified snapshot of retained uploaded records.")


def run(args) -> int:
    try:
        _execute(args)
        return 0
    except CommittedOutputError as error:
        print(str(error), file=sys.stderr)
        return 3
    except (ApplicationCliError, ApplicationCsvError, StoreError) as error:
        row = getattr(error, "row", None)
        prefix = f"CSV row {row}: " if type(row) is int else ""
        print(prefix + str(error), file=sys.stderr)
        return 2
    except OSError:
        print("An application file operation failed; private paths and evidence are not printed.", file=sys.stderr)
        return 2
