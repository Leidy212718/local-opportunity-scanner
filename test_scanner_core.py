import unittest

from scanner_core import (
    Market, Fact, MEASURED, MISSING,
    classify_site, summarize_competition, competition_label,
    evidence_score, decide, _to_float,
)


class TestClassify(unittest.TestCase):
    def test_directory(self):
        self.assertEqual(classify_site("yelp.com"), "directory")
        self.assertEqual(classify_site("www.yellowpages.com"), "directory")

    def test_franchise(self):
        self.assertEqual(classify_site("servpro.com"), "franchise")

    def test_independent(self):
        self.assertEqual(classify_site("ocalawells.com", "Ocala Wells"), "unknown")

    def test_gov(self):
        self.assertEqual(classify_site("sfwmd.gov"), "informational")


class TestCompetition(unittest.TestCase):
    def test_empty_stays_empty(self):
        self.assertEqual(summarize_competition([]), {})

    def test_counts(self):
        rows = [
            {"domain": "yelp.com"}, {"domain": "ocalawells.com"},
            {"domain": "servpro.com"}, {"domain": "anotherwells.com"},
        ]
        s = summarize_competition(rows)
        self.assertEqual(s["total"], 4)
        self.assertEqual(s["directory"], 1)
        self.assertEqual(s["franchise"], 1)
        self.assertEqual(s["independent"], 2)

    def test_label_unknown_on_empty(self):
        self.assertEqual(competition_label({}), "unknown")

    def test_weak_label(self):
        self.assertTrue(competition_label({"total": 4, "independent": 3}).startswith("weak"))

    def test_strong_label(self):
        self.assertTrue(competition_label({"total": 4, "independent": 1}).startswith("strong"))


class TestDecision(unittest.TestCase):
    def _complete_market(self):
        m = Market(city="Ocala, FL", service="well drilling")
        m.volume = Fact(500, MEASURED, "import", "")
        m.rankings = [{"domain": "ocalawells.com"}, {"domain": "gvillewells.com"}]
        m.competition = Fact({"total": 2, "independent": 2}, MEASURED, "import", "")
        m.job_value = Fact(8000, MEASURED, "import", "")
        m.businesses = [{"name": "Ocala Wells", "verified": True},
                        {"name": "Gville Wells", "verified": True}]
        return m

    def test_missing_never_promotes(self):
        m = Market(city="Ocala, FL", service="well drilling")
        d, reason = decide(m)
        self.assertEqual(d, "skip")
        self.assertIn("insufficient evidence", reason)

    def test_complete_weak_sells(self):
        d, _ = decide(self._complete_market())
        self.assertEqual(d, "sell leads")

    def test_low_volume_skips(self):
        m = self._complete_market()
        m.volume = Fact(10, MEASURED, "import", "")
        d, reason = decide(m)
        self.assertEqual(d, "skip")
        self.assertIn("low demand", reason)

    def test_no_verified_operator_skips(self):
        m = self._complete_market()
        for b in m.businesses:
            b["verified"] = False
        d, reason = decide(m)
        self.assertEqual(d, "skip")
        self.assertIn("no verified", reason)

    def test_strong_competition_pitches_seo(self):
        m = self._complete_market()
        m.competition = Fact({"total": 4, "independent": 1}, MEASURED, "import", "")
        d, _ = decide(m)
        self.assertEqual(d, "pitch iLocal SEO")

    def test_single_operator_weak_rents(self):
        m = self._complete_market()
        m.businesses = [{"name": "Ocala Wells", "verified": True}]
        d, _ = decide(m)
        self.assertEqual(d, "rent leads")


class TestParsing(unittest.TestCase):
    def test_money_and_commas(self):
        self.assertEqual(_to_float("$1,200"), 1200.0)

    def test_blank_is_none(self):
        self.assertIsNone(_to_float(""))
        self.assertIsNone(_to_float("   "))

    def test_garbage_is_none(self):
        self.assertIsNone(_to_float("n/a"))


class TestEvidence(unittest.TestCase):
    def test_counts_known(self):
        m = Market(city="Ocala, FL", service="well drilling")
        m.volume = Fact(500, MEASURED, "import", "")
        ev = evidence_score(m)
        self.assertEqual(ev["known"], 1)
        self.assertEqual(ev["of"], 5)

    def test_missing_fact_not_known(self):
        f = Fact(None, MISSING, "", "", "no data")
        self.assertFalse(f.known)


if __name__ == "__main__":
    unittest.main()
