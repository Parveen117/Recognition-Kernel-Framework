"""Private local reports and estimates from retained application outcomes."""

from pathlib import Path
import sqlite3
import sys

from .application_cli import (
    ApplicationCliError, _existing_store, _protect_database_output,
    _reserved_output, _write_json,
)
from .store import StoreError


COMMANDS = frozenset({"learning-catalog", "learning-demo", "learning-report", "learning-preview"})


def add_commands(commands) -> None:
    for name, help_text in (
        ("learning-catalog", "Export learning eligibility for all thirty application contracts"),
        ("learning-demo", "Run labelled synthetic learning and adverse controls"),
        ("learning-report", "Compare historical baseline and adaptive forecasts without future outcomes"),
        ("learning-preview", "Preview one new input against a reviewed learning snapshot"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--output", required=True, type=Path)
        if name in {"learning-report", "learning-preview"}:
            command.add_argument("--db", required=True, type=Path)
            command.add_argument("--app-id", required=True)
            command.add_argument("--learning-rate", default="0.2")
            command.add_argument("--min-history", type=int, default=5)
        if name == "learning-report":
            command.add_argument("--profile-id")
        if name == "learning-preview":
            command.add_argument("--group-id", required=True)
            command.add_argument("--baseline", required=True,
                                 help="Exact decimal forecast, or true/false for a warning")
            command.add_argument("--expected-count", required=True, type=int)
            command.add_argument("--expected-head", required=True)
            command.add_argument("--expected-state-digest", required=True)


def _execute(args) -> None:
    from .learning import learning_catalog
    if args.command == "learning-catalog":
        with _reserved_output(args.output) as output:
            _write_json(output, {"report_version": "recognition-learning-1", "applications": learning_catalog()})
        print("Learning eligibility catalog written to the private output.")
        return
    if args.command == "learning-demo":
        from .learning_demo import demo_report
        with _reserved_output(args.output) as output:
            _write_json(output, demo_report())
        print("Synthetic learning demonstration written. These controls do not establish field accuracy.")
        return
    if args.command not in {"learning-report", "learning-preview"}:
        raise ApplicationCliError("Select a supported learning command.")
    _protect_database_output(args.db, args.output)
    store = _existing_store(args.db)
    with _reserved_output(args.output) as output:
        if args.command == "learning-report":
            result = store.learning_report(args.app_id, profile_id=args.profile_id,
                                           learning_rate=args.learning_rate, min_history=args.min_history)
        else:
            descriptor = next((entry for entry in learning_catalog() if entry["id"] == args.app_id), None)
            baseline = args.baseline
            if descriptor and descriptor["kind"] == "binary_outcome":
                if baseline not in {"true", "false"}:
                    raise ApplicationCliError("Use true or false as the source warning for this application.")
                baseline = baseline == "true"
            result = store.learning_preview(args.app_id, group_id=args.group_id, baseline=baseline,
                expected_count=args.expected_count, expected_head=args.expected_head,
                expected_state_digest=args.expected_state_digest,
                learning_rate=args.learning_rate, min_history=args.min_history)
        _write_json(output, result)
    print("Learning result written from retained evidence. The operation did not change the workspace.")


def run(args) -> int:
    try:
        _execute(args)
        return 0
    except (ApplicationCliError, StoreError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except sqlite3.Error:
        print("The evidence database is unavailable. No learning result was saved.", file=sys.stderr)
        return 2
