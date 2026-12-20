"""Model-relative challenge gate: target resolution does not prove model adequacy.

A separate finite alternative catalogue is explicitly supplied. Outputs establish
separation only against those controls. No unrestricted out-of-distribution
detection, physical measurement authentication or truth guarantee is implied.
"""
from recognition_completion import solve, verify, digest
import argparse
import json

def challenge(inside,outside,costs,observed):
    if not inside or not outside:raise ValueError("declare both nominal and challenge models")
    if set(w["id"] for w in inside)&set(w["id"] for w in outside):raise ValueError("model IDs overlap")
    nominal=solve(inside,costs,observed)
    if not verify(inside,costs,observed,nominal):raise RuntimeError("nominal replay")
    combined=[dict(id=w["id"],target=member,readings=w["readings"])
              for member,group in (("nominal",inside),("alternative",outside)) for w in group]
    membership=solve(combined,costs,observed)
    if not verify(combined,costs,observed,membership):raise RuntimeError("challenge replay")
    compat=membership["possible_targets"]
    if not compat:status="expanded_model_inconsistent"
    elif compat==["alternative"]:status="nominal_model_rejected"
    elif compat==["nominal"]:status="declared_alternatives_excluded"
    elif membership["minimum_adaptive"] is None:status="unidentifiable_with_declared_probes"
    else:status="challenge_required"
    nominal_answer=nominal["possible_targets"][0] if nominal["status"]=="resolved" else None
    body={"evidence_scope":"DECLARED_FINITE_MODELS_ONLY",
          "observed":observed,"nominal_certificate":nominal,"membership_certificate":membership,
          "nominal_answer":nominal_answer,"status":status,
          "scoped_answer":nominal_answer if status=="declared_alternatives_excluded" else None,
          "next_challenge_probe":membership["minimum_adaptive"]["tree"].get("probe") if status=="challenge_required" else None}
    return dict(body,sha256=digest(body))

def verify_challenge(inside,outside,costs,observed,record):
    try:return record==challenge(inside,outside,costs,observed)
    except (KeyError,TypeError,ValueError,RuntimeError):return False

def fixture():
    # Exact ideal two-site Pauli expectation signatures. Backend source replay
    # lives in quantum-classical-provisional; no claim of physical shot data.
    inside=[{"id":"GHZ+","target":"GHZ_plus_phase","readings":{"XX":"1","YX":"0","ZZ":"1"}}]
    outside=[{"id":"product++","target":"outside","readings":{"XX":"1","YX":"0","ZZ":"0"}}]
    costs={"XX":1,"YX":1,"ZZ":1}
    return inside,outside,costs

def demo():
    inside,outside,costs=fixture()
    observations=[{"XX":"1","YX":"0"},{"XX":"1","YX":"0","ZZ":"0"},{"XX":"1","YX":"0","ZZ":"1"}]
    rows=[challenge(inside,outside,costs,o) for o in observations]
    if not all(verify_challenge(inside,outside,costs,o,r) for o,r in zip(observations,rows)):
        raise RuntimeError("demo replay")
    return {"inside":inside,"outside":outside,"costs":costs,"records":rows,
            "scope":"exact ideal signature fixture; separate native source replay"}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--json",action="store_true");p.add_argument("--verify");a=p.parse_args()
    r=demo()
    if a.verify:
        from pathlib import Path
        ok=json.loads(Path(a.verify).read_text())==r;print("PASS" if ok else "FAIL");raise SystemExit(0 if ok else 1)
    if a.json:print(json.dumps(r,sort_keys=True,indent=2))
    else:
        print("The same answer can belong to a different world.")
        for x in r["records"]:print(x["observed"],"| model answer:",x["nominal_answer"],"| challenge:",x["status"],"| next:",x["next_challenge_probe"],"| scoped answer:",x["scoped_answer"])
