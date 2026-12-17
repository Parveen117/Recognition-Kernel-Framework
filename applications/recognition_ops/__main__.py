"""Serve, operate, inspect and back up a Recognition Operations deployment."""

import argparse
import json
import os
from pathlib import Path
import secrets
import sys


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        # Argument values can contain private file paths or accidental secrets.
        raise ValueError("Invalid command arguments. Use --help or the command's --help for usage.")


def private_write(path: Path, content: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        output.write(content)


def main(argv=None) -> int:
    if sys.version_info[:2] != (3, 12):
        print("Recognition Operations requires Python 3.12.", file=sys.stderr)
        return 2
    parser = _ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Run the HTTP service with explicit environment configuration")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8080)
    initialize = commands.add_parser("init-secrets", help="Create private role credentials without printing them")
    initialize.add_argument("--directory", required=True, type=Path)
    verify = commands.add_parser("verify", help="Verify retained entities and their audit sequence")
    verify.add_argument("--db", required=True, type=Path)
    verify.add_argument("--expected-count", type=int)
    verify.add_argument("--expected-head")
    migrate = commands.add_parser("migrate", help="Explicitly back up and upgrade a supported older database")
    migrate.add_argument("--db", required=True, type=Path)
    migrate.add_argument("--backup", required=True, type=Path)
    migrate.add_argument("--expected-version", type=int, choices=[1, 2], default=1)
    migrate.add_argument("--expected-count", type=int)
    migrate.add_argument("--expected-head")
    pilot_report = commands.add_parser("pilot-report", help="Export a complete-cohort report from retained evidence")
    pilot_report.add_argument("--db", required=True, type=Path)
    pilot_report.add_argument("--pilot-id", required=True)
    pilot_report.add_argument("--output", required=True, type=Path)
    pilot_report.add_argument("--expected-count", type=int)
    pilot_report.add_argument("--expected-head")
    for command in ("backup", "export"):
        sub = commands.add_parser(command)
        sub.add_argument("--db", required=True, type=Path)
        sub.add_argument("--output", required=True, type=Path)
    from .application_cli import COMMANDS, add_commands, run as run_application
    add_commands(commands)
    from .learning_cli import COMMANDS as LEARNING_COMMANDS, add_commands as add_learning, run as run_learning
    add_learning(commands)
    from .quantum_learning import COMMANDS as QUANTUM_COMMANDS, add_commands as add_quantum, run as run_quantum
    add_quantum(commands)
    from .prospective_cli import COMMANDS as PROSPECTIVE_COMMANDS, add_commands as add_prospective, run as run_prospective
    add_prospective(commands)
    try:
        args = parser.parse_args(argv)
        if args.command in COMMANDS:
            return run_application(args)
        if args.command in LEARNING_COMMANDS:
            return run_learning(args)
        if args.command in QUANTUM_COMMANDS:
            return run_quantum(args)
        if args.command in PROSPECTIVE_COMMANDS:
            return run_prospective(args)
        if args.command == "init-secrets":
            directory = args.directory.resolve()
            directory.mkdir(parents=True, mode=0o700, exist_ok=True)
            if directory.stat().st_mode & 0o077:
                raise ValueError("Credential directory must have mode 0700 before initialization.")
            names = ["admin_token", "operator_token", "reader_token", "runtime.env"]
            if any((directory / name).exists() for name in names):
                raise ValueError("Credential files already exist; initialization never overwrites them.")
            values = {role: secrets.token_urlsafe(32) for role in ("admin", "operator", "reader")}
            for role, value in values.items():
                private_write(directory / (role + "_token"), value + "\n")
            private_write(directory / "runtime.env", "".join(f"RKF_{role.upper()}_TOKEN={value}\n" for role, value in values.items()))
            print(f"Created private credentials in {directory}. No credentials printed.")
            return 0
        if args.command == "serve":
            import uvicorn
            from .api import create_app
            # One process and a local database; expose TLS through the site's proxy.
            uvicorn.run(create_app(), host=args.host, port=args.port, workers=1,
                        proxy_headers=False, access_log=False, server_header=False,
                        limit_concurrency=64, timeout_keep_alive=5)
            return 0
        if not args.db.is_file():
            raise ValueError("Database does not exist; inspection will not create one.")
        from .store import Store
        if args.command == "migrate":
            result = Store.migrate(args.db, args.backup, expected_version=args.expected_version,
                                   expected_count=args.expected_count, expected_head=args.expected_head)
            print(json.dumps(result, ensure_ascii=False, allow_nan=False, sort_keys=True))
            return 0
        store = Store(args.db)
        if args.command == "verify":
            result = store.verify(expected_count=args.expected_count, expected_head=args.expected_head)
            print(json.dumps(result, ensure_ascii=False, allow_nan=False, sort_keys=True))
            return 0 if result["ok"] else 1
        result = store.verify()
        if not result["ok"]:
            raise ValueError("Integrity verification failed; preserve the database for investigation.")
        if not args.output.parent.is_dir():
            raise ValueError("Create a private destination directory before export or backup.")
        if args.command == "backup":
            metadata = store.backup(args.output)
            print(json.dumps(metadata, ensure_ascii=False, allow_nan=False, sort_keys=True))
        elif args.command == "export":
            private_write(args.output, json.dumps(store.export(), ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n")
            print(f"Exported retained evidence to {args.output}.")
        elif args.command == "pilot-report":
            private_write(args.output, json.dumps(store.pilot_report(args.pilot_id,
                                                 expected_count=args.expected_count, expected_head=args.expected_head), ensure_ascii=False,
                                                 allow_nan=False, sort_keys=True, indent=2) + "\n")
            print(f"Exported complete-cohort report to {args.output}.")
        return 0
    except (ValueError, OSError) as exc:
        # Configuration and store errors are safe messages. Never print environment.
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
