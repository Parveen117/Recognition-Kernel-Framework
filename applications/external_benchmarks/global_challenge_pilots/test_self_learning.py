from datetime import date, timedelta
from unittest import TestCase, main
import json

import self_learning as s


class ContextLearnerTests(TestCase):
    def setUp(self):
        self.cfg = json.loads(s.PROTOCOL.read_text())
        self.spec = {"horizon": 3, "cadence": "day", "metric": "MAE",
                     "development_start": "2000-01-21", "holdout_start": "2000-02-15"}
        self.times = [(date(2000,1,1)+timedelta(days=i)).isoformat() for i in range(65)]
        self.y = [((i%9)-4)*1000 for i in range(65)]

    def test_zero_reading_and_conditional_relation(self):
        learner = s.Learner("trend",10,1,16)
        # In rising and falling regimes, different forecast connections work.
        up = s.Record(0,1,("up","phase",("up","phase")), (0,100,0,0,0,0,0,0),100,"training")
        down = s.Record(0,1,("down","phase",("down","phase")), (0,100,0,0,0,0,0,0),0,"training")
        for _ in range(100):
            learner.update(up,"MAE")
            learner.update(down,"MAE")
        self.assertEqual(learner.predict(up),100)
        self.assertEqual(learner.predict(down),0)
        self.assertEqual(learner.predict(up,0),up.forecasts[0])
        self.assertEqual(learner.predict(down,0),down.forecasts[0])

    def test_checkpoint_restores_exact_continuation(self):
        model=s.Learner("joint",10,3,16)
        rows=s.records(self.times,self.y,self.spec)
        for row in rows[:20]:
            model.update(row,"MAE")
        digest=s.base.digest(model.state())
        serialized=json.loads(s.base.canonical(model.state()))
        restored=s.restore(serialized,digest)
        for row in rows[20:40]:
            self.assertEqual(model.predict(row),restored.predict(row))
            model.update(row,"MAE")
            restored.update(row,"MAE")
        self.assertEqual(s.base.digest(model.state()),s.base.digest(restored.state()))
        with self.assertRaises(ValueError):
            s.restore(serialized,"0"*64)

    def test_missing_record_does_not_learn(self):
        learner = s.Learner("joint",10,1,16)
        missing = s.Record(0,1,("up","phase",("up","phase")),(0,)*8,None,"training")
        learner.update(missing,"MAE")
        self.assertEqual(learner.updates,0)
        self.assertIsNone(learner.global_state)
        missing_origin = missing._replace(observed=100,forecasts=(None,)*8)
        learner.update(missing_origin,"MAE")
        self.assertEqual(learner.updates,0)
        self.assertIsNone(learner.predict(missing_origin))

    def test_future_values_cannot_change_origin_context_or_experts(self):
        baseline = s.records(self.times,self.y,self.spec)
        for i in [0,5,20,39]:
            changed = self.y[:i+1]+[999999]*(len(self.y)-i-1)
            second = s.records(self.times,changed,self.spec)
            self.assertEqual(baseline[i].context,second[i].context)
            self.assertEqual(baseline[i].forecasts,second[i].forecasts)

    def test_issue_boundary_purges_overlapping_development_outcomes(self):
        r = s.records(self.times,self.y,self.spec)
        sel = s.fit_configuration(r,self.spec,self.cfg)
        start = sel["first_holdout_origin_position"]
        # Values at and after the first holdout issue cannot choose the model.
        changed = self.y[:start]+[888888]*(len(self.y)-start)
        changed_r = s.records(self.times,changed,self.spec)
        self.assertEqual(sel,s.fit_configuration(changed_r,self.spec,self.cfg))
        self.assertGreater(sel["development_purged_at_issue_boundary"],0)

    def test_frozen_checkpoints_and_same_cohort(self):
        r = s.records(self.times,self.y,self.spec)
        sel = s.fit_configuration(r,self.spec,self.cfg)
        first = s.evaluate(r,self.spec,self.cfg,sel)
        start = sel["first_holdout_origin_position"]
        changed = self.y[:start+1]+[888888]*(len(self.y)-start-1)
        second = s.evaluate(s.records(self.times,changed,self.spec),self.spec,self.cfg,sel)
        self.assertEqual(first["frozen_checkpoints"],second["frozen_checkpoints"])
        self.assertEqual(first["paired"], first["planned"])
        self.assertNotEqual(first["record_sha256"],second["record_sha256"])
        counts = [first["frozen_checkpoints"][str(p)]["state"]["updates"] for p in (25,50,100)]
        self.assertLess(counts[0],counts[1])
        self.assertLess(counts[1],counts[2])

    def test_cold_state_only_updates_after_holdout_issued(self):
        r = s.records(self.times,self.y,self.spec)
        sel = s.fit_configuration(r,self.spec,self.cfg)
        result = s.evaluate(r,self.spec,self.cfg,sel)
        self.assertEqual(result["cold_online_updates"],result["planned"]-self.spec["horizon"])
        self.assertEqual(result["loss_denominator"],1000*result["paired"])


if __name__ == "__main__":
    main()
