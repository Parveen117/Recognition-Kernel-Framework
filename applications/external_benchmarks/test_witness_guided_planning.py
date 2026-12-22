"""Independent finite-budget feasibility and witness checks."""
import json
import unittest
from functools import cache
from pathlib import Path

from witness_guided_planning import cases, solve, build_certificate

def feasible(case, budget):
    """Decision procedure separate from cost-minimizing policy construction."""
    rows, targets, costs = case["readings"], case["targets"], case["costs"]
    compatible = frozenset(i for i, row in enumerate(rows)
                           if all(row[p] == v for p, v in case["observed"].items()))
    if not compatible:
        return False

    @cache
    def visit(ids, available, remaining):
        if len({targets[i] for i in ids}) == 1:
            return True
        if remaining <= 0:
            return False
        for p in sorted(available):
            if costs[p] > remaining:
                continue
            values = {rows[i][p] for i in ids}
            if len(values) <= 1:
                continue
            if all(visit(frozenset(i for i in ids if rows[i][p] == value),
                         available - {p}, remaining - costs[p]) for value in values):
                return True
        return False

    return visit(compatible, frozenset(costs) - set(case["observed"]), budget)

class WitnessPlanningTests(unittest.TestCase):
    def test_exact_budget_and_witness_validity_all_cases(self):
        fixed, generated = cases()
        for case in fixed + generated:
            with self.subTest(case=case["name"]):
                result = solve(case, True)
                cost = result["cost"]
                if cost is None:
                    self.assertFalse(feasible(case, sum(case["costs"].values())))
                else:
                    self.assertTrue(feasible(case, cost))
                    self.assertFalse(feasible(case, cost - 1) if cost > 0 else False)
                for p, witnesses in result["root_witnesses"].items():
                    rows, targets = case["readings"], case["targets"]
                    ids = {i for i,r in enumerate(rows)
                           if all(r[q] == v for q,v in case["observed"].items())}
                    self.assertEqual(set(map(int, witnesses)), ids)
                    for i, j in witnesses.items():
                        i = int(i)
                        self.assertIn(j, ids)
                        self.assertNotEqual(targets[i], targets[j])
                        self.assertEqual({p}, {q for q in case["costs"] if rows[i][q] != rows[j][q]})

    def test_certificate_exact_replay_and_tamper(self):
        actual = build_certificate()
        stored = json.loads(Path(__file__).with_name("witness_guided_certificate.json").read_text())
        self.assertEqual(stored, actual)
        stored["fixed"][2]["guided"]["splitting_alternatives"] -= 1
        self.assertNotEqual(stored, actual)

    def test_no_universal_cut_does_not_force_a_choice(self):
        fixed, _ = cases()
        result = solve(next(c for c in fixed if c["name"] == "conditional-route"), True)
        self.assertEqual([], result["root_forced"])
        self.assertEqual(3, result["cost"])

if __name__ == "__main__":
    unittest.main()
