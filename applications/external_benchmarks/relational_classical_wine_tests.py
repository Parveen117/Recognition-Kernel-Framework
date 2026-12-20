import tempfile
import unittest
from pathlib import Path
import numpy as np
from relational_classical_wine import (
    train_bins, transform, predict_tree, predict_static, greedy, score, run
)

class Controls(unittest.TestCase):
    def test_train_only_transform(self):
        train=np.array([[0.0],[1.0],[2.0]])
        b=train_bins(train)
        before=transform(train,b).tolist()
        _=transform(np.array([[-100.0],[100.0]]),b)
        self.assertEqual(transform(train,b).tolist(),before)
        self.assertEqual(before,[[0],[1],[2]])
    def test_unseen_branch_abstains_and_query_count(self):
        tree={"probe":"a","branches":{"0":{"target":"0"},
                                    "1":{"probe":"b","branches":{"0":{"target":"1"}}}}}
        seen=[]
        def read(p):
            seen.append(p)
            return {"a":"1","b":"2"}[p]
        self.assertEqual(predict_tree(tree,read),(None,[["a","1"],["b","2"]]))
        self.assertEqual(seen,["a","b"])
    def test_greedy_stops_on_pure_node(self):
        worlds=[{"target":"a","readings":{"p":"0","q":"0"}},
                {"target":"b","readings":{"p":"1","q":"0"}}]
        tree=greedy(worlds,["p","q"])
        self.assertEqual(predict_tree(tree,lambda p:"0"),("a",[["p","0"]]))
    def test_exact_conflicting_worlds_abstain(self):
        worlds=[{"target":"a","readings":{"p":"0"}},
                {"target":"b","readings":{"p":"0"}}]
        self.assertEqual(predict_static(worlds,["p"],lambda p:"0"),(None,[["p","0"]]))
        self.assertEqual(predict_static(worlds,["p"],lambda p:"1"),(None,[["p","1"]]))
    def test_score_never_counts_abstention_as_correct(self):
        rows=[{"prediction":"a","target":"a","queries":1},
              {"prediction":None,"target":"a","queries":2},
              {"prediction":"b","target":"a","queries":2}]
        r=score(rows)
        self.assertEqual((r["correct"],r["wrong"],r["admitted"],r["query_count"]),(1,1,2,5))
    def test_dataset_hash_guard(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x";p.write_bytes(b"1,2\n")
            with self.assertRaises(ValueError):run(p)

if __name__=="__main__":unittest.main()
