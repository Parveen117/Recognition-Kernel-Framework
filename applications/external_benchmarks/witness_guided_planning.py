"""Exact finite recognition-completion planner; standard library, Python 3.12."""
from functools import cache, reduce
from itertools import combinations, product
from operator import and_
from pathlib import Path
import argparse
import hashlib
import json
import random

SOURCE = "5d6a503e6815ee1b99a66d8bd69f75dcf79fa47f"
SEED = 20261222

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)

def make_case(name, readings, targets, costs, observed=None):
    return dict(name=name, readings=readings, targets=targets, costs=costs,
                observed=observed or {})

def solve(case, guided):
    rows, targets, costs = case["readings"], case["targets"], case["costs"]
    probes = sorted(costs)
    if not rows or len(rows) != len(targets) or not probes or any(
        type(costs[p]) is not int or costs[p] <= 0 for p in probes
    ) or any(set(row) != set(probes) for row in rows):
        raise ValueError("Malformed declared finite carrier")
    if not set(case["observed"]) <= set(probes):
        raise ValueError("Unknown observed probe")
    initial = tuple(i for i, row in enumerate(rows)
                    if all(row[p] == v for p, v in case["observed"].items()))
    stats = dict(states=0, probe_partitions=0, splitting_alternatives=0,
                 partition_readings=0, witness_pair_checks=0,
                 separator_reading_comparisons=0, forced_states=0)
    # Identical whole signatures with opposite targets are irreducible.
    # Same preflight in both solvers, excluded from differential work counts.
    signatures = {}
    for i in initial:
        sig = tuple(rows[i][p] for p in probes)
        if sig in signatures and signatures[sig] != targets[i]:
            return dict(status="irreducible", cost=None, tree=None, stats=stats,
                        root_forced=[], root_witnesses={})
        signatures[sig] = targets[i]
    if not initial:
        return dict(status="inconsistent", cost=None, tree=None, stats=stats,
                    root_forced=[], root_witnesses={})
    pairs = {}
    if guided:
        for i, j in combinations(initial, 2):
            if targets[i] != targets[j]:
                mask = 0
                for k, p in enumerate(probes):
                    stats["separator_reading_comparisons"] += 1
                    if rows[i][p] != rows[j][p]:
                        mask |= 1 << k
                pairs[i, j] = mask
    root_forced, root_witnesses = [], {}

    @cache
    def opt(ids):
        stats["states"] += 1
        if all(targets[i] == targets[ids[0]] for i in ids):
            return 0, {"target": targets[ids[0]]}
        choices = probes
        if guided:
            obligations = {i: 0 for i in ids}
            witnesses = {i: {} for i in ids}
            for i, j in combinations(ids, 2):
                if targets[i] == targets[j]:
                    continue
                stats["witness_pair_checks"] += 1
                mask = pairs[i, j]
                if mask and mask & (mask - 1) == 0:
                    obligations[i] |= mask
                    obligations[j] |= mask
                    p = probes[mask.bit_length() - 1]
                    witnesses[i][p] = j
                    witnesses[j][p] = i
            common = reduce(and_, obligations.values())
            forced = [p for k, p in enumerate(probes) if common & (1 << k)]
            if forced:
                stats["forced_states"] += 1
                choices = [min(forced, key=lambda p: (costs[p], p))]
                if ids == initial:
                    root_forced.extend(forced)
                    root_witnesses.update({p: {str(i): witnesses[i][p] for i in ids}
                                           for p in forced})
        best = None
        for p in choices:
            stats["probe_partitions"] += 1
            stats["partition_readings"] += len(ids)
            groups = {}
            for i in ids:
                groups.setdefault(rows[i][p], []).append(i)
            if len(groups) < 2:
                continue
            stats["splitting_alternatives"] += 1
            branches = {v: opt(tuple(group))
                        for v, group in sorted(groups.items())}
            value = costs[p] + max(x[0] for x in branches.values())
            tree = {"probe": p, "branches": {v: x[1] for v, x in branches.items()}}
            if best is None or value < best[0]:
                best = value, tree
        if best is None:
            raise AssertionError("Preflight guaranteed a separating plan")
        return best

    cost, tree = opt(initial)
    # Independently replay all compatible worlds, check exact worst-path cost.
    spent = []
    for i in initial:
        node, used, total = tree, set(case["observed"]), 0
        while "probe" in node:
            p = node["probe"]
            if p in used:
                raise AssertionError("Repeated observation")
            used.add(p)
            total += costs[p]
            node = node["branches"][rows[i][p]]
        if node != {"target": targets[i]}:
            raise AssertionError("Incorrect terminal target")
        spent.append(total)
    if max(spent) != cost:
        raise AssertionError("Policy cost mismatch")
    return dict(status="resolved" if cost == 0 else "planned", cost=cost,
                tree=tree, stats=stats, root_forced=root_forced,
                root_witnesses=root_witnesses)

def parity(n):
    probes = [f"b{i}" for i in range(n)]
    rows = [dict(zip(probes, map(str, bits))) for bits in product((0, 1), repeat=n)]
    return make_case(f"parity-{n}", rows,
                     [str(sum(int(r[p]) for p in probes) % 2) for r in rows],
                     {p: 1 + i % 3 for i, p in enumerate(probes)})

def cases():
    fixed = [parity(n) for n in (4, 6, 7)]
    fixed.extend([
        make_case("conditional-route",
                  [{"a":"0","b":"0","c":"0"}, {"a":"0","b":"1","c":"0"},
                   {"a":"1","b":"0","c":"0"}, {"a":"1","b":"0","c":"1"}],
                  ["0","1","0","1"], {"a":1,"b":2,"c":2}),
        make_case("redundant-separators",
                  [{"a":"0","b":"0"},{"a":"1","b":"1"}],
                  ["0","1"], {"a":2,"b":1}),
        make_case("complementary-readout",
                  [{"X":"+","Z":"0"},{"X":"-","Z":"0"}],
                  ["plus","minus"], {"X":2,"Z":1}),
        make_case("irreducible",
                  [{"a":"0"},{"a":"0"}], ["0","1"], {"a":1}),
        make_case("inconsistent",
                  [{"a":"0"},{"a":"1"}], ["0","1"], {"a":1}, {"a":"2"}),
        make_case("already-resolved",
                  [{"a":"0"},{"a":"1"}], ["0","1"], {"a":1}, {"a":"1"}),
    ])
    rng = random.Random(SEED)
    generated = []
    for i in range(128):
        n, m = rng.randint(3, 8), rng.randint(2, 5)
        names = [f"p{k}" for k in range(m)]
        rows = [{p: str(rng.randrange(2)) for p in names} for _ in range(n)]
        targets = [str(rng.randrange(2)) for _ in rows]
        costs = {p: rng.randint(1, 5) for p in names}
        observed = {names[-1]: str(rng.randrange(2))} if i % 3 == 0 else {}
        generated.append(make_case(f"seeded-{i:03}", rows, targets, costs, observed))
    return fixed, generated

def measure(case):
    baseline, guided = solve(case, False), solve(case, True)
    if (baseline["status"], baseline["cost"]) != (guided["status"], guided["cost"]):
        raise AssertionError(f"Unmatched exact optimum: {case['name']}")
    return dict(name=case["name"], world_count=len(case["readings"]),
                input_sha256=hashlib.sha256(canonical(case).encode()).hexdigest(),
                status=guided["status"], optimal_cost=guided["cost"],
                baseline_first=(baseline["tree"] or {}).get("probe"),
                guided_first=(guided["tree"] or {}).get("probe"),
                root_forced=guided["root_forced"],
                baseline=baseline["stats"], guided=guided["stats"])

def build_certificate():
    fixed, generated = cases()
    fixtures = [measure(c) for c in fixed]
    holdout = [measure(c) for c in generated]
    # Explicit controls and stress case expectations, not just score matching.
    by_name = {r["name"]: r for r in fixtures}
    assert by_name["irreducible"]["status"] == "irreducible"
    assert by_name["inconsistent"]["status"] == "inconsistent"
    assert by_name["already-resolved"]["optimal_cost"] == 0
    assert by_name["redundant-separators"]["root_forced"] == []
    assert by_name["complementary-readout"]["root_forced"] == ["X"]
    assert by_name["conditional-route"]["root_forced"] == []
    assert len(by_name["parity-7"]["root_forced"]) == 7
    metrics = ("states", "probe_partitions", "splitting_alternatives", "partition_readings",
               "witness_pair_checks", "separator_reading_comparisons", "forced_states")
    totals = {s: {m: sum(row[s][m] for row in holdout) for m in metrics}
              for s in ("baseline", "guided")}
    counts = {status: sum(r["status"] == status for r in holdout)
              for status in ("planned", "resolved", "irreducible", "inconsistent")}
    return dict(schema="witness-guided-planning/v1", source_commit=SOURCE,
                script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                seed=SEED, fixed=fixtures, generated=holdout, generated_totals=totals,
                generated_status_counts=counts, matched_cases=len(fixtures)+len(holdout),
                scope="Finite deterministic synthetic carriers; no field, energy or hardware claims")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", type=Path)
    group.add_argument("--verify", type=Path)
    args = parser.parse_args()
    cert = build_certificate()
    serial = json.dumps(cert, indent=2, sort_keys=True) + "\n"
    if args.write:
        args.write.write_text(serial, encoding="utf-8")
    elif args.verify.read_text(encoding="utf-8") != serial:
        raise SystemExit("FAIL: certificate differs from independent exact replay")
    print(f"PASS: {cert['matched_cases']} exact matched cases; all feasible policy paths replayed")
    for row in cert["fixed"]:
        print(row["name"], row["status"], row["optimal_cost"],
              row["baseline"]["splitting_alternatives"], row["guided"]["splitting_alternatives"],
              row["baseline"]["states"], row["guided"]["states"])
    print("Generated totals:", canonical(cert["generated_totals"]))
    print("Generated status:", canonical(cert["generated_status_counts"]))

if __name__ == "__main__":
    main()
