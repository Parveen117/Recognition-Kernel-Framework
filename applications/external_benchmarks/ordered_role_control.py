"""Can an ordered frame repair an actor/patient collision? Controlled English only."""
import hashlib
import itertools
import json
import re
from pathlib import Path

import four_corner_recognition as roles
import typed_summary_gate as veto
from typed_summary_gate import typed_gate

NAMES = ("Alice", "Bob", "Carla", "Dev")
VERBS = ("visited", "called", "followed")
ACTIVE = re.compile(r"([A-Z][a-z]+) ([a-z]+) ([A-Z][a-z]+)\.")
PASSIVE = re.compile(r"([A-Z][a-z]+) was ([a-z]+) by ([A-Z][a-z]+)\.")


def frame(text):
    m = ACTIVE.fullmatch(text)
    if m:
        a, v, b = m.groups()
    elif (m := PASSIVE.fullmatch(text)):
        b, v, a = m.groups()
    else:
        return None
    if v not in VERBS or a not in NAMES or b not in NAMES or a == b:
        return None
    return roles.Frame(a, v, b)


def check(reference, answer, upstream_clear):
    """Apply the original veto, then require support for the ordered relation."""
    if not typed_gate(reference, answer, upstream_clear)["clear"]:
        return "review"
    source, target = frame(reference), frame(answer)
    if source is None or target is None:
        return "abstain"
    records = [roles.Evidence("f1", "fixture", source)]
    return roles.gate(target, records, {"fixture"})["action"]


def render(a, v, b, passive):
    return f"{b} was {v} by {a}." if passive else f"{a} {v} {b}."


def run():
    rows = []
    for a, b in itertools.permutations(NAMES, 2):
        for v, left, right, reverse in itertools.product(VERBS, (0, 1), (0, 1), (0, 1)):
            source = render(a, v, b, left)
            query = render(b, v, a, right) if reverse else render(a, v, b, right)
            before = typed_gate(source, query, True)["clear"]
            verdict = check(source, query, True)
            direct = frame(source).relation() == frame(query).relation()
            if not before or direct == bool(reverse) or (verdict == "admit_scoped") != direct:
                raise ValueError("role witness mismatch")
            if reverse and verdict != "abstain":
                raise ValueError("a reversed role alone does not refute a claim")
            rows.append([source, query, before, verdict])
    if check("Alice visited Bob.", "Bob visited Alice.", False) != "review":
        raise ValueError("upstream override")
    if check("Alice visited someone.", "Alice visited someone.", True) != "abstain":
        raise ValueError("unrecognized name")
    return {"scope": "controlled grammar, upstream clearance stipulated",
            "pairs": len(rows), "admitted": sum(r[3]=="admit_scoped" for r in rows),
            "reversed_abstained": sum(r[3]=="abstain" for r in rows),
            "records_sha256": roles.digest(rows),
            "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in map(Path, (roles.__file__, veto.__file__, __file__))}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
