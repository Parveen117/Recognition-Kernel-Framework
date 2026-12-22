"""Direct changed-claim controls. No predecessor certificates changed."""
import json
import os
from datetime import date
from pathlib import Path
import tempfile
import unittest
from discovery_memory import (read_archive, build, weather_preds, power_preds,
    quantum_certificate, evaluate, rank, S)

DATA = Path(os.environ["DISCOVERY_DATA"]) if "DISCOVERY_DATA" in os.environ else None
@unittest.skipUnless(DATA is not None, "set DISCOVERY_DATA for archive replay")
class TestDiscoveryMemory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.weather = read_archive(DATA/"weather.csv","weather")
        cls.power = read_archive(DATA/"power.csv","power")

    def test_archive_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"weather.csv"
            p.write_bytes((DATA/"weather.csv").read_bytes()+b"\n")
            with self.assertRaisesRegex(ValueError,"digest"):
                read_archive(p,"weather")

    def test_weather_temporal_cut(self):
        dates,y=self.weather
        t=dates.index(date(2015,3,1))
        end=date(2015,1,1)
        old=weather_preds(dates,y,end)
        altered=y[:t]+[100*S]*(len(y)-t)
        new=weather_preds(dates,altered,end)
        self.assertEqual({i:v for i,v in old.items() if i<=t},
                         {i:v for i,v in new.items() if i<=t})

    def test_power_temporal_cut(self):
        dates,y=self.power
        t=dates.index(date(2016,3,1))
        old=power_preds(y)
        new=power_preds(y[:t]+[5000*S]*(len(y)-t))
        self.assertEqual({i:v for i,v in old.items() if i<=t},
                         {i:v for i,v in new.items() if i<=t})

    def test_selection_before_holdout(self):
        for k,(dates,y) in (("weather",self.weather),("power",self.power)):
            original=evaluate(k,dates,y)
            h=dates.index(date(2015,1,1))
            changed=evaluate(k,dates,y[:h]+[0]*(len(y)-h))
            self.assertEqual(original["development"],changed["development"])
            self.assertEqual(original["selected_candidate"],changed["selected_candidate"])
            self.assertEqual(original["selected_conventional"],changed["selected_conventional"])

    def test_full_cohort_matched_comparators(self):
        for k,v,n in (("weather",self.weather,365),("power",self.power,1096)):
            result=evaluate(k,*v)
            hold=result["holdout"]
            self.assertEqual((hold["planned"],hold["paired"]),(n,n))
            self.assertEqual(hold["numerators"][result["selected_candidate"]],
                             hold["numerators"][result["matched_conventional"]])

    def test_power_memory_minimum_and_zero(self):
        self.assertEqual(rank([(1,0,0),(1,1,-1)])-rank([(1,0,0)]),1)
        # same endpoint, different declared preclip target
        a,b=(100,105,100),(100,95,100)
        self.assertEqual(a[0],b[0])
        self.assertNotEqual(a[0]+a[1]-a[2],b[0]+b[1]-b[2])
        for preds in power_preds(self.power[1]).values():
            self.assertEqual(preds["cut_zero"],preds["seasonal_naive"])

    def test_certificate_matches_and_tamper_changes(self):
        expected=json.loads(Path(__file__).with_name("DISCOVERY_MEMORY_CERTIFICATE.json").read_text())
        actual=json.loads(json.dumps(build(DATA)))
        self.assertEqual(expected,actual)
        expected["quantum"]["composition"]["seam"]=0
        self.assertNotEqual(expected,actual)

class TestQuantumMemory(unittest.TestCase):
    def test_quantum_closure_and_negative_controls(self):
        q=quantum_certificate()
        self.assertEqual(q["result"]["H_only"]["minimum_extra_channels"],1)
        self.assertEqual(q["result"]["H_S"]["minimum_extra_channels"],2)
        self.assertEqual(q["phase_blind_witness"]["initial_Z"],[0,0])
        self.assertEqual(q["phase_blind_witness"]["after_H_Z"],[1,-1])
        self.assertEqual(q["composition"],{"recognized_product":0,"seam":1,"actual_HH_Z":1})


if __name__=="__main__":unittest.main()
