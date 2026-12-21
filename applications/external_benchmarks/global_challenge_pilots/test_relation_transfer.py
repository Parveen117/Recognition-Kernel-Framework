from datetime import date,timedelta
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import relation_transfer as r
import self_learning as prior


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.cfg=json.loads(r.PROTOCOL.read_text())
        self.spec={"horizon":1,"cadence":"day","metric":"MAE","development_start":"2000-01-01",
                   "holdout_start":"2000-01-01"}
        self.times=[(date(2000,1,1)+timedelta(days=i)).isoformat() for i in range(100)]
        self.values=[10000+300*(i%7)+100*(i%13) for i in range(100)]
        self.selection={"global_config":("global",10,1),"context_config":("weekday",10,1),
                        "static_expert":"season_short"}
        self.sg=r.state_for(self.selection["global_config"],self.cfg)
        self.sc=r.state_for(self.selection["context_config"],self.cfg)
        for row in prior.records(self.times,self.values,self.spec)[:35]:
            self.sg.update(row)
            self.sc.update(row)

    def test_rank_affine_invariance_and_ties(self):
        forecasts=(5,5,8,10,12,14,18,21)
        first=r.ranks(forecasts,10)
        self.assertEqual(first,r.ranks(tuple(7*x+93 for x in forecasts),163))
        self.assertEqual(first[0],first[1])
        self.assertEqual(first[3],0)

    def test_zero_transfer_specializes_to_local_and_source_unchanged(self):
        cold=r.state_for(self.selection["context_config"],self.cfg)
        rows=prior.records(self.times,self.values,self.spec)
        before=r.base.digest(self.sc.state())
        for i,row in enumerate(rows):
            if i:
                cold.update(rows[i-1])
            self.assertEqual(cold.predict(row,self.sc,0),cold.predict(row))
            cold.predict(row,self.sc,32)
        self.assertEqual(before,r.base.digest(self.sc.state()))

    def test_frozen_source_has_no_target_updates(self):
        rows=prior.records(self.times,self.values,self.spec)
        before=r.base.digest(self.sc.state())
        first=r.score_target(rows,self.cfg,self.selection,self.sg,self.sc,trace=True)
        second=r.score_target(rows,self.cfg,self.selection,self.sg,self.sc)
        self.assertEqual(first["source_context_state_sha256"],before)
        self.assertEqual(second["source_context_state_sha256"],before)
        self.assertEqual(first["record_sha256"],second["record_sha256"])
        self.assertEqual(first["matured_target_updates"],len(rows)-1)
        self.assertEqual(first["trace"][0][5]["transfer_warm"],first["trace"][0][5]["source_context_frozen"])

    def test_target_suffix_cannot_change_prior_predictions_or_gate(self):
        cutoff=60
        rows=prior.records(self.times,self.values,self.spec)
        altered=prior.records(self.times,self.values[:cutoff]+[999999]*(len(self.values)-cutoff),self.spec)
        a=r.score_target(rows,self.cfg,self.selection,self.sg,self.sc,trace=True)["trace"]
        b=r.score_target(altered,self.cfg,self.selection,self.sg,self.sc,trace=True)["trace"]
        for first,second in zip(a[:cutoff],b[:cutoff],strict=True):
            self.assertEqual(first[5:],second[5:])

    def test_missing_day_and_complete_interval_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            p=folder/"x.csv"
            rows=["datetime,value"]+[f"2000-01-01T{h:02}:00:00+00:00,10" for h in range(24)]
            rows+=["2000-01-02T00:00:00+00:00,50"]
            p.write_text("\n".join(rows)+"\n")
            spec={"id":"x","filename":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),
                  "timestamp_column":"datetime","reading_column":"value","interval_minutes":60,
                  "start":"2000-01-01","end_exclusive":"2000-01-04"}
            times,y=r.read_target(folder,spec)
            self.assertEqual(times,["2000-01-01","2000-01-02","2000-01-03"])
            self.assertEqual(y,[10000,None,None])
            p.write_text(p.read_text()+"2000-01-03T00:00:00+00:00,99\n")
            with self.assertRaisesRegex(ValueError,"source hash mismatch"):
                r.read_target(folder,spec)

    def test_missing_outcome_does_not_change_training_state(self):
        rows=prior.records(self.times,self.values,self.spec)
        state=r.state_for(self.selection["context_config"],self.cfg)
        state.update(rows[0]._replace(observed=None))
        self.assertEqual(state.updates,0)
        missing=rows[0]._replace(forecasts=(None,)*8)
        state.update(missing)
        self.assertEqual(state.updates,0)
        self.assertIsNone(state.predict(missing,self.sc,32))

    def test_full_cohort_and_prefixes(self):
        values=self.values[:]
        values[5]=None
        values[95]=None
        rows=prior.records(self.times,values,self.spec)
        scores=r.score_target(rows,self.cfg,self.selection,self.sg,self.sc)["windows"]
        for k,expected in (("30",30),("90",90),("all",99)):
            s=scores[k]
            self.assertEqual(s["planned"],expected)
            self.assertEqual(s["planned"],s["paired"]+s["missing_origin"]+s["missing_outcome"])
            self.assertEqual(s["loss_denominator"],s["paired"]*1000)


if __name__=="__main__":
    unittest.main()
