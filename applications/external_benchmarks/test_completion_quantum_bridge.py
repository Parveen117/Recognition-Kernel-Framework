import json
import tempfile
import unittest
from pathlib import Path
from recognition_completion import digest
from completion_quantum_bridge import bridge

class BridgeControls(unittest.TestCase):
    def fixture(self):
        body={"schema":"nrqc-relational-observer-v1","evidence_class":"LOCAL_IDEAL_CALCULATION","hardware_job_id":None,
              "native_reference_revision":"synthetic-test","query_pool":["Z","X"],"experiments":[
                  {"width":2,"signatures":{"0":{"Z":["0","0"],"X":["1","0"]},"1":{"Z":["0","0"],"X":["-1","0"]}},
                   "minimum_separators":{"minimum":1},"adaptive_query_count":2}]}
        return dict(body,certificate_sha256=digest(body))
    def run_fixture(self,a):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.json";p.write_text(json.dumps(a))
            return bridge(p)
    def test_scoped_bridge(self):
        self.assertEqual(self.run_fixture(self.fixture())["results"][0]["static"],1)
    def test_hash_and_rehashed_minimality(self):
        a=self.fixture();a["experiments"][0]["minimum_separators"]["minimum"]=0
        with self.assertRaises(ValueError):self.run_fixture(a)
        a["certificate_sha256"]=digest({k:v for k,v in a.items() if k!="certificate_sha256"})
        with self.assertRaises(ValueError):self.run_fixture(a)
if __name__=="__main__":unittest.main()
