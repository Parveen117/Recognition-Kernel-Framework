"""Offline controls. Set MEMORY_DATA to also run full four-site tests."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import memory_learning as m

CFG = json.loads(m.learning.PROTOCOL.read_text())
SITES = json.loads(m.PROTOCOL.read_text())["sites"]
DATA = os.getenv("MEMORY_DATA")


class MemoryControls(unittest.TestCase):
    def test_weekly_repair(self):
        # Day 1 is next day's seasonal anchor. Day 0 is the preceding week.
        a = [100, 80, 115, 95, 104, 101, 109, 120]
        b = [100, 80, 115, 95, 104, 101, 109, 90]
        self.assertEqual(list(m.demand_channels(a))[-1][:2], (100, 90))
        self.assertEqual(list(m.demand_channels(b))[-1][:2], (70, 75))
        self.assertEqual(list(m.demand_channels(a[:-1]+[100]))[-1][:2], (80, 80))
        self.assertEqual(list(m.demand_channels(a[:-1]+[None]))[-1], (None,)*3)

    def test_rain_history(self):
        # Dry and 1 mm are the same binary outcome. They have different successors.
        raw = [0, 15000, 1000, 0, 15000, 1000, 0]
        wet = list(m.rain_channels(raw[:-1]+[1000]))
        dry = list(m.rain_channels(raw))
        self.assertNotEqual(wet[-1][0], dry[-1][0])
        self.assertEqual(list(m.rain_channels([0, None]))[-1], (None,)*3)

    def test_temporal_cut_and_selection(self):
        for site in (SITES[0], SITES[2]):
            stamps = [(date(2014, 12, 1)+timedelta(days=i)).isoformat() for i in range(60)]
            spec = dict(site, development_start="2014-12-08", holdout_start="2015-01-01")
            raw = [((i*11) % 23)*1000 for i in range(60)]
            changed = raw[:31]+[24000]*29
            x, y = (m.banks(stamps, values, spec) for values in (raw, changed))
            for bank in (0, 1):
                self.assertEqual([r.forecasts for r in x[bank][:31]],
                                 [r.forecasts for r in y[bank][:31]])
                self.assertEqual(m.select(x[bank], x[-1], CFG), m.select(y[bank], y[-1], CFG))
            # The last development outcome coincides with the first issue.
            at_issue = list(x[1])
            at_issue[29] = at_issue[29]._replace(observed=98765)
            self.assertEqual(m.select(at_issue, x[-1], CFG), m.select(x[1], x[-1], CFG))

    def test_missing_records_and_first_prediction(self):
        self.assertEqual(list(m.demand_channels([999])), [(999,)*3])
        rain = list(m.rain_channels([0, 12000, None, 500]))
        self.assertEqual(rain[-1][0], rain[-1][2])
        self.assertEqual(rain[2], (None,)*3)

    def test_archive_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"bad.csv"
            p.write_text("z")
            with self.assertRaisesRegex(ValueError, "archive pin"):
                m.daily(p, SITES[0])


@unittest.skipUnless(DATA, "set MEMORY_DATA for archive controls")
class ArchiveControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = m.run(Path(DATA))

    def test_prior_implementation(self):
        for site, result in zip(SITES, self.packet["results"], strict=True):
            times, raw = m.daily(Path(DATA)/site["file"], site)
            old, _, _, spec = m.banks(times, raw, site)
            selection = m.learning.fit_configuration(old, spec, CFG)
            reference = m.learning.evaluate(old, spec, CFG, selection)
            self.assertEqual(list(selection["selected_context"]),
                             result["original_selection"]["configuration"])
            self.assertEqual(reference["loss_numerator"]["context_online"],
                             result["numerators"]["original"])
            self.assertEqual(reference["paired"], result["holdout"]["paired"])

    def test_comparator_and_accounting(self):
        expected = [(365,365), (365,365), (1096,1096), (361,365)]
        for item, counts in zip(self.packet["results"], expected, strict=True):
            h = item["holdout"]
            self.assertEqual((h["paired"], h["planned"]), counts)
            self.assertEqual(h["paired"]+h["missing_origin"]+h["missing_target"], h["planned"])
            self.assertEqual(item["numerators"]["expanded"], item["numerators"]["matched"])
            self.assertEqual(item["numerators"]["development_choice"],
                             item["numerators"][item["development_choice"]])

    def test_full_packet(self):
        expected = json.loads((m.HERE/"memory_learning_certificate.json").read_text())
        self.assertEqual(self.packet, expected)
        expected["results"][0]["numerators"]["expanded"] += 1
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"tampered.json"
            p.write_text(json.dumps(expected))
            with self.assertRaisesRegex(ValueError, "certificate mismatch"):
                m.verify(Path(DATA), p)


if __name__ == "__main__":
    unittest.main()
