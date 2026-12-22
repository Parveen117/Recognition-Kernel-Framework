"""MR-01 review adapter for the existing RNKE Summary benchmark. Python 3.12."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

BASE = "894e64c811b0a5344b266d70bf19308008131f0e"
ENGINE = "de1601472d7bb214d48f997116ca1a99d11657a3278faaf0f4726f91abfe46d7"
ADAPTER = "18bb6230846f56b1e088d8e0cd7fa178b208b9eec3e7b86d074c330c0784403b"
COHORT = "d8f842e61618176af2022f8453db42b2fb5bdf59c8a9e32881928be52433e941"
CERTIFICATE = Path(__file__).with_name("typed_summary_gate_result.json")
NEG = {"not", "never", "none", "no", "without", "neither", "cannot"}
STOP = set("a an the and or is are was were be been in at of on by for from to with as has have had it its this that".split())
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
TOKEN = re.compile(r"[a-z]+|\d+(?:[.,]\d+)*", re.I)


def digest(value):
    content = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(content.encode()).hexdigest()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def units(text):
    """Very narrow sentence cues. Splitting, anchors and polarity are heuristic."""
    for s in SENTENCE.split(text):
        tokens = set(TOKEN.findall(s.lower()))
        numbers = {t for t in tokens if t[0].isdigit()}
        anchors = tokens - STOP - NEG - numbers
        if tokens:
            yield anchors, numbers, bool(tokens & NEG)


def typed_gate(reference, answer, upstream_clear):
    """An extra review veto. Neither a prompt nor the answer provides evidence."""
    source = list(units(reference))
    claims = list(units(answer))
    residues = {"upstream_review": int(upstream_clear is not True),
                "empty_input": int(not source or not claims),
                "anchor": 0, "local_number": 0, "local_polarity": 0}
    witnesses = []
    for anchors, numbers, neg in claims:
        # Nested filters require one common source unit, avoiding a union of
        # disjoint witnesses. Record the first failed test on each claim.
        local = [(i, n, sign) for i, (a, n, sign) in enumerate(source)
                 if anchors and 2*len(a & anchors) >= len(anchors)]
        numeric = [(i, sign) for i, n, sign in local if numbers <= n]
        good = [i for i, sign in numeric if sign == neg]
        if not local:
            residues["anchor"] += 1
        elif not numeric:
            residues["local_number"] += 1
        elif not good:
            residues["local_polarity"] += 1
        witnesses.append(good[0] if good else None)
    return {"clear": all(r == 0 for r in residues.values()),
            "residues": residues, "witnesses": witnesses}


def conventional(reference, answer, upstream_clear):
    """Same inputs and predicate, ordinary direct conjunction."""
    source = list(units(reference))
    claims = list(units(answer))
    return upstream_clear is True and bool(claims) and all(
        any(bool(a) and len(a & b) * 2 >= len(a) and n <= m and p == q
            for b, m, q in source)
        for a, n, p in claims)


def cohort(reader, source_file, answer_file):
    sources = {}
    for row in reader(source_file):
        if row["task_type"] == "Summary":
            key = row["source_id"]
            if key in sources:
                raise ValueError("duplicate source")
            sources[key] = row["source_info"]
    rows = []
    for row in reader(answer_file):
        sid = row["source_id"]
        if sid in sources and row["quality"] == "good" and row["split"] == "test":
            annotated = any(not t.get("implicit_true", False) for t in row["labels"])
            rows.append((row["id"], sid, sources[sid], row["response"], annotated))
    rows.sort()
    if len({r[0] for r in rows}) != len(rows) or digest(rows) != COHORT:
        raise ValueError("RAGTruth Summary test cohort mismatch")
    return rows


def counts(rows, admitted):
    positives = sum(row[4] for row in rows)
    missed = sum(row[4] for row in rows if row[0] in admitted)
    return dict(cleared=len(admitted), cleared_annotated=missed,
                cleared_unmarked=len(admitted)-missed,
                reviewed_annotated=positives-missed,
                reviewed_unmarked=len(rows)-positives-len(admitted)+missed)


def counterexamples(runner, prompt):
    ref = "East port stored 12 crates. West office logged 9 letters."
    controls = {
        "exact": (ref, ref, True),
        "number_swap": (ref, "East port stored 9 crates. West office logged 12 letters.", False),
        "negation_swap": ("East port stored crates. West office did not log letters.",
                          "East port did not store crates. West office logged letters.", False),
        "unresolved_role_reversal": ("Alice visited Bob.", "Bob visited Alice.", True),
    }
    out = {}
    for name, (source, answer, expected) in controls.items():
        cert = runner.evaluate(source, prompt, answer)
        clear = cert.technical_action["action"] == "COMMIT_OUTPUT"
        gate = typed_gate(source, answer, clear)
        if not clear or gate["clear"] != expected or conventional(source, answer, clear) != expected:
            raise ValueError("unexpected control result " + name)
        out[name] = {"upstream_clear": clear, **gate}
    return out


def evaluate(adapter, sources, responses):
    runner = adapter.rnke.AIHallucinationRecognitionEngine()
    rows = cohort(adapter.read, sources, responses)
    baseline, accepted, matched = set(), set(), set()
    trace, ranking = [], []
    for index, (rid, sid, reference, answer, _) in enumerate(rows, 1):
        original = runner.evaluate(reference, adapter.PROMPT, answer, event_index=index)
        clear = original.technical_action["action"] == "COMMIT_OUTPUT"
        decision = typed_gate(reference, answer, clear)
        if clear:
            baseline.add(rid)
            ranking.append((original.recognition_state["open_residue"], rid))
        if decision["clear"]:
            accepted.add(rid)
        if conventional(reference, answer, clear):
            matched.add(rid)
        trace.append([rid, sid, clear, decision])
    if accepted != matched or not accepted <= baseline:
        raise ValueError("conjunction or monotone veto disagrees")
    budget = {rid for _, rid in sorted(ranking)[:len(accepted)]}
    return dict(schema="mr01-summary-v1", base=BASE,
                theory="theorum/morphic_recognition/01_typed_residue_non_cancellation.md §3.1, §3.2",
                benchmark=adapter.SOURCE_COMMIT, engine=adapter.ENGINE_COMMIT,
                cohort_sha256=COHORT, runner_sha256=sha(__file__), engine_sha256=ENGINE,
                adapter_sha256=ADAPTER, decisions_sha256=digest(trace),
                responses=len(rows), sources=len({row[1] for row in rows}),
                synthetic_controls=counterexamples(runner, adapter.PROMPT),
                comparison={k: counts(rows, s) for k, s in [
                    ("unchanged_rnke", baseline), ("typed_veto", accepted),
                    ("conventional_conjunction", matched), ("matched_count_low_residue", budget)]},
                scope="Retrospective Summary test. Clearance is only a review decision.")


def verify(packet, path):
    if digest(json.loads(Path(path).read_text(encoding="utf-8"))) != digest(packet):
        raise ValueError("certificate mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("responses", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("use Python 3.12")
    import ai_ragtruth as adapter
    if sha(adapter.__file__) != ADAPTER or sha(adapter.rnke.__file__) != ENGINE:
        raise ValueError("engine or adapter pin mismatch")
    packet = evaluate(adapter, args.sources, args.responses)
    if args.verify:
        verify(packet, CERTIFICATE)
    print(json.dumps(packet, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
