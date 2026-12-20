import tempfile
import json, unittest
from pathlib import Path
from question_audit_crepe import features,load, qfeatures
class Controls(unittest.TestCase):
    def test_cue_states(self):
        q="Why does silicon conduct electricity?"
        self.assertEqual(features(q,["Silicon does conduct electricity."])[-4:],[1,0,0,0])
        self.assertEqual(features(q,["Silicon does not conduct electricity."])[-4:],[0,1,0,0])
        self.assertEqual(features(q,["Silicon does conduct electricity.","Silicon does not conduct electricity."])[-4:],[0,0,1,0])
        self.assertEqual(features(q,["Mountains rise above valleys."])[-4:],[0,0,0,1])
        self.assertEqual(features("Why?",[])[-4:],[0,0,0,1])
    def test_gold_ignored(self):
        a={"id":"x","question":"Why is the moon bright?","passages":["The moon reflects sunlight."],"labels":["normal"]}
        b=dict(a,comment="irrelevant",presuppositions=["gold"],corrections=["gold"],raw_labels=["gold"])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a";p.write_text(json.dumps(a)+"\n");x=load(p)
            p.write_text(json.dumps(b)+"\n");self.assertEqual(x,load(p))
    def test_scope_cue_changes(self):
        self.assertNotEqual(qfeatures("Why is the moon bright?"),qfeatures("If the moon is bright?"))
        self.assertNotEqual(features("Why does silicon conduct electricity?",["Silicon does conduct electricity."]),features("Why does silicon conduct electricity?",["Silicon does not conduct electricity."]))
if __name__=="__main__":unittest.main()
