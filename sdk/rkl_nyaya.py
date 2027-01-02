"""Modern finite inference adapter inspired by Nyayasutra 1.1.3, 1.1.32.
Historical attribution is work-level; this is not a reconstruction of all Nyaya.
The caller supplies a finite complete comparison carrier and admitted observations.
"""
def infer(rows, subject):
    if type(rows) is not dict or not 2<=len(rows)<=256 or subject not in rows:
        raise ValueError("bounded carrier and subject required")
    for key, pair in rows.items():
        if type(key) is not str or not key or type(pair) not in (tuple,list) or len(pair)!=2 or any(v is not None and type(v) is not bool for v in pair):
            raise ValueError("rows must contain reason and target Boolean or unknown")
    reason,target=rows[subject]
    examples=sorted(k for k,(h,s) in rows.items() if k!=subject and h is True and s is True)
    counter=sorted(k for k,(h,s) in rows.items() if h is True and s is False)
    missing=sorted(k for k,(h,s) in rows.items() if h is None or (k!=subject and h is True and s is None))
    residue=[]
    if reason is not True: residue.append("reason_not_established")
    if counter: residue.append("counterexample")
    if target is False: residue.append("contradicted_target")
    if missing: residue.append("missing_comparison")
    if not examples: residue.append("missing_positive_example")
    status="CONTRADICTION" if counter or target is False else "REQUEST_EVIDENCE" if residue else "SUPPORTED"
    return {"status":status,"subject":subject,"examples":examples,"counterexamples":counter,"missing":missing,"residue":residue,
            "scope":"declared finite carrier only","conclusion":True if status=="SUPPORTED" else None}
