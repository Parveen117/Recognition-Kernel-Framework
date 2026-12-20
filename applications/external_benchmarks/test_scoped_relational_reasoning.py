import unittest
from copy import deepcopy
from scoped_relational_reasoning import atom,both,prove,question_gate,compile_sentence,Unsupported
from signed_rule_recognition import closure,verify,state

class ScopeControls(unittest.TestCase):
    def setUp(self):
        self.a=atom('event','doctor','advised','patient')
        self.b=atom('event','patient','advised','doctor')
    def test_role_reversal_has_countermodel(self):
        r=prove(self.a,self.b)
        self.assertEqual(r['status'],'underdetermined')
        self.assertIsNotNone(r['countermodel'])
    def test_conditional_does_not_assert_either_branch(self):
        p=('or',('not',self.a),self.b)
        self.assertEqual(prove(p,self.a)['status'],'underdetermined')
        self.assertEqual(prove(p,self.b)['status'],'underdetermined')
        self.assertEqual(prove(both(p,self.a),self.b)['status'],'entails')
    def test_or_versus_and(self):
        self.assertEqual(prove(('or',self.a,self.b),self.a)['status'],'underdetermined')
        self.assertEqual(prove(both(self.a,self.b),self.a)['status'],'entails')
    def test_explicit_negation(self):
        self.assertEqual(prove(('not',self.a),self.a)['status'],'refutes')
    def test_no_vacuous_entailment(self):
        self.assertEqual(prove(both(self.a,('not',self.a)),self.b)['status'],'inconsistent_source')
    def test_prompt_is_not_evidence(self):
        self.assertEqual(question_gate(self.a,[('q','prompt',self.a)],['archive'])['action'],'review')
        self.assertEqual(question_gate(self.a,[],['archive'])['state'],'neither')
    def test_cross_source_conflict(self):
        x=[('p','archive',self.a),('n','archive',('not',self.a))]
        self.assertEqual(question_gate(self.a,x,['archive'])['state'],'both')
        self.assertEqual(question_gate(self.b,x,['archive'])['state'],'neither')
        self.assertEqual(question_gate(self.a,x,['archive']),question_gate(self.a,reversed(x),['archive']))
    def test_elision_blocks_commit(self):
        self.assertEqual(question_gate(self.a,[('p','archive',self.a),('lost','archive',None)],['archive'])['action'],'review')
    def test_scope_before(self):
        p='(ROOT (S (SBAR (IN Before) (S (NP (DT the) (NN doctor)) (VP (VBD arrived)))) (, ,) (S (NP (DT the) (NN patient)) (VP (VBD left))) (. .)))'
        e=compile_sentence('Before the doctor arrived , the patient left .',p)
        self.assertEqual(prove(e,atom('event','doctor','arrived',''))['status'],'underdetermined')
        self.assertEqual(prove(e,atom('event','patient','left',''))['status'],'entails')
    def test_parse_alignment(self):
        with self.assertRaises(Unsupported): compile_sentence('unrelated text','(ROOT (S (NP (DT The) (NN doctor)) (VP (VBD arrived)) (. .)))')

def L(s,o,p='+'): return dict(subject=s,relation='is',object=o,polarity=p)
def F(i,s,o,p='+'): return dict(id=i,**L(s,o,p))
def R(i,ps,c): return dict(id=i,premises=ps,conclusion=c)

class SignedControls(unittest.TestCase):
    def test_multistep_and_replay(self):
        facts=[F('f','doctor','calm')]
        rules=[R('r1',[L('someone','calm')],L('someone','ready')),R('r2',[L('someone','ready')],L('someone','safe'))]
        k,s=closure(facts,rules)
        self.assertEqual(state(L('doctor','safe'),k),'support_only')
        self.assertTrue(verify(facts,rules,s))
        self.assertFalse(verify(facts,rules,s[:-1]))
        bad=deepcopy(s);bad[-1]['rule']='r1'
        self.assertFalse(verify(facts,rules,bad))
        self.assertTrue(verify(facts,rules,json_roundtrip(s)))
    def test_no_closed_world_negation(self):
        self.assertEqual(state(L('doctor','ready','-'),closure([F('f','doctor','calm')],[])[0]),'neither')
    def test_conflict_preserved_and_local(self):
        facts=[F('p','doctor','calm'),F('n','doctor','calm','-')]
        k,s=closure(facts,[])
        self.assertEqual(state(L('doctor','calm'),k),'both')
        self.assertEqual(state(L('doctor','ready'),k),'neither')
        self.assertTrue(verify(facts,[],s))
    def test_negative_premise_explicit(self):
        r=[R('r',[L('someone','ready','~')],L('someone','calm'))]
        self.assertEqual(state(L('doctor','calm'),closure([F('f','doctor','busy')],r)[0]),'neither')
        self.assertEqual(state(L('doctor','calm'),closure([F('f','doctor','ready','-')],r)[0]),'support_only')
    def test_cycle_cannot_self_bootstrap(self):
        r=[R('r1',[L('someone','ready')],L('someone','calm')),R('r2',[L('someone','calm')],L('someone','ready'))]
        k,s=closure([F('f','doctor','busy')],r)
        self.assertEqual(state(L('doctor','calm'),k),'neither')
        self.assertTrue(verify([F('f','doctor','busy')],r,s))
    def test_reject_duplicate_ids(self):
        with self.assertRaises(ValueError): closure([F('f','doctor','calm'),F('f','patient','calm')],[])
def json_roundtrip(x):
    import json
    return json.loads(json.dumps(x))
if __name__=='__main__': unittest.main()
