import unittest
from pathlib import Path
from sdk.paninian_knowledge import build_index
from sdk.paninian_knowledge_receipt import bind
from sdk.paninian_knowledge_iel import export_links,verify_links
from covariant.knowledge_receipt import evaluate,replay

class KnowledgeIELTest(unittest.TestCase):
    def test_roundtrip(self):
        index=build_index(Path(__file__).resolve().parents[1]/"research"/"panini_grammar")
        observation={"status":"licensed"}
        receipt=bind(index,observation,[1001])
        links=[(observation,receipt,"peer","one")]
        cert=export_links(index,links,evaluate=evaluate,authorize=lambda _:True)
        self.assertEqual(verify_links(index,links,cert,cert["head"],replay=replay,evaluate=evaluate,authorize=lambda _:True),cert)
        with self.assertRaises(ValueError):
            verify_links(index,links,cert,cert["head"],replay=replay,evaluate=evaluate,authorize=lambda _:False)
        with self.assertRaises(ValueError):
            verify_links(index,[(dict(observation,status="rejected"),receipt,"peer","one")],cert,cert["head"],replay=replay,evaluate=evaluate,authorize=lambda _:True)

    def test_cycle_commitment(self):
        from sdk.rkl_paninian_cognitive import PaninianCognitive
        index=build_index(Path(__file__).resolve().parents[1]/"research"/"panini_grammar")
        c=PaninianCognitive.__new__(PaninianCognitive)
        obs={"schema":"cognitive-cycle-memory/1","result":{"status":"HOLD"}}
        memory={"observation":obs,"receipt":bind(index,obs,[1001])}
        cert=c.export_cognitive_memory(index,memory,"peer","cycle",evaluate=evaluate,authorize=lambda _:True)
        self.assertEqual(c.verify_cognitive_memory(index,memory,"peer","cycle",cert,cert["head"],replay=replay,evaluate=evaluate,authorize=lambda _:True),cert)
        with self.assertRaises(ValueError):
            c.verify_cognitive_memory(index,memory,"peer","cycle",cert,"0"*64,replay=replay,evaluate=evaluate,authorize=lambda _:True)
