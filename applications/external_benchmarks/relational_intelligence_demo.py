"""Dependency-free, synthetic walkthrough; no external data or model required.

Run from anywhere: python3.12 relational_intelligence_demo.py [--json]
The displayed natural-language question is intentionally mapped to a typed
claim by the example author; this demo does not claim automatic question parsing.
"""
from __future__ import annotations
import argparse
import json
from four_corner_recognition import digest
from scoped_relational_reasoning import atom, both, prove, question_gate
from signed_rule_recognition import closure, state, verify

def demo():
    # Data are deliberately invented. A causal claim is not established by
    # observing a trip and an outage separately, or by a question asserting it.
    cause=atom('causal','feeder_trip','causes','outage')
    trip=atom('event','feeder_trip','occurred')
    outage=atom('event','outage','occurred')
    observations=('obs','operator_log',both(trip,outage))
    investigation=('support','investigation',cause)
    disagreement=('refutation','independent_review',('not',cause))
    allow={'operator_log','investigation','independent_review'}
    scenarios=[
        ('co-occurrence only',[observations]),
        ('explicit support',[observations,investigation]),
        ('explicit refutation',[observations,disagreement]),
        ('conflicting reports',[observations,investigation,disagreement]),
        ('conflicting record unavailable',[observations,investigation,('refutation','independent_review',None)]),
        ('prompt assertion only',[('prompt','prompt',cause)]),
    ]
    decisions=[{'scenario':name,**question_gate(cause,records,allow)} for name,records in scenarios]
    # Separate data layer: prove only a declared notification rule.
    def literal(subj,obj,polarity='+'):
        return dict(subject=subj,relation='is',object=obj,polarity=polarity)
    facts=[dict(id='F1',**literal('feeder_A','overloaded')),
           dict(id='F2',**literal('feeder_A','monitored'))]
    rules=[dict(id='R1',premises=[literal('something','overloaded'),literal('something','monitored')],conclusion=literal('something','alert_candidate')),
           dict(id='R2',premises=[literal('something','alert_candidate')],conclusion=literal('something','review_required'))]
    q=literal('feeder_A','review_required')
    known,steps=closure(facts,rules)
    replay=verify(facts,rules,steps)
    if not replay: raise RuntimeError('synthetic proof replay failed')
    record=dict(evidence_type='synthetic_demo',question='Why did the feeder trip cause the outage?',
                typed_claim=cause,decisions=decisions,
                co_occurrence_countermodel=prove(both(trip,outage),cause),
                signed_rule_demo=dict(facts=facts,rules=rules,query=q,state=state(q,known),steps=steps,replay=replay))
    return dict(record,sha256=digest(record))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--json',action='store_true')
    args=p.parse_args()
    r=demo()
    if args.json:
        print(json.dumps(r,indent=2,sort_keys=True))
        return
    print('RELATIONAL INTELLIGENCE | synthetic demonstration')
    print('Question:',r['question'])
    print('The question is not evidence. Co-occurrence does not establish causation.')
    for row in r['decisions']:
        print(f"{row['scenario']:32s} {row['state']:14s} -> {row['action']}")
    print('Countermodel for co-occurrence:',r['co_occurrence_countermodel']['status'])
    print('Declared notification rule:',r['signed_rule_demo']['state'],
          '| replay:',r['signed_rule_demo']['replay'])
    print('Record SHA-256:',r['sha256'])
    print('Scope: synthetic typed examples; no grid deployment or free-text causal inference.')

if __name__=='__main__':
    main()
