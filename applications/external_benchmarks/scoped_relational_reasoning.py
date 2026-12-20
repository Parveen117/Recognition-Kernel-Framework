"""Experimental scope-aware relational entailment under a declared finite semantics.

Parser accepts supplied Penn-style trees only. The logic does not use benchmark
labels or pair metadata. Unsupported syntax is distinct from a countermodel.
"""
import argparse
import csv
from dataclasses import dataclass
from itertools import product
from collections import Counter, defaultdict
import re
import json
from pathlib import Path
import hashlib
from four_corner_recognition import IRREGULAR, digest

class Unsupported(ValueError):
    pass

@dataclass(frozen=True)
class Node:
    tag: str
    children: tuple

def tree(surface, text):
    tokens = iter(re.findall(r'\(|\)|[^()\s]+',text))
    def read():
        tag = next(tokens)
        if tag in ('(',')'): raise Unsupported('tree tag')
        kids=[]
        for t in tokens:
            if t==')': return Node(tag,tuple(kids))
            kids.append(read() if t=='(' else t)
        raise Unsupported('unclosed tree')
    try:
        if next(tokens)!='(': raise Unsupported('root')
        root=read()
        if next(tokens,None) is not None: raise Unsupported('trailing nodes')
    except StopIteration: raise Unsupported('truncated tree')
    def leaves(n):
        if isinstance(n,str): return [n]
        return [x for c in n.children for x in leaves(c)]
    if ' '.join(leaves(root)).casefold()!=' '.join(surface.split()).casefold():
        raise Unsupported('surface mismatch')
    return root

def tags(nodes):
    return tuple(n.tag if isinstance(n,Node) else None for n in nodes)

def word(n):
    if len(n.children)!=1 or not isinstance(n.children[0],str): raise Unsupported('not a terminal')
    return n.children[0].lower()

def atom(*args): return ('atom',tuple(args))
def both(*expr):
    if not expr: return ('true',)
    if len(expr)==1: return expr[0]
    return ('and',*expr)

def opaque(kind,e): return atom('opaque',kind,digest(e))
FACTIVE={'knew','learned','remembered','forgot'}
NONFACTIVE={'hoped','assumed','said','believed','claimed','thought'}
CERTAIN={'definitely','obviously','clearly','certainly','suddenly'}
UNCERTAIN={'hopefully','maybe','supposedly','probably'}
# Temporals like "before" are not universally veridical.
VERIDICAL={'since','because','although','though','while','after'}
# Explicitly scoped HANS-style object omission and intersective adjectives.
OMIT_OBJECT={'left','ate','won','explored','paid','wrote','read'}
INTERSECTIVE={'serious','angry','important','young','helpful','happy','famous','popular'}

def np(n):
    """Return referent labels + descriptive assertions; preserve head/role."""
    if n.tag!='NP': raise Unsupported('NP')
    k=n.children; t=tags(k)
    if t in [('DT','NN'),('DT','NNS')] and word(k[0])=='the':
        return (word(k[1]),),()
    if t==('NNS',): return (word(k[0]),),()
    if t==('JJ','NNS') and word(k[0]) in INTERSECTIVE:
        v=word(k[1]); return (v,),(atom('property',v,word(k[0])),)
    if t==('NP','CC','NP') and word(k[1])=='and':
        a,p=np(k[0]); b,q=np(k[2]); return a+b,p+q
    if t==('NP','PP') or t==('NP','ADVP'):
        a,p=np(k[0]); return a,p+(opaque('nominal_modifier',repr(k[1])),)
    if t==('NP','SBAR'):
        a,p=np(k[0]); sk=k[1].children
        if tags(sk)==('WHNP','S'):
            rel=sk[1].children
            if tags(rel)==('VP',):
                return a,p+(vp(rel[0],a),)
            if tags(rel)==('NP','VP'):
                b,q=np(rel[0]); v=rel[1].children
                if tags(v)==('VBD',):
                    return a,p+q+tuple(atom('event',x,word(v[0]),y) for x in b for y in a)
        raise Unsupported('relative gap')
    if t==('NP','VP') and tags(k[1].children)[:1]==('VBN',):
        a,p=np(k[0]); return a,p+(opaque('reduced_relative',repr(k[1])),)
    raise Unsupported('NP shape '+str(t))

def vp(n, agents):
    c=n.children; t=tags(c)
    if not t or t[0]!='VBD': raise Unsupported('VP verb')
    verb=word(c[0])
    if t==('VBD',):
        return both(*(atom('event',a,verb,'') for a in agents))
    if t==('VBD','NP'):
        patients,desc=np(c[1])
        if len(agents)>1 and len(patients)>1: raise Unsupported('collective ambiguity')
        ev=[atom('event',a,verb,p) for a in agents for p in patients]
        if verb in OMIT_OBJECT: ev.extend(atom('event',a,verb,'') for a in agents)
        return both(*desc,*ev)
    if t in [('VBD','VP'),('VBD','RB','VP')] and verb in ('was','were'):
        v=c[-1].children
        if tags(v)!=('VBN','PP'): raise Unsupported('passive')
        pp=v[1].children
        if tags(pp)!=('IN','NP') or word(pp[0])!='by': raise Unsupported('passive agent')
        subject,desc=np(pp[1])
        participle=word(v[0]); active=IRREGULAR.get(participle,participle if participle.endswith('ed') else None)
        if not active: raise Unsupported('participle')
        if len(subject)!=1 or len(agents)!=1: raise Unsupported('passive collective')
        e=atom('event',subject[0],active,agents[0])
        if len(c)==3:
            if word(c[1])!='not': raise Unsupported('passive scope')
            e=('not',e)
        return both(*desc,e)
    if t==('VBD','SBAR'):
        s=c[1].children
        if tags(s)==('IN','S') and word(s[0])=='that': s=s[1]
        elif tags(s)==('S',): s=s[0]
        else: raise Unsupported('complement')
        inner=sentence(s)
        report=both(*(opaque('report:'+a+':'+verb,inner) for a in agents))
        if verb in FACTIVE: return both(report,inner)
        if verb in NONFACTIVE: return report
        raise Unsupported('unclassified embedding verb')
    # A reduced relative has an unspecified agent; active VP with PP is not equivalent.
    if t==('VBD','PP'):
        return both(*(opaque('event_pp:'+a+':'+verb,repr(c[1])) for a in agents))
    raise Unsupported('VP shape '+str(t))

def sentence(n):
    if n.tag=='ROOT' and len(n.children)==1: return sentence(n.children[0])
    if n.tag!='S': raise Unsupported('clause')
    c=tuple(x for x in n.children if isinstance(x,Node) and x.tag not in ('.',','))
    t=tags(c)
    if t==('NP','VP'):
        ag,props=np(c[0]); return both(*props,vp(c[1],ag))
    if t==('S','CC','S'):
        a,b=sentence(c[0]),sentence(c[2]); con=word(c[1])
        if con=='and': return both(a,b)
        if con=='or': return ('or',a,b)
        raise Unsupported('connector')
    if t==('ADVP','S'):
        ad=c[0].children
        if tags(ad)!=('RB',): raise Unsupported('adverb')
        w=word(ad[0]); e=sentence(c[1])
        if w in CERTAIN: return e
        if w in UNCERTAIN: return opaque(w,e)
        raise Unsupported('adverb scope')
    if t in [('SBAR','S'),('SBAR','NP','VP')]:
        sub=c[0].children
        if tags(sub)==('IN','S'): marker=word(sub[0])
        elif tags(sub)==('PP','S') and repr(sub[0]).lower().find('case')!=-1: marker='in case'
        else: raise Unsupported('subordinate marker')
        a=sentence(sub[-1]); b=sentence(c[1]) if len(c)==2 else sentence(Node('S',c[1:]))
        if marker in VERIDICAL: return both(a,b)
        if marker in ('if','in case'): return ('or',('not',a),b)
        if marker=='unless': return ('or',a,b)
        if marker=='whether': return opaque(marker,both(a,b))
        if marker=='before': return both(b,opaque(marker,a))
        raise Unsupported('subordinator')
    raise Unsupported('sentence shape '+str(t))

def compile_sentence(surface,parse):
    return sentence(tree(surface,parse))

def atoms(e):
    if e[0]=='atom': return {e[1]}
    return set().union(*(atoms(x) for x in e[1:]))

def truth(e,w):
    op=e[0]
    if op=='atom': return w[e[1]]
    if op=='true': return True
    if op=='and': return all(truth(x,w) for x in e[1:])
    if op=='or': return any(truth(x,w) for x in e[1:])
    if op=='not': return not truth(e[1],w)
    raise Unsupported('operator')

def prove(p,h):
    a=sorted(atoms(p)|atoms(h))
    if len(a)>12: raise Unsupported('atom budget')
    support=False; counter=None; witness=None; worlds=0
    for bits in product((False,True),repeat=len(a)):
        w=dict(zip(a,bits))
        if not truth(p,w): continue
        worlds+=1
        if truth(h,w): support=True; witness=list(zip(a,bits))
        else: counter=list(zip(a,bits))
    if not worlds: return {'status':'inconsistent_source','action':'review','worlds':0}
    status='entails' if counter is None else 'refutes' if not support else 'underdetermined'
    return {'status':status,'action':'admit' if status=='entails' else 'not_admitted',
            'worlds':worlds,'witness':witness,'countermodel':counter}

def question_gate(claim, premises, authorities):
    """Typed question/prompt presupposition; independent source records, no pooling explosion."""
    premises=list(premises); authorities=set(authorities)
    support=[]; refute=[]; unresolved=[]; seen=set()
    for id,authority,expr in premises:
        if id in seen or not id: raise ValueError('duplicate or empty ID')
        seen.add(id)
        if authority not in authorities or expr is None: unresolved.append(id); continue
        try: r=prove(expr,claim)
        except Unsupported: unresolved.append(id); continue
        if r['status']=='entails': support.append(id)
        elif r['status']=='refutes': refute.append(id)
        elif r['status']=='inconsistent_source': unresolved.append(id)
    state={(True,False):'support_only',(False,True):'refute_only',(True,True):'both',(False,False):'neither'}[bool(support),bool(refute)]
    action='review' if unresolved or state=='both' else 'admit' if state=='support_only' else 'challenge_presupposition' if state=='refute_only' else 'ask_for_evidence'
    body=dict(claim=claim,premises=sorted(premises),authorities=sorted(authorities),state=state,action=action,support=sorted(support),refute=sorted(refute),unresolved=sorted(unresolved))
    return dict(body,sha256=digest(body))

def evaluate(path,bert_path):
    counts=Counter(); cases=defaultdict(Counter); errors=[]; skips=Counter(); trace=[]
    with open(bert_path) as f: bert={r['pairID']:r['gold_label']=='entailment' for r in csv.DictReader(f)}
    with open(path) as f:
        for r in csv.DictReader(f,delimiter='\t'):
            c=cases[r['subcase']]; gold=r['gold_label']=='entailment'; counts['total']+=1;c['total']+=1
            for d in (counts,c): d['gold_entails']+=gold; d['bert_correct_all']+=bert[r['pairID']]==gold
            try: p=compile_sentence(r['sentence1'],r['sentence1_parse']); h=compile_sentence(r['sentence2'],r['sentence2_parse']); proof=prove(p,h)
            except Unsupported as exc: skips[str(exc)]+=1;continue
            if proof['status']=='inconsistent_source': skips['inconsistent_source']+=1;continue
            pred=proof['status']=='entails'
            for d in (counts,c):
                d['covered']+=1;d['correct']+=pred==gold;d['admitted']+=pred;d['false_admissions']+=pred and not gold;d['missed_entailments']+=gold and not pred;d['covered_gold_entails']+=gold;d['bert_correct_covered']+=bert[r['pairID']]==gold
            trace.append((r['pairID'],gold,pred,digest((p,h,proof))))
            if pred!=gold and len(errors)<30: errors.append([r['pairID'],r['subcase'],r['sentence1'],r['sentence2'],gold,pred])
    return dict(counts=dict(counts),subcases={k:dict(v) for k,v in cases.items()},skips=dict(skips),error_examples=errors,trace_sha256=digest(trace),dataset_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),bert_sha256=hashlib.sha256(Path(bert_path).read_bytes()).hexdigest())

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('hans');p.add_argument('bert');a=p.parse_args()
    print(json.dumps(evaluate(a.hans,a.bert),indent=2,sort_keys=True))
