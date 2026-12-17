"""Private local commands for forecasts registered before their outcomes.

The local operator uses filesystem authority. Mutations keep an explicit request
identity so a lost output receipt can be recovered without creating another
forecast or outcome. Forecast/model review guards belong in the input JSON.
"""

import json
import os
from pathlib import Path
import sqlite3
import stat
import sys

from .application_cli import (
    ApplicationCliError, CommittedOutputError, _existing_store,
    _protect_database_output, _reserved_output, _write_json,
)
from .store import StoreError


MAX_INPUT_BYTES = 64 * 1024
COMMANDS = frozenset({
    "prospective-preview", "prospective-register", "prospective-outcome",
    "prospective-report", "prospective-demo",
})


def add_commands(commands) -> None:
    demonstration = commands.add_parser(
        "prospective-demo", help="Run an explicitly synthetic registered-before-outcome demonstration")
    demonstration.add_argument("--output", required=True, type=Path)
    for name, help_text in (
        ("prospective-preview", "Review a future forecast against the current prospective model"),
        ("prospective-register", "Retain a reviewed forecast before its target or observation window"),
        ("prospective-outcome", "Retain a completed outcome for one registered forecast"),
        ("prospective-report", "Export locked forecast scores, including pending and overdue outcomes"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--db", required=True, type=Path)
        command.add_argument("--output", required=True, type=Path)
        if name == "prospective-outcome":
            command.add_argument("--prediction-id", required=True)
        else:
            command.add_argument("--app-id", required=True)
        if name != "prospective-report":
            command.add_argument("--input", required=True, type=Path,
                                 help="Private JSON object; decimal quantities must be strings")
        if name in {"prospective-register", "prospective-outcome"}:
            command.add_argument("--request-id", required=True,
                                 help="Retain this identity and the exact input when retrying")
        if name == "prospective-report":
            command.add_argument("--profile-id")
            command.add_argument("--data-mode", choices=("synthetic", "field"))


def _read_json(path: Path) -> dict:
    """Read a bounded regular UTF-8 file and reject ambiguous JSON values."""
    descriptor = None
    try:
        if path.is_symlink():
            raise ApplicationCliError("Use a regular JSON file, not a symbolic link or pipe.")
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ApplicationCliError("Use a regular JSON file, not a symbolic link or pipe.")
        if metadata.st_size > MAX_INPUT_BYTES:
            raise ApplicationCliError("Prospective input must not exceed 64 KiB.")
        with os.fdopen(descriptor, "rb") as source:
            descriptor = None
            raw = source.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            raise ApplicationCliError("Prospective input must not exceed 64 KiB.")
    except OSError:
        raise ApplicationCliError("The JSON input could not be read. Use an accessible regular file.") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError
            result[key] = value
        return result

    def forbidden(_value):
        raise ValueError

    def integer(value):
        if len(value.lstrip("-")) > 100:
            raise ValueError
        return int(value)

    try:
        payload = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                             parse_constant=forbidden, parse_float=forbidden,
                             parse_int=integer)
        if not isinstance(payload, dict):
            raise ValueError
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise ApplicationCliError(
            "Use one UTF-8 JSON object with unique keys, integer counts and decimal quantities as strings.") from None
    return payload


def _execute(args) -> None:
    if args.command not in COMMANDS:
        raise ApplicationCliError("Select a supported prospective command.")
    if args.command == "prospective-demo":
        from .prospective_demo import demo_report
        with _reserved_output(args.output) as output:
            _write_json(output, demo_report())
        print("Private prospective demonstration written using synthetic outcomes and an injected clock. Field validation remains open.")
        return
    _protect_database_output(args.db, args.output)
    payload = _read_json(args.input) if args.command != "prospective-report" else None
    store = _existing_store(args.db)
    retained = False
    try:
        # Reserve the private receipt path before any mutation. Registration and
        # completion verify retry identities inside their database transaction.
        with _reserved_output(args.output) as output:
            if args.command == "prospective-preview":
                result = store.prospective_preview(args.app_id, payload)
            elif args.command == "prospective-register":
                result = store.register_prediction(args.app_id, payload, args.request_id, "operator")
                retained = True
            elif args.command == "prospective-outcome":
                result = store.complete_prediction(args.prediction_id, payload, args.request_id, "operator")
                retained = True
            else:
                result = store.prospective_report(args.app_id, profile_id=args.profile_id,
                                                  data_mode=args.data_mode)
            _write_json(output, result)
    except ApplicationCliError:
        if retained:
            raise CommittedOutputError(
                "The operation is retained, but its receipt could not be saved. Preserve the database and "
                "retry the same command, exact input and request ID with a new output path. "
                "The retained request will be recovered without another forecast or outcome.") from None
        raise
    if args.command in {"prospective-register", "prospective-outcome"}:
        print("Prospective operation retained and private receipt written. Keep the receipt and request identity.")
    elif args.command == "prospective-preview":
        print("Private prospective preview written. Review its proposal, model state and ledger checkpoint before registration.")
    else:
        print("Private prospective report written. Pending and overdue outcomes remain unscored.")


def run(args) -> int:
    try:
        _execute(args)
        return 0
    except CommittedOutputError as error:
        print(str(error), file=sys.stderr)
        return 3
    except (ApplicationCliError, StoreError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except (OSError, sqlite3.Error):
        print("A prospective file or database operation failed; private paths and evidence are not printed.",
              file=sys.stderr)
        return 2
