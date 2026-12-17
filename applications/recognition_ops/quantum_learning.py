"""Optional, source-pinned quantum-circuit learning comparison on supplied records.

This module never imports an unverified calculator into the service process.
Its small subprocess calls the existing exact classical simulator's trainer.
See QUANTUM_LEARNING.md for the application adapter and evidence boundary.
"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
import hashlib
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time


DATASET_SCHEMA = "recognition-quantum-learning-dataset-v1"
REPORT_SCHEMA = "recognition-quantum-learning-report-v1"
ENCODING = "linear-phase-0-32-half-even-v1"
BACKEND_COMMIT = "160a14b5647829d2b055bfc9e5ef6c56bd6a0d2f"
BACKEND_REPOSITORY = "https://github.com/Parveen117/quantum-classical-provisional"
LEGACY_VIEW = "point_only"
APPLICATIONS = frozenset({"grid.warning_outcome", "climate.storm_outcome", "disaster.flood_warning_outcome"})
COMMANDS = frozenset({"quantum-learning-example", "quantum-learning-run"})
SPLITS = ("initial_train", "later_train", "holdout")
MAX_BYTES = 128 * 1024
MAX_CIRCUITS = 2000
MAX_WORK = 6_000_000
WORKER_TIMEOUT = 120
SEED = 41
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}\Z")
_DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,8})?\Z")
_SHA = re.compile(r"[a-f0-9]{64}\Z")

# Git blob SHA-1s, including the blob header; these are not raw-file SHA-1s.
# All executable calculator imports used by fit/assess are covered. No source
# is downloaded, modified, redistributed, or accepted from a mutable ref.
SOURCE_PINS = {
    "__init__.py": "006ad4ba49283ab748bf1ae8144285b1354ceafd",
    "algebra.py": "820bd3ec28b505d02840ce81e2995e05c5ce6387",
    "calculator.py": "070d3ee7c6e5ac0839fb4c6ffc355ee33daa112a",
    "circuit.py": "9221b6703ab051814b566b7ab41914d98101a777",
    "compact.py": "364d7f8d925b660435cc753e8d93b6b738d9198b",
    "cyclotomic.py": "54523c306fb8d702fc38e4d38ca6a962882a1b88",
    "cyclotomic32.py": "bc7ddac6afc780d23f8073fcb69b4f250a3d8b70",
    "cyclotomic64.py": "ce90c2280426fd984a3c05c941b142558b2dd9ec",
    "cyclotomic_pow2.py": "245abc167fb5bf14b6a39a1cc8d3ff6df0325dd1",
    "exact.py": "7a935e63146c2e6e072a68092a2b9ba7c03046d9",
    "legacy_cyclotomic.py": "000fe2442b83f729a20b155317fb51b8514fe399",
    "phase_backend.py": "d24f49d4bc966babf703e7c869a6654afc6c290d",
    "self_learning.py": "623d5c8cbe3b234c06443b42d62aa733fd87b5d8",
    "state.py": "12862e2db99e719e243cb446e959f5df361bd017",
}


class QuantumLearningError(ValueError):
    """Fixed input diagnostic without supplied records or private file paths."""


class _BackendUnavailable(Exception):
    pass


def _canonical(value):
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError, RecursionError, UnicodeError):
        raise QuantumLearningError("Use a finite, UTF-8 JSON dataset.") from None


def _digest(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def _keys(value, expected):
    if type(value) is not dict or set(value) != set(expected):
        raise QuantumLearningError("Dataset objects must contain exactly the documented fields.")


def _text(value, maximum=240):
    if type(value) is not str or not 1 <= len(value) <= maximum or "\x00" in value:
        raise QuantumLearningError("Use nonempty bounded text metadata.")
    return value


def _identifier(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise QuantumLearningError("Use stable identifiers of 1 to 80 letters, digits or ._:- characters.")
    return value


def _number(value):
    if type(value) is not str or not _DECIMAL.fullmatch(value):
        raise QuantumLearningError("Feature values and bounds require bounded plain decimal strings.")
    try:
        return Decimal(value)
    except InvalidOperation:
        raise QuantumLearningError("Feature decimals are invalid.") from None


def _instant(value):
    if type(value) is not str or len(value) > 40:
        raise QuantumLearningError("Each time requires an ISO 8601 value with an explicit UTC offset.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise QuantumLearningError("Each time requires an ISO 8601 value with an explicit UTC offset.") from None


def _unique_json(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise QuantumLearningError("Duplicate JSON object fields are not accepted.")
        out[key] = value
    return out


def _load_json(raw):
    try:
        return json.loads(raw, object_pairs_hook=_unique_json,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise QuantumLearningError("Use valid finite JSON without repeated object fields.") from None


def validate_dataset(dataset):
    """Return an independent validated snapshot and its explicit phase encoding.

    Group IDs denote correlated episodes, not assets: different episodes may
    share an asset, but an episode must not cross a split. Availability times
    are supplied provenance assertions; this module cannot authenticate them.
    """
    raw = _canonical(dataset)
    if len(raw) > MAX_BYTES:
        raise QuantumLearningError("The learning dataset must not exceed 128 KiB.")
    data = _load_json(raw)
    _keys(data, ("schema", "application_id", "evidence_kind", "evaluation_at", "sources", "features", "splits"))
    if (data["schema"] != DATASET_SCHEMA or type(data["application_id"]) is not str
            or data["application_id"] not in APPLICATIONS):
        raise QuantumLearningError("Use the documented dataset schema and one supported binary-warning application.")
    if data["evidence_kind"] not in ("synthetic", "observational"):
        raise QuantumLearningError("Declare evidence_kind as synthetic or observational.")
    evaluation = _instant(data["evaluation_at"])
    sources = data["sources"]
    if type(sources) is not list or not 1 <= len(sources) <= 64:
        raise QuantumLearningError("Declare 1 to 64 evidence sources.")
    source_ids = set()
    for source in sources:
        _keys(source, ("id", "sha256", "description"))
        key = _identifier(source["id"])
        if key in source_ids:
            raise QuantumLearningError("Evidence source identifiers must be unique.")
        source_ids.add(key)
        if type(source["sha256"]) is not str or not _SHA.fullmatch(source["sha256"]):
            raise QuantumLearningError("Each evidence source requires a SHA-256 digest.")
        _text(source["description"])
    features = data["features"]
    if type(features) is not list or len(features) != 2:
        raise QuantumLearningError("This adapter requires exactly two declared input features.")
    bounds = []
    names = set()
    for feature in features:
        _keys(feature, ("name", "unit", "lower", "upper", "encoding", "provenance"))
        name = _identifier(feature["name"])
        if name in names:
            raise QuantumLearningError("Feature names must be distinct.")
        names.add(name)
        _text(feature["unit"], 32)
        _text(feature["provenance"], 400)
        low, high = _number(feature["lower"]), _number(feature["upper"])
        if high <= low or feature["encoding"] != ENCODING:
            raise QuantumLearningError("Use increasing feature bounds and the documented phase encoding.")
        bounds.append((low, high))
    _keys(data["splits"], SPLITS)
    ids, groups = set(), {}
    encoded, split_times = {}, {}
    for split in SPLITS:
        rows = data["splits"][split]
        if type(rows) is not list or not 4 <= len(rows) <= 16:
            raise QuantumLearningError("Each split requires 4 to 16 labelled rows.")
        encoded[split] = []
        split_times[split] = []
        labels = set()
        for row in rows:
            _keys(row, ("id", "group_id", "values", "feature_available_at", "predicted_at",
                        "window_end_at", "outcome_available_at", "outcome", "feature_source_ids", "outcome_source_id"))
            key, group = _identifier(row["id"]), _identifier(row["group_id"])
            if key in ids:
                raise QuantumLearningError("A row identifier must occur in exactly one split.")
            ids.add(key)
            if group in groups and groups[group] != split:
                raise QuantumLearningError("A correlated episode group must not cross data splits.")
            groups[group] = split
            if type(row["outcome"]) is not int or row["outcome"] not in (0, 1):
                raise QuantumLearningError("Outcomes require integer 0 or 1, not booleans.")
            labels.add(row["outcome"])
            references = row["feature_source_ids"]
            if (type(references) is not list or len(references) != 2
                    or any(type(ref) is not str or ref not in source_ids for ref in references)
                    or type(row["outcome_source_id"]) is not str or row["outcome_source_id"] not in source_ids):
                raise QuantumLearningError("Every feature and outcome must reference a declared evidence source.")
            available, predicted, ended, outcome = tuple(_instant(row[k]) for k in
                ("feature_available_at", "predicted_at", "window_end_at", "outcome_available_at"))
            if not available <= predicted < ended <= outcome <= evaluation:
                raise QuantumLearningError("Features must precede prediction; completed outcomes must follow their windows and precede evaluation.")
            split_times[split].append((predicted, outcome))
            if type(row["values"]) is not list or len(row["values"]) != 2:
                raise QuantumLearningError("Each record requires two decimal feature values.")
            phases = []
            for value, (low, high) in zip(row["values"], bounds):
                value = _number(value)
                if not low <= value <= high:
                    raise QuantumLearningError("Feature values outside declared bounds are rejected, not clipped.")
                with localcontext() as context:
                    context.prec = 64
                    phases.append(int(((value - low) * 32 / (high - low)).to_integral_value(rounding=ROUND_HALF_EVEN)))
            encoded[split].append({"id": key, "features": phases, "target": row["outcome"], "view": LEGACY_VIEW})
        if labels != {0, 1}:
            raise QuantumLearningError("Each small comparison split must contain both outcome classes.")
    for before, after in zip(SPLITS, SPLITS[1:]):
        if max(t[1] for t in split_times[before]) >= min(t[0] for t in split_times[after]):
            raise QuantumLearningError("All training outcomes must be available before the next split's first prediction.")
    return data, encoded


def _verified_backend(path):
    try:
        root = Path(path).resolve(strict=True)
        package = root / "native_relational_qc"
        if not root.is_dir() or package.is_symlink() or not package.is_dir():
            raise _BackendUnavailable("backend_missing")
        sources, hashes = {}, {}
        for filename, expected in SOURCE_PINS.items():
            source = package / filename
            descriptor = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
            with os.fdopen(descriptor, "rb") as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size > 2_000_000:
                    raise _BackendUnavailable("backend_source_mismatch")
                raw = stream.read(2_000_001)
            blob = b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
            if hashlib.sha1(blob).hexdigest() != expected:
                raise _BackendUnavailable("backend_source_mismatch")
            module = "native_relational_qc" + ("" if filename == "__init__.py" else "." + filename[:-3])
            sources[module] = (str(source), raw)
            hashes["native_relational_qc/" + filename] = hashlib.sha256(raw).hexdigest()
        return sources, hashes
    except (OSError, TypeError, ValueError, RuntimeError):
        raise _BackendUnavailable("backend_missing_or_unreadable") from None


class _PinnedImports(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Execute only verified byte snapshots; ignore checkout paths and pyc files."""

    def __init__(self, sources):
        self.sources = sources

    def find_spec(self, fullname, path=None, target=None):
        if fullname == "native_relational_qc" or fullname.startswith("native_relational_qc."):
            if fullname not in self.sources:
                raise ImportError("Calculator requested an unpinned module")
            origin = self.sources[fullname][0]
            return importlib.util.spec_from_loader(fullname, self, origin=origin,
                                                   is_package=fullname == "native_relational_qc")
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        origin, raw = self.sources[module.__name__]
        module.__file__ = origin
        exec(compile(raw, origin, "exec", dont_inherit=True), module.__dict__)


def _baseline(training, testing):
    counts = defaultdict(lambda: [0, 0])
    for row in training:
        counts[tuple(row["features"])][row["target"]] += 1
    prior = Fraction(sum(row["target"] for row in training) + 1, len(training) + 2)
    predictions, loss, correct = [], Fraction(), 0
    for row in testing:
        key = tuple(row["features"])
        n0, n1 = counts.get(key, (0, 0))
        probability = Fraction(n1 + 1, n0 + n1 + 2) if n0 + n1 else prior
        predicted = int(probability > Fraction(1, 2))
        correct += predicted == row["target"]
        loss += (probability - row["target"]) ** 2
        predictions.append({"id": row["id"], "probability_one": str(probability), "predicted": predicted})
    return {"kind": "laplace_conditional_frequency_same_encoded_features", "training_examples": len(training),
            "training_ids": [row["id"] for row in training], "examples": len(testing), "correct": correct,
            "accuracy": str(Fraction(correct, len(testing))), "brier_loss": str(loss / len(testing)),
            "unseen_feature_fallback": str(prior), "predictions": predictions,
            "training_sha256": _digest(training), "holdout_sha256": _digest(testing)}


def _unavailable(reason, data):
    return {"schema": REPORT_SCHEMA, "status": "unavailable", "reason_code": reason,
            "dataset_sha256": _digest(data), "holdout_sha256": _digest(data["splits"]["holdout"]),
            "backend_repository": BACKEND_REPOSITORY, "backend_commit": BACKEND_COMMIT,
            "hardware_jobs": 0, "quantum_advantage_established": False, "learning_speedup_established": False}


def _execute_worker(path, data, encoded, steps):
    sources, hashes = _verified_backend(path)
    finder = _PinnedImports(sources)
    sys.meta_path.insert(0, finder)
    import numpy as np
    version = tuple(int(piece) for piece in np.__version__.split(".")[:2])
    if not (1, 26) <= version < (3, 0):
        raise _BackendUnavailable("numpy_version_unsupported")
    from native_relational_qc.self_learning import Example, Evaluator, fit, load_packet, assess, FIELD
    from native_relational_qc.compact import ResourceLimit

    def examples(split):
        return tuple(Example(row["id"], tuple(row["features"]), row["target"], LEGACY_VIEW) for row in encoded[split])

    def train(split, initial=None):
        start = time.perf_counter()
        result = fit(examples(split), view=LEGACY_VIEW,
                     evaluator=Evaluator(max_circuits=MAX_CIRCUITS, max_work=MAX_WORK, compiler="fused"),
                     seeds=(SEED,), sweeps=steps, initial_parameters=initial)
        result["fit_wall_seconds"] = time.perf_counter() - start
        return result

    snapshot = _digest(data)
    holdout_hash = _digest(data["splits"]["holdout"])
    try:
        initial = train("initial_train")
        cold = train("later_train")
        warm = train("later_train", load_packet(initial["model"]))
        frozen_models = {name: _digest(value["model"]) for name, value in
                         (("initial_frozen", initial), ("cold", cold), ("warm", warm))}
        scores = {}
        # Both later-batch fits have finished before a holdout Example is built.
        holdout = examples("holdout")
        for name, fitted in (("initial_frozen", initial), ("cold", cold), ("warm", warm)):
            evaluator = Evaluator(max_circuits=MAX_CIRCUITS, max_work=MAX_WORK, compiler="fused")
            scores[name] = assess(fitted["model"], holdout, evaluator=evaluator)
            scores[name]["resources"] = dict(evaluator.stats)
            if _digest(fitted["model"]) != frozen_models[name]:
                raise ArithmeticError("Frozen model changed during holdout assessment")
        delta = FIELD.from_dict(scores["warm"]["brier_loss"]["exact"]) - FIELD.from_dict(scores["cold"]["brier_loss"]["exact"])
        sign = delta.real_sign()
    except ResourceLimit:
        return _unavailable("calculator_resource_limit", data)
    if _digest(data) != snapshot or _digest(data["splits"]["holdout"]) != holdout_hash:
        raise ArithmeticError("Input changed during comparison")
    return {
        "schema": REPORT_SCHEMA, "status": "completed", "evidence_kind": data["evidence_kind"],
        "application_id": data["application_id"], "evaluation_at": data["evaluation_at"],
        "execution": "EXACT_CLASSICAL_QUANTUM_CIRCUIT_SIMULATION",
        "dataset_sha256": snapshot, "holdout_sha256": holdout_hash,
        "encoded_split_sha256": {key: _digest(rows) for key, rows in encoded.items()},
        "sources": data["sources"], "feature_contract": data["features"],
        "encoding": {"phase_unit": "pi/32", "phase_range": [0, 32], "rounding": "half_even",
                     "clipping": False, "legacy_trainer_view": LEGACY_VIEW,
                     "native_emk_feature_claim": False},
        "backend": {"repository": BACKEND_REPOSITORY, "commit": BACKEND_COMMIT,
                    "source_sha256": hashes, "python": sys.version.split()[0], "numpy": np.__version__},
        "protocol": {"steps": steps, "restart_seeds": [SEED], "compiler": "fused",
                     "max_circuits_per_fit": MAX_CIRCUITS, "max_work_per_fit": MAX_WORK,
                     "warm_start": "initial batch model applied to the same later training batch as cold",
                     "selection": "training loss only; heldout data never selects model or settings",
                     "split_groups_disjoint": True, "outcomes_available_before_next_split": True,
                     "frozen_model_sha256_before_holdout": frozen_models,
                     "source_authenticity_verified": False},
        "training": {"initial": initial, "cold": cold, "warm": warm}, "holdout": scores,
        "classical_baselines": {
            "later_only": _baseline(encoded["later_train"], encoded["holdout"]),
            "initial_and_later": _baseline(encoded["initial_train"] + encoded["later_train"], encoded["holdout"]),
        },
        "comparison": {"warm_minus_cold_holdout_brier": delta.display(10),
                       "warm_holdout_result": {-1: "lower_loss", 0: "equal_loss", 1: "higher_loss"}[sign],
                       "warm_minus_cold_training_circuits": warm["resources"]["circuit_executions"] - cold["resources"]["circuit_executions"],
                       "initial_training_cost_is_additional": True},
        "hardware_jobs": 0, "quantum_advantage_established": False,
        "learning_speedup_established": False, "field_performance_established": False,
    }


def run_experiment(backend_path, dataset_dict, *, steps=1):
    """Compare real calculator calls in an isolated worker; never change a ledger."""
    if sys.version_info[:2] != (3, 12):
        raise QuantumLearningError("This adapter requires Python 3.12.")
    if type(steps) is not int or not 1 <= steps <= 2:
        raise QuantumLearningError("Use one or two explicitly bounded training sweeps.")
    data, _ = validate_dataset(dataset_dict)
    if not isinstance(backend_path, (str, Path)):
        return _unavailable("backend_missing_or_unreadable", data)
    try:
        _verified_backend(backend_path)
    except _BackendUnavailable as exc:
        return _unavailable(str(exc), data)
    request = {"backend": str(Path(backend_path).resolve()), "dataset": data, "steps": steps}
    try:
        with tempfile.TemporaryDirectory(prefix="recognition-quantum-worker-") as directory:
            completed = subprocess.run(
                [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--worker"],
                input=_canonical(request), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                cwd=directory, timeout=WORKER_TIMEOUT, check=False,
                env={**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"},
            )
    except subprocess.TimeoutExpired:
        return _unavailable("calculator_wall_time_limit", data)
    except OSError:
        return _unavailable("calculator_worker_unavailable", data)
    if completed.returncode != 0 or len(completed.stdout) > 2_000_000:
        return _unavailable("calculator_worker_failed", data)
    try:
        report = _load_json(completed.stdout)
        if (type(report) is not dict or report.get("schema") != REPORT_SCHEMA
                or report.get("status") not in ("completed", "unavailable")
                or report.get("dataset_sha256") != _digest(data)
                or report.get("holdout_sha256") != _digest(data["splits"]["holdout"])):
            raise ValueError
    except (ValueError, TypeError):
        return _unavailable("calculator_worker_invalid_result", data)
    return report


def synthetic_example():
    """Small repeated XOR table with later IDs, groups and availability times.

    Heldout records are later instances of known feature patterns. This is a
    wiring/calibration example, not unseen-pattern or real-world evidence.
    """
    data = {"schema": DATASET_SCHEMA, "application_id": "grid.warning_outcome",
            "evidence_kind": "synthetic", "evaluation_at": "2026-12-14T00:00:00Z", "sources": [],
            "features": [{"name": name, "unit": "dimensionless flag", "lower": "0", "upper": "1",
                          "encoding": ENCODING,
                          "provenance": "Synthetic 0/1 input; fixed [0,1] bounds map flags to half-turn phase steps 0/32. No field sensor or forecast."}
                         for name in ("warning_flag", "historical_marker")], "splits": {}}
    for day, split in enumerate(SPLITS, 10):
        rows = []
        for index, (left, right) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
            prediction = datetime(2026, 12, day, 6 + index, tzinfo=timezone.utc)
            stamp = lambda value: value.isoformat().replace("+00:00", "Z")
            rows.append({"id": f"{split}-{index}", "group_id": f"episode-{split}-{index}",
                         "values": [str(left), str(right)],
                         "feature_available_at": stamp(prediction - timedelta(minutes=5)),
                         "predicted_at": stamp(prediction), "window_end_at": stamp(prediction + timedelta(minutes=30)),
                         "outcome_available_at": stamp(prediction + timedelta(minutes=35)),
                         "outcome": left ^ right, "feature_source_ids": [f"{split}-features"] * 2,
                         "outcome_source_id": f"{split}-outcomes"})
        data["splits"][split] = rows
        for kind in ("features", "outcomes"):
            payload = [{"id": row["id"], kind: row["values"] if kind == "features" else row["outcome"]} for row in rows]
            data["sources"].append({"id": f"{split}-{kind}", "sha256": _digest(payload),
                                    "description": f"Synthetic {split} {kind}; XOR wiring control, no measured field data."})
    return data


def add_commands(commands):
    example = commands.add_parser("quantum-learning-example", help="Write a private synthetic calculator comparison dataset")
    example.add_argument("--output", required=True, type=Path)
    command = commands.add_parser("quantum-learning-run", help="Compare pinned calculator cold/warm learning on a private dataset")
    command.add_argument("--backend", required=True, type=Path)
    command.add_argument("--dataset", required=True, type=Path)
    command.add_argument("--output", required=True, type=Path)
    command.add_argument("--steps", type=int, choices=[1, 2], default=1)


def run(args):
    from .application_cli import ApplicationCliError, _read_csv, _reserved_output, _write_json
    try:
        if args.command == "quantum-learning-example":
            with _reserved_output(args.output) as output:
                _write_json(output, synthetic_example())
            print("Private synthetic quantum-learning example written. No field observations are included.")
            return 0
        if args.command != "quantum-learning-run":
            raise QuantumLearningError("Unknown quantum-learning command.")
        raw = _read_csv(args.dataset)
        if len(raw) > MAX_BYTES:
            raise QuantumLearningError("The learning dataset must not exceed 128 KiB.")
        data = _load_json(raw)
        validate_dataset(data)
        with _reserved_output(args.output) as output:
            result = run_experiment(args.backend, data, steps=args.steps)
            _write_json(output, result)
        print("Private quantum-learning report written; status=" + result["status"] + ".")
        return 0 if result["status"] == "completed" else 2
    except (QuantumLearningError, ApplicationCliError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


def _worker_main():
    request = _load_json(sys.stdin.buffer.read(MAX_BYTES + 8192))
    _keys(request, ("backend", "dataset", "steps"))
    if type(request["steps"]) is not int or not 1 <= request["steps"] <= 2:
        raise QuantumLearningError("Use one or two explicitly bounded training sweeps.")
    data, encoded = validate_dataset(request["dataset"])
    try:
        result = _execute_worker(request["backend"], data, encoded, request["steps"])
    except _BackendUnavailable as exc:
        result = _unavailable(str(exc), data)
    except ImportError:
        result = _unavailable("calculator_dependency_unavailable", data)
    sys.stdout.buffer.write(_canonical(result))


if __name__ == "__main__" and sys.argv[1:] == ["--worker"]:
    _worker_main()
