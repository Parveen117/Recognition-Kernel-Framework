"""Synthetic controls for retained order, calibration, coverage and causality."""
import unittest

import numpy as np
from threadpoolctl import threadpool_limits

from archive import calendar
from compare import MODELS, PLAN, panel, report, simulate
from learner import PAIRS, PERSIST
from repair import Repair, design, supported_fraction, weekday_change


def order_witness():
    a = [(i, True, 10, 0 if i < 14 else 10, 100) for i in range(28)]
    b = [(i, True, 10, 10 if i < 14 else 0, 100) for i in range(28)]
    return a, b


class RepairControls(unittest.TestCase):
    def test_same_totals_opposite_recent_evidence(self):
        a, b = order_witness()
        def losses(r):
            return [sum(abs(x-y) for _, _, _, y, _ in r) for x in (0, 10)]
        self.assertEqual(losses(a), losses(b))
        self.assertEqual(losses(a), [140, 140])
        for ordered, expected in ((False, [1, 1]), (True, [1, 0])):
            self.assertEqual([supported_fraction(s, 28, True, ordered) for s in (a, b)], expected)

    def test_weighted_median_objective(self):
        rng = np.random.default_rng(17)
        for _ in range(30):
            votes = [(i, i%3 != 0, int(rng.integers(-20, 21)), int(rng.integers(-20, 21)), 100)
                     for i in range(100)]
            best = supported_fraction(votes, 100, True)
            def loss(a):
                total = 0.05*abs(1-a)
                for t, match, d, y, scale in votes:
                    if 100-t <= 84:
                        total += (1+int(match))*2**(-(99-t)/28)*abs(y-a*d)/scale
                return total
            vertices = [0, 1]+[y/d for _, _, d, y, _ in votes if d and 0 < y/d < 1]
            self.assertAlmostEqual(loss(best), min(loss(a) for a in vertices), places=11)
        with self.assertRaises(ValueError):
            supported_fraction([(8, False, 3, 2, 10)], 8, False)

    def test_complete_pair_geometry(self):
        z = np.array([3, 8, 1, 9, 4, 6, 7, 5, 3, 4, 8, 9, 3, 1])
        x, scale = design(z.tolist(), 2)
        pair_energy = sum((int(z[i-1])-int(z[j-1]))**2 for i, j in PAIRS)
        self.assertAlmostEqual(14*float(x[:14] @ x[:14])*scale**2, pair_energy)
        self.assertEqual(x[14:].tolist(), [0, 0, 1, 0, 0, 0, 0])

    def test_rolling_observation_and_gap(self):
        state = Repair()
        history = list(range(100, 310))
        self.assertEqual(weekday_change(history), 1)
        history[-3] = None
        pred, info = state.issue(history)
        self.assertEqual(info["status"], "weekday_or_persistence")
        self.assertEqual(pred["v2"], 310)
        with self.assertRaises(ValueError):
            state.issue(history)
        state.settle(None)
        self.assertFalse(state.records)
        with self.assertRaises(ValueError):
            state.issue(history)
        self.assertIsNone(state.issue(history+[None])[0])
        state.settle(100)
        self.assertFalse(state.records)

    def test_suffix_and_abstention(self):
        dates = calendar("2021-01-01", "2022-02-12")
        y = [100000+(i%7)*3000+((i*5)%17)*300 for i in range(len(dates))]
        y[-6] = None
        spec = PLAN["panels"]["india"]
        a = simulate(dates, y, spec, PERSIST)
        b = simulate(dates, y[:-14]+[999000]*14, spec, PERSIST)
        self.assertEqual(a[0], b[0])
        self.assertEqual([r for r, _ in a[1][:-13]], [r for r, _ in b[1][:-13]])
        self.assertNotEqual(a[1][-13][0], b[1][-13][0])
        packet, _ = report(*a)
        self.assertEqual([packet[k] for k in ("planned", "issued", "missing_truth", "paired")],
                         [42, 41, 1, 40])

    def test_joint_decision(self):
        m = np.full((300, len(MODELS)), 2000.0)
        m[:, 0] = 1000
        n = m.copy()
        n[10:13] = np.nan
        m[20:23] = np.nan
        trial = panel([m, n])
        self.assertTrue(trial["passed"])
        self.assertEqual(trial["common_days"], 294)
        self.assertEqual(trial["v2_minus_control"]["ridge"]["ci95"], [-1, -1])
        for key in ("ridge", "v1"):
            bad = m.copy()
            bad[:, MODELS.index(key)] = 1000
            self.assertFalse(panel([bad])["passed"])
        n[:20] = np.nan
        self.assertFalse(panel([m, n])["passed"])


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        unittest.main()
