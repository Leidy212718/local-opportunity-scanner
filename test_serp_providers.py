import unittest
from unittest.mock import patch

from serp_providers import SerpResponse, fetch_openserp, fetch_searxng
from scanner import build_market


class SearxngTest(unittest.TestCase):
    @patch("serp_providers._get_json")
    def test_fields_and_kind(self, get_json):
        get_json.return_value = {
            "query": "well drilling Ocala FL",
            "number_of_results": 2,
            "results": [
                {"url": "https://ocalawells.com/", "title": "Ocala Wells",
                 "content": "Local well drilling", "engine": "google",
                 "engines": ["google"], "positions": [1], "score": 1.0},
                {"url": "https://www.yelp.com/search?q=wells", "title": "Yelp",
                 "content": "Directory", "engine": "bing",
                 "engines": ["bing"], "positions": [2], "score": 0.5},
            ],
            "unresponsive_engines": [["yahoo", "too many requests"]],
        }
        resp = fetch_searxng("https://searx.example", "well drilling Ocala FL", 5)
        self.assertEqual(resp.source, "searxng:https://searx.example")
        self.assertEqual(resp.error, "")
        self.assertEqual(resp.results[0]["position"], 1)
        self.assertEqual(resp.results[0]["domain"], "ocalawells.com")
        self.assertEqual(resp.results[0]["engine"], "google")
        self.assertEqual(resp.results[1]["kind"], "directory")
        self.assertEqual(resp.meta["unresponsive_engines"], [["yahoo", "too many requests"]])

    @patch("serp_providers._get_json", side_effect=TimeoutError("timeout"))
    def test_error_is_not_fake_data(self, get_json):
        resp = fetch_searxng("https://searx.example", "q")
        self.assertEqual(resp.results, [])
        self.assertIn("request failed", resp.error)


class OpenSerpTest(unittest.TestCase):
    @patch("serp_providers._get_json")
    def test_organic_only_and_rank(self, get_json):
        get_json.return_value = {
            "query": {"text": "well drilling Ocala FL", "engines_requested": ["google"]},
            "meta": {"version": "2.1", "engines_failed": []},
            "results": [
                {"rank": 1, "type": "organic", "engine": "google",
                 "title": "Ocala Wells", "url": "https://ocalawells.com/",
                 "domain": "ocalawells.com", "snippet": "Local",
                 "position": {"absolute": 1}},
                {"rank": 2, "type": "ad", "engine": "google",
                 "title": "Ad", "url": "https://ads.example/"},
            ],
        }
        resp = fetch_openserp("http://127.0.0.1:7000", "well drilling Ocala FL")
        self.assertEqual(resp.source, "openserp:http://127.0.0.1:7000/google")
        self.assertEqual(len(resp.results), 1)
        self.assertEqual(resp.results[0]["position"], 1)
        self.assertEqual(resp.results[0]["engine"], "google")
        self.assertEqual(resp.results[0]["domain"], "ocalawells.com")

    @patch("serp_providers._get_json", side_effect=ValueError("bad json"))
    def test_error(self, get_json):
        resp = fetch_openserp("http://127.0.0.1:7000", "q")
        self.assertEqual(resp.results, [])
        self.assertIn("request failed", resp.error)


class ScannerWiringTest(unittest.TestCase):
    @patch("serp_providers.fetch_searxng")
    def test_serp_populates_rankings_and_competition(self, fetch):
        fetch.return_value = SerpResponse(
            "searxng", "searxng:https://searx.example", "well drilling Ocala FL",
            "2026-12-29T00:00:00Z",
            [{"position": 1, "domain": "ocalawells.com", "url": "https://ocalawells.com/",
              "title": "Ocala Wells", "snippet": "", "engine": "google", "kind": "unknown"}],
            {"number_of_results": 1},
        )
        m = build_market("Ocala, FL", "well drilling", {}, {}, False, "",
                         serp_provider="searxng", searx_url="https://searx.example")
        self.assertEqual(len(m.rankings), 1)
        self.assertEqual(m.rankings_source.source, "searxng:https://searx.example")
        self.assertTrue(m.competition.known)
        self.assertEqual(m.competition.value["independent"], 1)

    @patch("serp_providers.fetch_searxng")
    def test_no_results_stays_missing(self, fetch):
        fetch.return_value = SerpResponse(
            "searxng", "searxng:https://searx.example", "q", "2026-12-29T00:00:00Z",
            [], {}, "request failed: blocked",
        )
        m = build_market("Ocala, FL", "well drilling", {}, {}, False, "",
                         serp_provider="searxng", searx_url="https://searx.example")
        self.assertEqual(m.rankings, [])
        self.assertFalse(m.rankings_source.known)
        self.assertIn("blocked", m.rankings_source.note)


if __name__ == "__main__":
    unittest.main()
