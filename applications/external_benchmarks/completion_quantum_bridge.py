"""Replay the shared finite completion policy on a native NRQC signature archive.

The NRQC archive's own checker must be run separately to establish how signatures
were computed. Here we validate record integrity and target separation only.
"""
import argparse
import hashlib
import json
from pathlib import Path
from recognition_completion import solve,verify,digest

def bridge(path):
    raw=Path(path).read_bytes()
    archive=json.loads(raw)
    body={k:v for k,v in archive.items() if k!="certificate_sha256"}
    if archive.get("schema")!="nrqc-relational-observer-v1" or archive.get("evidence_class")!="LOCAL_IDEAL_CALCULATION" or archive.get("hardware_job_id") is not None:
        raise ValueError("wrong archive scope")
    if digest(body)!=archive.get("certificate_sha256"):raise ValueError("archive integrity")
    result=[]
    for e in archive["experiments"]:
        costs={p:1 for p in archive["query_pool"]}
        worlds=[dict(id=str(j),target=str(j),readings={p:json.dumps(s[p],separators=(",",":")) for p in costs}) for j,s in e["signatures"].items()]
        certificate=solve(worlds,costs,{})
        if not verify(worlds,costs,{},certificate):raise ValueError("completion replay")
        if certificate["minimum_static"]["cost"]!=e["minimum_separators"]["minimum"]:raise ValueError("minimum cardinality disagreement")
        # Count complete-path probe decisions under equal weight across the eight
        # declared hypotheses. This is not a shot count or physical resource.
        def count(tree,w):
            if "target" in tree:
                if tree["target"]!=w["target"]:raise ValueError("incorrect leaf")
                return 0
            p=tree["probe"]
            return 1+count(tree["branches"][w["readings"][p]],w)
        n=sum(count(certificate["minimum_adaptive"]["tree"],w) for w in worlds)
        result.append(dict(width=e["width"],hypotheses=len(worlds),static=certificate["minimum_static"]["cost"],adaptive_worst=certificate["minimum_adaptive"]["worst_case_cost"],adaptive_policy_total_requests=n,native_policy_total_requests=e["adaptive_query_count"],completion_certificate=certificate))
    return dict(archive_sha256=hashlib.sha256(raw).hexdigest(),archive_certificate_sha256=archive["certificate_sha256"],source_revision=archive["native_reference_revision"],results=result,scope="archived ideal expectations only; source backend replay separate")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive");a=p.parse_args()
    print(json.dumps(bridge(a.archive),indent=2,sort_keys=True))
