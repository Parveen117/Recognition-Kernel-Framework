"""Open-world, signed finite Horn closure with replayable derivation records.

Positive and negative literals are independent; neither absence nor conflict
authorizes arbitrary conclusions. The structured input adapter is not NLP.
"""
import argparse
from collections import Counter
from itertools import product
from pathlib import Path
import json
import hashlib
from four_corner_recognition import digest

VARIABLES={'someone','something'}
def lit(x):
    a=tuple(x[k].lower() for k in ('subject','relation','object','polarity'))
    # The selected OWA export uses ~ for explicitly negative rule premises.
    if a[-1]=='~': a=(*a[:3],'-')
    if not all(a) or a[-1] not in ('+','-'): raise ValueError('invalid signed literal')
    return a
def neg(a): return (*a[:3],'-' if a[3]=='+' else '+')
def vars_in(a): return set(a[i] for i in (0,2))&VARIABLES

def ground_problem(facts,rules):
    fact_map={f['id']:lit(f) for f in facts}
    ids=[f['id'] for f in facts]+[r['id'] for r in rules]
    if len(set(ids))!=len(ids) or any(not x for x in ids): raise ValueError('duplicate IDs')
    if any(vars_in(a) for a in fact_map.values()): raise ValueError('non-ground fact')
    rules_t=[(r['id'],tuple(lit(a) for a in r['premises']),lit(r['conclusion'])) for r in rules]
    # Relations in dataset are unary attribute predicates ("is") or binary relations.
    # Attribute object is a property, not a domain individual.
    domain={a[0] for a in fact_map.values()}|{a[2] for a in fact_map.values() if a[1]!='is'}
    for _,ps,c in rules_t:
        for a in (*ps,c):
            domain.add(a[0])
            if a[1]!='is': domain.add(a[2])
    domain-=VARIABLES
    grounded=[]
    for i,ps,c in rules_t:
        if not ps: raise ValueError('empty antecedent')
        variables=set().union(*(vars_in(a) for a in (*ps,c)))
        if not vars_in(c)<=set().union(*(vars_in(a) for a in ps)): raise ValueError('unbound conclusion')
        for vals in product(sorted(domain),repeat=len(variables)):
            env=dict(zip(sorted(variables),vals))
            def sub(a): return (env.get(a[0],a[0]),a[1],env.get(a[2],a[2]),a[3])
            grounded.append((i,tuple(sorted(env.items())),tuple(sub(a) for a in ps),sub(c)))
    return fact_map,grounded

def closure(facts,rules):
    fact_map,g=ground_problem(facts,rules)
    known={}
    for i,a in sorted(fact_map.items()):
        if a not in known: known[a]={'literal':a,'fact':i}
    steps=list(known.values())
    while True:
        additions={}
        for i,env,ps,c in g:
            if c not in known and c not in additions and all(a in known for a in ps):
                additions[c]={'literal':c,'rule':i,'binding':env,'premises':ps}
        if not additions: break
        known.update(additions);steps.extend(additions.values())
    return known,steps

def verify(facts,rules,steps):
    """Independently replay every supplied derivation and check closure completeness."""
    fact_map,g=ground_problem(facts,rules); valid=set(g); known=set()
    for s in steps:
        a=tuple(s['literal'])
        if a in known: return False
        if 'fact' in s:
            if set(s)!={'literal','fact'} or fact_map.get(s['fact'])!=a: return False
        elif set(s)=={'literal','rule','binding','premises'}:
            ps=tuple(tuple(p) for p in s['premises']); env=tuple(tuple(p) for p in s['binding'])
            if (s['rule'],env,ps,a) not in valid or not set(ps)<=known: return False
        else: return False
        known.add(a)
    return set(fact_map.values())<=known and all(c in known or not set(ps)<=known for _,_,ps,c in g)

def state(query,known):
    q=lit(query)
    if vars_in(q): raise ValueError('query must be ground')
    return {(True,False):'support_only',(False,True):'refute_only',(True,True):'both',(False,False):'neither'}[q in known,neg(q) in known]

def evaluate(paths):
    totals=Counter(); depth={}; hashes={}; trace=[]; seen=set(); errors=[]
    for path in paths:
        raw=Path(path).read_bytes(); hashes[Path(path).name]=hashlib.sha256(raw).hexdigest()
        rows=json.loads(raw)['rows']
        for entry in rows:
            r=entry['row']
            if r['id'] in seen: raise ValueError('duplicate theory')
            seen.add(r['id']); totals['theories']+=1
            d=depth.setdefault(str(r['depth']),Counter()); d['theories']+=1
            try:
                known,steps=closure(r['facts'],r['rules'])
                if not verify(r['facts'],r['rules'],steps): raise AssertionError('replay failed')
            except ValueError:
                totals['unsupported_theories']+=1; totals['unsupported_questions']+=len(r['questions']); continue
            totals['verified_closures']+=1
            fact_only={lit(f) for f in r['facts']}
            for q in r['questions']:
                pred=state(q['query'],known)
                base=state(q['query'],fact_only)
                gold={'True':'support_only','False':'refute_only','Unknown':'neither'}[q['answer']]
                for c in (totals,d):
                    c['questions']+=1;c['correct']+=pred==gold;c['direct_fact_correct']+=base==gold
                    c['gold_'+gold]+=1;c['pred_'+pred]+=1
                    c['false_support']+=pred=='support_only' and gold!='support_only'
                    c['false_refutation']+=pred=='refute_only' and gold!='refute_only'
                trace.append((r['id'],q['id'],pred,gold,digest(steps)))
                if pred!=gold and len(errors)<20: errors.append([r['id'],q['id'],pred,gold])
    return {'counts':dict(totals),'depth':{k:dict(v) for k,v in depth.items()},'pages_sha256':hashes,'trace_sha256':digest(trace),'errors':errors}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pages',nargs='+');a=p.parse_args()
    print(json.dumps(evaluate(a.pages),indent=2,sort_keys=True))
