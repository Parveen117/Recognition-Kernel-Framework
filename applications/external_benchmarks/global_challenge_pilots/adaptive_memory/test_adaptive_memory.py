"""Deterministic synthetic controls. No network or archives needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from threadpoolctl import threadpool_limits

from archive import add, calendar, verify, digest
from learner import PAIRS, PERSIST, WEEK, Trial, Rule, decide, discover, features, examples
from replay import check, replay_site, summarize, panel, MODELS


def signal(length):
    return [120000+(i%7)*3000+((i*5)%17)*300 for i in range(length)]


class Controls(unittest.TestCase):
    def test_recover_a_lag_relation_absent_from_weekly_bank(self):
        rng = np.random.default_rng(13)
        x = np.stack([features(row)[0] for row in rng.integers(100, 200, size=(168, 14)).tolist()])
        j = PAIRS.index((3, 11))
        fitted = discover(x, 0.625*x[:, j])
        self.assertEqual(len(fitted.terms), 1)
        self.assertEqual(fitted.terms[0][0], j)
        self.assertAlmostEqual(fitted.terms[0][1], 0.625)
        self.assertEqual(discover(x, np.zeros(168)), WEEK)
        self.assertIsNone(discover(x[:83], np.zeros(83)))

    def test_anchor_collision(self):
        rule = Rule("learned", ((PAIRS.index((3, 11)), 0.5),))
        a = [100]*14
        b = a.copy()
        b[-3] += 20
        self.assertEqual(WEEK.level(a, features(a)), WEEK.level(b, features(b)))
        self.assertEqual([rule.level(y, features(y)) for y in (a, b)], [100, 110])

    def test_threshold_and_fallback(self):
        new = Rule("learned", ((0, 0.5),))
        self.assertEqual(decide(WEEK, new, [1000, 999, 1000, 990], 21)[0], new)
        self.assertEqual(decide(WEEK, new, [1000, 999, 1000, 991], 21)[0], WEEK)
        self.assertEqual(decide(WEEK, new, [1000, 80, 1000, 0], 20)[0], WEEK)
        self.assertEqual(decide(new, WEEK, [100, 90, 90, 90], 28)[0], PERSIST)
        self.assertEqual(decide(new, WEEK, [0]*4, 28)[0], new)

    def test_issue_then_settle_once(self):
        trial = Trial(WEEK)
        h = signal(250)
        with self.assertRaises(RuntimeError):
            trial.settle(1)
        for i in range(28):
            _, _, event = trial.issue(h, h[-1])
            self.assertEqual(trial.active, PERSIST)
            self.assertEqual(event is not None, i == 0)
            with self.assertRaises(RuntimeError):
                trial.issue(h, h[-1])
            actual = h[-7]
            trial.settle(actual)
            h.append(actual)
        _, _, event = trial.issue(h, h[-1])
        self.assertEqual(event["paired"], 28)
        self.assertEqual(event["losses"][2], 0)
        self.assertEqual(trial.active, WEEK)

    def test_missing_origin_lag_and_outcome(self):
        trial = Trial(WEEK)
        h = signal(250)
        h[-2] = None
        pred, status, _ = trial.issue(h, h[-1])
        self.assertEqual(status, "incomplete_lags")
        self.assertEqual(pred["immediate"], h[-1])
        trial.settle(1000)
        self.assertEqual(trial.count, 1)
        self.assertFalse(trial.online.any())
        h = signal(251)
        trial.issue(h, h[-1])
        trial.settle(None)
        self.assertEqual(trial.count, 1)
        self.assertFalse(trial.online.any())
        pred, status, _ = trial.issue(h+[None], None)
        self.assertEqual((pred, status), (None, "request_origin"))
        trial.settle(1)
        self.assertEqual(trial.count, 1)

    def test_future_suffix_cannot_change_issue_including_boundary(self):
        dates = calendar("2025-01-01", "2026-02-12")
        values = signal(len(dates))
        frozen = discover(*examples(values[:225]))
        boundary = dates.index("2026-01-29")
        mutated = values[:boundary]+[990000]*(len(values)-boundary)
        config, rows = replay_site(dates, values, frozen)
        second, other = replay_site(dates, mutated, frozen)
        self.assertEqual(config, second)
        self.assertEqual([x for x, _ in rows[:-13]], [x for x, _ in other[:-13]])
        self.assertNotEqual(rows[-14][1], other[-14][1])
        self.assertNotEqual(rows[-13][0], other[-13][0])

    def test_score_denominator_and_joint_resampling(self):
        dates = calendar("2025-01-01", "2026-02-12")
        y = signal(len(dates))
        y[-5] = None
        result, m = summarize(*replay_site(dates, y, WEEK))
        self.assertEqual((result["planned"], result["issued"], result["paired"]), (42, 41, 40))
        panel_result, _ = panel([m, m])
        self.assertEqual(panel_result["common_days"], 40)
        self.assertEqual(panel_result["gated_minus_control"]["boost"]["ci95_mu"],
                         panel([m])[0]["gated_minus_control"]["boost"]["ci95_mu"])
        m = np.full((100, len(MODELS)), 10.0)
        m[:, 0] = 0
        self.assertTrue(panel([m])[1])
        m[:6, :] = np.nan
        self.assertFalse(panel([m])[1])

    def test_bad_sources_and_tamper(self):
        values = {}
        add(values, "2025-01-01", "1.101")
        self.assertEqual(values["2025-01-01"], 1101)
        for day, v in (("2025-01-01", "1"), ("2025-02-29", "1"),
                       ("2025-01-02", "-2"), ("2025-01-03", "Inf")):
            with self.assertRaises(ValueError):
                add(values, day, v)
        with TemporaryDirectory() as path:
            p = Path(path)/"source"
            p.write_bytes(b"original")
            pin = digest(p)
            p.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify(p, pin)
        with self.assertRaises(ValueError):
            check({"paired": 1}, {"paired": 2})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        unittest.main()
