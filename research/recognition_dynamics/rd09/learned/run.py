#!/usr/bin/env python3
"""Exact finite law calibration and held-target trials; Python 3.12."""
import argparse
import hashlib
import itertools as it
import json
import sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

assert sys.version_info[:2] == (3, 12)
HERE = Path(__file__).resolve().parent
G = (-2, -1, 1, 2)
H = (-2, -1, 0, 1, 2)
W = (-2, -1, 1, 2)
X = tuple(it.product(G, H, W))
ALL = (1 << len(X)) - 1
NEG = sum(1 << i for i, (_, _, w) in enumerate(X) if w < 0)
POS = ALL ^ NEG
ROWS = ((1, 0), (0, 1), (1, 1), (1, -1))
NAMES = ("g", "h", "g+h", "g-h")
CENTERS = tuple(
    tuple(a * g + b * h for g, h, _ in X) for a, b in ROWS
) + (tuple(g * w + h for g, h, w in X),)
TARGET_READ = 4
ETA = F(1, 5)
WIDE = F(3, 5)


def inds(mask):
    while mask:
        bit = mask & -mask
        i = bit.bit_length() - 1
        yield i
        mask ^= bit


def label(mask):
    if not mask:
        return 0
    if not mask & NEG:
        return 1
    if not mask & POS:
        return -1
    return 0


@lru_cache(None)
def response(mask, q, y, eta):
    return sum(1 << i for i in inds(mask) if abs(y - CENTERS[q][i]) <= eta)


@lru_cache(None)
def branches(mask, q, eta):
    if not mask:
        return ()
    ends = sorted({CENTERS[q][i] + a * eta for i in inds(mask) for a in (-1, 1)})
    ys = set(ends) | {(a + b) / 2 for a, b in zip(ends, ends[1:])}
    replies = tuple(sorted({response(mask, q, y, eta) for y in ys} - {0}))
    covered = 0
    for r in replies:
        assert r & mask == r
        covered |= r
    assert covered == mask
    return replies


def pairs(mask):
    return (mask & NEG).bit_count() * (mask & POS).bit_count()


@lru_cache(None)
def guarantee(mask, bank, eta):
    # All possible replies for the same persistent world must lead to recognition.
    if label(mask):
        return mask
    if not bank or not mask:
        return 0
    fail = 0
    for r in branches(mask, bank[0], eta):
        fail |= r & ~guarantee(r, bank[1:], eta)
    return mask & ~fail


@lru_cache(None)
def choose(mask, eta, greedy=False):
    if not mask or label(mask):
        return None
    maxpairs = [max(pairs(r) for r in branches(mask, q, eta)) for q in range(4)]
    if greedy:
        return min(range(4), key=lambda q: (maxpairs[q], q))
    coverage = [guarantee(mask, (q,), eta).bit_count() for q in range(4)]
    return min(range(4), key=lambda q: (-coverage[q], maxpairs[q], q))


def global_guarantee(eta, bank=None, greedy=False):
    fail = 0
    for mask in branches(ALL, TARGET_READ, eta):
        if bank is None:
            q = choose(mask, eta, greedy)
            b = () if q is None else (q,)
        else:
            b = bank
        fail |= mask & ~guarantee(mask, b, eta)
    return ALL & ~fail


def exact_design(eta):
    singles = {(q,): global_guarantee(eta, (q,)).bit_count() for q in range(4)}
    doubles = {b: global_guarantee(eta, b).bit_count() for b in it.combinations(range(4), 2)}
    best1 = min(singles, key=lambda b: (-singles[b], b))
    best2 = min(doubles, key=lambda b: (-doubles[b], b))
    def name(b):
        return ",".join(NAMES[q] for q in b)
    ad = global_guarantee(eta)
    gr = global_guarantee(eta, greedy=True)
    # Explicit witnesses: primary canonical intervals have one center; their
    # exact policy may choose different references at different held readings.
    choices = {}
    for y in sorted(set(CENTERS[TARGET_READ])):
        mask = response(ALL, TARGET_READ, F(y), eta)
        q = choose(mask, eta)
        choices[str(y)] = {"worlds": mask.bit_count(), "query": None if q is None else NAMES[q],
                           "guaranteed_after_query": guarantee(mask, () if q is None else (q,), eta).bit_count()}
    return {
        "eta": str(eta),
        "held_reply_region_posteriors": len(branches(ALL, TARGET_READ, eta)),
        "exact_guaranteed_worlds": {
            "adaptive_budget1": ad.bit_count(),
            "greedy_budget1": gr.bit_count(),
            "fixed_budget1": {name(b): n for b, n in singles.items()},
            "fixed_budget2": {name(b): n for b, n in doubles.items()},
        },
        "best_fixed_budget1": name(best1),
        "best_fixed_budget2": name(best2),
        "center_policy": choices,
    }, best1, best2


def least_squares(qs, ys, y):
    if not qs:
        return 0
    a, b = ROWS[qs[0]]
    if len(qs) == 1:
        g, h = ys[0] * F(a, a*a+b*b), ys[0] * F(b, a*a+b*b)
    else:
        assert len(qs) == 2
        c, d = ROWS[qs[1]]
        det = a*d-b*c
        assert det != 0
        g, h = (d*ys[0]-b*ys[1])/det, (a*ys[1]-c*ys[0])/det
    if g == 0 or y == h:
        return 0
    return 1 if (y-h)/g > 0 else -1


def verdict(sign, truth):
    return "refused" if not sign else ("correct" if sign == truth else "wrong")


def trials(method, worlds, actual_eta, model_eta, bank=None, held_shift=False):
    count = Counter()
    outcomes = Counter()
    ls_outcomes = Counter()
    query_counts = Counter()
    rep = 2 if bank is not None and len(bank) == 2 else 1
    noises = (-actual_eta, F(0), actual_eta)
    for g, h, w in worlds:
        truth = (1 if w > 0 else -1)
        for errs in it.product(noises, repeat=rep+1):
            y = F(g*w+h + (w*w if held_shift else 0)) + errs[0]
            mask = response(ALL, TARGET_READ, y, model_eta)
            count["initial_empty"] += not mask
            before = {(X[i][0], X[i][1]) for i in inds(mask)}
            count["sum_initial_laws"] += len(before)
            if bank is None:
                q = choose(mask, model_eta, method == "greedy")
                qs = () if q is None else (q,)
            else:
                qs = bank
            ys = tuple(F(ROWS[q][0]*g + ROWS[q][1]*h) + errs[i+1]
                       for i, q in enumerate(qs))
            for q, yt in zip(qs, ys):
                mask = response(mask, q, yt, model_eta)
            after = {(X[i][0], X[i][1]) for i in inds(mask)}
            count["sum_final_laws"] += len(after)
            count["final_empty"] += not mask
            count["law_unique"] += len(after) == 1
            count["target_recognized_source_still_ambiguous"] += bool(label(mask)) and len(after) > 1
            count["total_reference_reads"] += len(qs)
            query_counts[",".join(NAMES[q] for q in qs) if qs else "none"] += 1
            outcomes[verdict(label(mask), truth)] += 1
            ls_outcomes[verdict(least_squares(qs, ys, y), truth)] += 1
            count["trials"] += 1
    def counts(out):
        return {k: out[k] for k in ("correct", "wrong", "refused")}
    return {
        "trials": count["trials"],
        "exact_gate": counts(outcomes),
        "same_observations_least_squares": counts(ls_outcomes),
        "model_law_unique": count["law_unique"],
        "target_recognized_source_still_ambiguous": count["target_recognized_source_still_ambiguous"],
        "initial_empty": count["initial_empty"],
        "final_empty": count["final_empty"],
        "mean_compatible_source_laws_initial": str(F(count["sum_initial_laws"],count["trials"])),
        "mean_compatible_source_laws_final": str(F(count["sum_final_laws"],count["trials"])),
        "sum_reference_reads": count["total_reference_reads"],
        "query_counts": dict(sorted(query_counts.items())),
    }


def main():
    a, fixed1, fixed2 = exact_design(ETA)
    b, wide1, wide2 = exact_design(WIDE)
    # Primary and correctly widened class are guaranteed sound.
    primary = {
        "target_aware_budget1": trials("adaptive", X, ETA, ETA),
        "greedy_budget1": trials("greedy", X, ETA, ETA),
        "best_fixed_budget1": trials("fixed", X, ETA, ETA, fixed1),
        "best_fixed_budget2": trials("fixed", X, ETA, ETA, fixed2),
    }
    wide = {
        "target_aware_budget1": trials("adaptive", X, WIDE, WIDE),
        "greedy_budget1": trials("greedy", X, WIDE, WIDE),
        "best_fixed_budget1": trials("fixed", X, WIDE, WIDE, wide1),
        "best_fixed_budget2": trials("fixed", X, WIDE, WIDE, wide2),
    }
    for r in (primary,wide):
        assert all(t["exact_gate"]["wrong"] == 0 for t in r.values())
    neg = {
        "underestimated_noise": trials("adaptive", X, WIDE, ETA),
        "out_of_class_gain": trials("adaptive", tuple(it.product((-3,3),H,W)), ETA, ETA),
        "unmodeled_held_quadratic": trials("adaptive", X, ETA, ETA, held_shift=True),
    }
    assert primary["target_aware_budget1"]["trials"] == 720
    assert primary["best_fixed_budget2"]["trials"] == 2160
    source = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (HERE/"PROTOCOL.md",HERE/"run.py")}
    return {"runtime":"Python 3.12 standard library / Fraction", "status":"PASS",
            "source_sha256":source,
            "scope":"Synthetic declared finite gain/offset catalogue, full persistent source-world compatibility and bounded independent scalar reply sets. No field or LLM claim.",
            "primary_exact_design":a, "wide_exact_design":b,
            "primary_boundary_trials":primary, "correctly_widened_noise_trials":wide,
            "misspecified_source_controls":neg}


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--write",action="store_true")
    group.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=json.dumps(main(),sort_keys=True,indent=2)+"\n"
    out=HERE/"result.json"
    if args.write:
        out.write_text(data)
    else:
        assert out.read_text()==data,"frozen replay mismatch"
    print(data,end="")
