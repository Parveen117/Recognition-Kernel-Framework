import unittest
import json
from four_corner_recognition import digest
from relational_intelligence_demo import demo
from signed_rule_recognition import verify

class DemoControls(unittest.TestCase):
    def test_causal_claim_is_not_premise(self):
        r=demo()
        self.assertEqual([x['state'] for x in r['decisions']],
                         ['neither','support_only','refute_only','both','support_only','neither'])
        self.assertEqual([x['action'] for x in r['decisions']],
                         ['ask_for_evidence','admit','challenge_presupposition','review','review','review'])
        self.assertIsNotNone(r['co_occurrence_countermodel']['countermodel'])
    def test_replay_and_hash(self):
        r=demo()
        sha=r.pop('sha256')
        self.assertEqual(digest(r),sha)
        s=json.loads(json.dumps(r['signed_rule_demo']))
        self.assertEqual(s['state'],'support_only')
        self.assertTrue(verify(s['facts'],s['rules'],s['steps']))
        self.assertFalse(verify(s['facts'],s['rules'],s['steps'][:-1]))
if __name__=='__main__': unittest.main()
