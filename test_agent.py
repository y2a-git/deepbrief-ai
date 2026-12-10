import unittest
from unittest.mock import Mock

from agent import DeepBriefAgent, _extract_json, valid_source_url


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.agent = DeepBriefAgent.__new__(DeepBriefAgent)
        self.agent._call_llm = Mock(return_value="Finding [1]. Unknown [9].")

    def test_json_object_only(self):
        self.assertEqual(_extract_json("[]"), {})
        self.assertEqual(_extract_json('{"queries": ["test"]}'), {"queries": ["test"]})

    def test_source_urls(self):
        self.assertTrue(valid_source_url("https://example.org/article"))
        for url in ["javascript:alert(1)", "https://user:secret@example.org", "https://", "https://example.org/a b"]:
            self.assertFalse(valid_source_url(url))

    def test_no_evidence(self):
        self.assertIn("Insufficient evidence", self.agent.synthesize_report("Topic", []))
        self.agent._call_llm.assert_not_called()

    def test_citation_bounds(self):
        source = {"url": "https://example.org/article", "title": "Example", "snippet": "Evidence"}
        report = self.agent.synthesize_report("Topic", [source, source])
        self.assertIn("Finding [1]", report)
        self.assertIn("[unverified citation]", report)
        self.assertNotIn("[9]", report)

    def test_depth_limit(self):
        with self.assertRaises(ValueError):
            self.agent.run_research("Topic", depth=6)

    def test_search_deduplication(self):
        self.agent.plan_queries = Mock(return_value=["alpha", "beta"])
        self.agent.web_search = Mock(return_value=[{"url": "https://example.org", "title": "Example", "snippet": "Evidence"}])
        self.agent.reflect_and_expand = Mock(return_value="ALPHA")
        result = self.agent.run_research("Topic", depth=2)
        self.assertEqual(self.agent.web_search.call_count, 2)
        self.assertEqual(len(result["sources"]), 1)
        self.assertEqual(result["queries"], ["alpha", "beta"])

    def test_fallback_respects_depth(self):
        self.agent._call_llm.return_value = "{}"
        self.assertEqual(len(self.agent.plan_queries("Topic", depth=1)), 1)

if __name__ == "__main__":
    unittest.main()
