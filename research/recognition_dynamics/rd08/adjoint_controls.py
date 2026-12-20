#!/usr/bin/env python3
"""RD08 independently implemented exact adjoint/metric/access controls.

Finite rational matrices; a positive pairing and an adjoint operation are
declared resources, not observations inferred from C. Word banks presume
independently prepared copies when necessary. No numerical linear algebra.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from fractions import Fraction as F
from pathlib import Path
import sys

assert sys.version_info[:2] == (3, 12), "Use Python 3.12 only."
HERE = Path(__file__).resolve().parent


def matrix(rows):
    return tuple(tuple(F(x) for x in row) for row in rows)


def eye(n):
    return matrix(tuple(tuple(int(i == j) for j in range(n)) for i in range(n)))


def tr(a):
    return tuple(zip(*a))


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F(0))


def mm(a, b):
    bt = tr(b)
    return tuple(tuple(dot(row, col) for col in bt) for row in a)


def mv(a, v):
    return tuple(dot(row, v) for row in a)


def vm(v, a):
    return tuple(dot(v, col) for col in tr(a))


def rref(rows, n):
    """Canonical row basis and pivots over Q; handles zero-dimensional span."""
    a = [list(map(F, r)) for r in rows]
    assert all(len(r) == n for r in a)
    pivots = []
    k = 0
    for j in range(n):
        p = next((i for i in range(k, len(a)) if a[i][j]), None)
        if p is None:
            continue
        a[k], a[p] = a[p], a[k]
        q = a[k][j]
        a[k] = [x / q for x in a[k]]
        for i in range(len(a)):
            if i != k and a[i][j]:
                q = a[i][j]
                a[i] = [x - q * y for x, y in zip(a[i], a[k])]
        pivots.append(j)
        k += 1
    return tuple(tuple(row) for row in a[:k]), tuple(pivots)


def basis(rows, n):
    return rref(rows, n)[0]


def rank(rows, n):
    return len(basis(rows, n))


def null(rows, n):
    """Kernel basis, each vector written as a tuple."""
    rr, pivots = rref(rows, n)
    out = []
    for j in range(n):
        if j in pivots:
            continue
        x = [F(0)] * n
        x[j] = F(1)
        for row, p in zip(rr, pivots):
            x[p] = -row[j]
        out.append(tuple(x))
    assert all(dot(r, x) == 0 for x in out for r in rr)
    assert len(out) + len(rr) == n
    return tuple(out)


def inv(a):
    n = len(a)
    aug = tuple(r + s for r, s in zip(a, eye(n)))
    rr, pivots = rref(aug, 2 * n)
    if pivots != tuple(range(n)):
        raise ValueError("singular")
    out = tuple(r[n:] for r in rr)
    assert mm(a, out) == mm(out, a) == eye(n)
    return out


def adjoint(a, g, gi):
    res = mm(mm(gi, tr(a)), g)
    assert mm(g, res) == mm(tr(a), g)
    return res


def row_close(initial, ops, n):
    current = basis(initial, n)
    steps = 0
    while True:
        expanded = basis(current + tuple(vm(v, a) for v in current for a in ops), n)
        if expanded == current:
            return current
        assert len(expanded) > len(current)
        current = expanded
        steps += 1
        assert steps <= n


def col_close(initial, ops, n):
    """Independent queue saturation: images of column-vector generators."""
    known = []
    pending = list(initial)
    while pending:
        v = pending.pop(0)
        if rank(tuple(known) + (v,), n) == len(known):
            continue
        known.append(v)
        pending.extend(mv(a, v) for a in ops)
        assert len(known) <= n
    return basis(known, n)


def image_rank_on(rows, op, kernel):
    # Matrix of the map from coordinates of a kernel basis to readout rows.
    return rank(tuple(tuple(dot(row, mv(op, z)) for z in kernel)
                      for row in rows), len(kernel))


def invariant(rows, vectors, ops):
    return all(dot(c, mv(a, z)) == 0 for c in rows for z in vectors for a in ops)


def step_filtration(c, ops, stars, g, gi):
    """Adjoint-count (not total word length) filtration and metric dual check."""
    n = len(g)
    o = row_close((c,), ops, n)
    w = col_close((mv(gi, c),), stars, n)
    full = row_close((c,), ops + stars, n)
    dual_full = col_close((mv(gi, c),), ops + stars, n)
    assert basis(tuple(mv(g, v) for v in dual_full), n) == full
    o0 = o
    w0 = w
    k0 = null(o0, n)
    assert invariant(o0, k0, ops)
    assert basis(tuple(mv(g, v) for v in w0), n) == o0
    # Direct first-use rank = forward write-channel rank into old blind K.
    for a, star in zip(ops, stars):
        r_out = image_rank_on(o0, star, k0)
        r_write = rank(w0 + tuple(mv(a, v) for v in w0), n) - len(w0)
        assert r_out == r_write
        retained = basis(o0 + tuple(vm(v, star) for v in o0), n)
        assert len(retained) - len(o0) == r_out
    sizes = [n - len(o)]
    rounds = 0
    while True:
        nxt = row_close(o + tuple(vm(v, a) for v in o for a in stars), ops, n)
        wn = col_close(w + tuple(mv(a, v) for v in w for a in ops), stars, n)
        assert basis(tuple(mv(g, v) for v in wn), n) == nxt
        if nxt == o:
            break
        assert len(nxt) > len(o)
        rounds += 1
        sizes.append(n - len(nxt))
        o, w = nxt, wn
        assert rounds <= len(k0)
    assert o == full
    assert invariant(full, null(full, n), ops + stars)
    assert len(full) - len(o0) == sizes[0] - sizes[-1]
    return o0, full, tuple(sizes)


def exhaust():
    """Two total rational actions, all binary entries, all binary scalar cuts."""
    mats = [matrix((a[:2], a[2:])) for a in itertools.product((0, 1), repeat=4)]
    cuts = list(itertools.product((F(0), F(1)), repeat=2))
    metrics = [eye(2), matrix(((2, 1), (1, 1))), matrix(((1, -1), (-1, 2)))]
    names = ("euclidean", "positive_off_diagonal", "negative_off_diagonal")
    tally = {m: dict(models=0, nonzero_old_blind=0, positive_birth=0,
                     all_normal=0, inverse_preservation_checks=0,
                     first_use_rank_equalities=0,
                     metric_dual_filtrations=0) for m in names}
    completions = {}
    for name, g in zip(names, metrics):
        # Positive definite by exact leading principal minors (dimension 2).
        assert g == tr(g) and g[0][0] > 0 and g[0][0]*g[1][1]-g[0][1]**2 > 0
        gi = inv(g)
        all_stars = {a: adjoint(a, g, gi) for a in mats}
        invs = {a: inv(a) for a in mats if rank(a, 2) == 2}
        for ai, bi, ci in itertools.product(range(len(mats)), range(len(mats)), range(len(cuts))):
            ops = (mats[ai], mats[bi])
            c = cuts[ci]
            stars = tuple(all_stars[a] for a in ops)
            old, full, sizes = step_filtration(c, ops, stars, g, gi)
            t = tally[name]
            t["models"] += 1
            t["nonzero_old_blind"] += int(len(old) < 2)
            t["positive_birth"] += int(len(full) > len(old))
            t["first_use_rank_equalities"] += len(ops)
            t["metric_dual_filtrations"] += 1
            k = null(old, 2)
            for a in ops:
                if a in invs:
                    assert invariant(old, k, (invs[a],))
                    t["inverse_preservation_checks"] += 1
            if all(mm(a, a_star) == mm(a_star, a) for a, a_star in zip(ops, stars)):
                assert full == old
                t["all_normal"] += 1
            completions.setdefault((ai, bi, ci), []).append((len(old), len(full)))
    metric_changed = 0
    for vals in completions.values():
        assert len({v[0] for v in vals}) == 1  # old response independent of pairing
        metric_changed += int(len({v[1] for v in vals}) > 1)
    return {
        "metrics": tally,
        "total_models": sum(t["models"] for t in tally.values()),
        "same_old_model_metric_changes_completion_count": metric_changed,
        "same_old_models_under_each_metric": len(completions)
    }


def witnesses():
    c = (F(1), F(0))
    eye2 = eye(2)
    a = matrix(((1, 0), (1, 2)))
    g = matrix(((2, 1), (1, 1)))
    star_e = adjoint(a, eye2, eye2)
    star_g = adjoint(a, g, inv(g))
    old_e, full_e, size_e = step_filtration(c, (a,), (star_e,), eye2, eye2)
    old_g, full_g, size_g = step_filtration(c, (a,), (star_g,), g, inv(g))
    assert old_e == old_g == (c,)
    assert full_e == eye2 and full_g == old_g
    assert star_g == a
    assert invariant(old_e, null(old_e, 2), (inv(a), a))
    assert not invariant(old_e, null(old_e, 2), (star_e,))
    assert vm(c, star_e) == (F(1), F(1))
    assert vm(c, inv(a)) == c

    # Identical entire old row response families do NOT identify A* as an
    # additional physical resource when the state operator itself is unknown.
    unknowns = tuple(matrix(((1, 0), (v, 1))) for v in (-1, 0, 1))
    new_markers = []
    for u in unknowns:
        assert vm(c, u) == c
        assert row_close((c,), (u,), 2) == (c,)
        us = adjoint(u, eye2, eye2)
        new_markers.append(int(vm(c, us)[1]))
    assert new_markers == [-1, 0, 1]

    # A=I+lower shift is invertible; exactly j new adjoints see first j+1
    # coordinates. Arbitrarily many old actions between them do not help.
    sharp = []
    for n in range(2, 10):
        ident = eye(n)
        low = matrix(tuple(tuple(int(i == j or i == j + 1) for j in range(n)) for i in range(n)))
        star = adjoint(low, ident, ident)
        c_n = ident[0]
        o, f, dims = step_filtration(c_n, (low,), (star,), ident, ident)
        assert dims == tuple(range(n-1, -1, -1))
        assert len(f) == n and len(o) == 1
        assert invariant(o, null(o, n), (low, inv(low)))
        z = ident[-1]
        response = c_n
        for j in range(n):
            assert dot(response, z) == (1 if j == n-1 else 0)
            response = vm(response, star)
        sharp.append({"dimension": n, "blind_dimensions": list(dims),
                      "necessary_adjoint_count": n - 1})

    # Covariant change of basis x=S y. Pairing transforms G'=S^T G S,
    # observable C'=C S and A'=S^-1 A S; the adjoint transports as S^-1 A* S.
    s = matrix(((1, 2), (1, 1)))
    si = inv(s)
    covariance = []
    for metric in (eye2, g):
        original_star = adjoint(a, metric, inv(metric))
        aa = mm(mm(si, a), s)
        gg = mm(mm(tr(s), metric), s)
        cc = vm(c, s)
        transported_star = adjoint(aa, gg, inv(gg))
        assert transported_star == mm(mm(si, original_star), s)
        old, new, dim_history = step_filtration(cc, (aa,), (transported_star,), gg, inv(gg))
        original_old, original_new, original_dims = step_filtration(c, (a,), (original_star,), metric, inv(metric))
        assert basis(tuple(vm(row, s) for row in original_old), 2) == old
        assert basis(tuple(vm(row, s) for row in original_new), 2) == new
        assert dim_history == original_dims
        covariance.append(list(dim_history))

    return {"invertible_one_way_transport": {
                "old_blind_dimension": 1,
                "euclidean_adjoint_blind_dimensions": list(size_e),
                "matched_metric_adjoint_blind_dimensions": list(size_g),
                "inverse_preserves_old_blindness": True},
            "same_old_packet_unknown_operator_adjoint_marker": new_markers,
            "sharp_adjoint_count_filtrations": sharp,
            "pairing_covariance_controls": covariance}


def certificate():
    return {
        "scope": ("Finite exact rational charts. Positive pairing/source and "
                  "newly allowed adjoint transport independently declared. "
                  "No physical or AI mechanism claim."),
        "python": "3.12 standard library (Fraction)",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "counts": exhaust(),
        "witnesses": witnesses(),
        "status": "PASS"
    }


def main():
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = p.parse_args()
    data = json.dumps(certificate(), sort_keys=True, indent=2) + "\n"
    file = HERE / "adjoint_result.json"
    if a.write:
        file.write_text(data, encoding="utf-8")
    else:
        assert file.read_text(encoding="utf-8") == data, "replay mismatch"
    print(data, end="")


if __name__ == "__main__":
    main()
