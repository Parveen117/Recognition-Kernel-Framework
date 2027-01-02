"""Modern standpoint-indexed evidence adapter, inspired by Jain nayavada.
Historical work-level references: Tattvarthasutra, Sanmatitarka, Aptamimamsa.
Not a reconstruction of saptabhangi or a universal truth evaluator.
"""
def recognize(observations, required):
    if type(required) not in (list,tuple) or not 1<=len(required)<=256 or any(type(k) is not str or not k for k in required) or len(set(required))!=len(required):
        raise ValueError("unique declared standpoints required")
    if type(observations) not in (list,tuple) or len(observations)>4096:
        raise ValueError("bounded observations required")
    bank={k:set() for k in required}
    for row in observations:
        if type(row) not in (list,tuple) or len(row)!=2 or type(row[0]) is not str or row[0] not in bank or type(row[1]) is not bool:
            raise ValueError("unknown standpoint or non-Boolean observation")
        bank[row[0]].add(row[1])
    missing=sorted(k for k,v in bank.items() if not v)
    conflicts=sorted(k for k,v in bank.items() if len(v)>1)
    values={k:sorted(v) for k,v in sorted(bank.items())}
    distinct=set().union(*bank.values())
    status=("CONTRADICTION" if conflicts else "REQUEST_EVIDENCE" if missing else
            "PERSPECTIVE_DEPENDENT" if len(distinct)>1 else "SUPPORTED")
    return {"status":status,"standpoints":values,"missing":missing,"conflicts":conflicts,
            "uniform_value":next(iter(distinct)) if status=="SUPPORTED" else None}
