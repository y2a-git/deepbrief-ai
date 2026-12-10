import json
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlencode

from agent import DeepBriefAgent
from evidence import collect_sources
from search import DDGSSearchProvider, normalize_destination


class SearchAcceptanceTests(unittest.TestCase):
    @patch("search.DDGS")
    def test_opaque_search_rows_trigger_one_alternative_and_preserve_attribution(
        self, ddgs
    ):
        client = ddgs.return_value.__enter__.return_value
        client.text.side_effect = lambda query, *, max_results, backend: (
            [
                {
                    "href": "/go/v1/opaque",
                    "body": "A raw snippet that has no destination.",
                }
            ]
            if backend == "auto"
            else [
                {
                    "href": "https://example.org/postgres",
                    "body": "PostgreSQL release notes.",
                }
            ]
        )
        with DeepBriefAgent(
            api_key="test-key",
            search_workers=1,
            search_provider=DDGSSearchProvider("auto"),
        ) as agent:
            agent.plan_queries = Mock(return_value=["postgres", "release"])
            agent._call_llm = Mock(return_value='{"claims":[]}')
            result = agent.run_research("PostgreSQL", mode="Flash")
        self.assertEqual(result["raw_search_rows"], 3)
        self.assertEqual(result["search_fallbacks"], 1)
        self.assertEqual(
            result["search_errors"], [{"query": "release", "reason": "unusable"}]
        )
        self.assertEqual(result["sources"][0]["search_backend"], "brave")
        self.assertEqual(result["sources"][0]["url"], "https://example.org/postgres")
        self.assertEqual(
            [call.kwargs["backend"] for call in client.text.call_args_list],
            ["auto", "auto", "brave"],
        )

    @patch("search.DDGS")
    def test_unusable_primary_and_empty_alternative_do_not_create_evidence(self, ddgs):
        client = ddgs.return_value.__enter__.return_value
        client.text.side_effect = [
            [{"href": "/go/v1/opaque", "body": "A snippet."}],
            [],
        ]
        with DeepBriefAgent(
            api_key="test-key", search_provider=DDGSSearchProvider("brave")
        ) as agent:
            agent.plan_queries = Mock(return_value=["postgres"])
            agent._call_llm = Mock()
            result = agent.run_research("PostgreSQL", mode="Flash")
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["raw_search_rows"], 1)
        self.assertEqual(
            result["search_errors"], [{"query": "postgres", "reason": "unusable"}]
        )
        self.assertEqual(client.text.call_args.kwargs["backend"], "mojeek")
        agent._call_llm.assert_not_called()

    def test_only_known_explicit_destinations_are_unwrapped(self):
        url = "https://www.postgresql.org/about/news/?lang=en"
        wrapper = "/l/?" + urlencode({"uddg": url})
        self.assertEqual(normalize_destination(wrapper, "duckduckgo"), url)
        self.assertEqual(
            normalize_destination("https://duckduckgo.com" + wrapper, "auto"), url
        )
        for value in (
            wrapper,
            "/go/v1/opaque",
            "//example.org/not-absolute",
            "https://duckduckgo.com" + wrapper + "&uddg=https%3A%2F%2Fother.example",
            "https://duckduckgo.com/l/?" + urlencode({"uddg": "http://127.0.0.1/"}),
            "https://duckduckgo.com/l/?"
            + urlencode({"uddg": "https://user@example.org/"}),
            "http://0x7f000001/",
            "javascript:alert(1)",
            "https://[::1]/",
        ):
            with self.subTest(value=value):
                self.assertIsNone(normalize_destination(value, "auto"))

    def test_ambiguous_concatenated_title_is_omitted(self):
        results = collect_sources(
            [
                {
                    "url": "https://example.org/release",
                    "title": "PostgreSQL 17 Released!PostgreSQL 17 - What's New",
                    "snippet": "PostgreSQL release notes.",
                }
            ],
            1,
        )
        self.assertEqual(results[0]["title"], "Untitled result")
        self.assertEqual(results[0]["url"], "https://example.org/release")


class ModelAcceptanceTests(unittest.TestCase):
    def test_query_fill_respects_depth_and_deduplicates_without_calendar_year(self):
        agent = DeepBriefAgent.__new__(DeepBriefAgent)
        for response in (
            "malformed prose",
            '{"queries":["PostgreSQL 17","postgresql 17",42]}',
        ):
            agent._call_llm = Mock(return_value=response)
            for depth in (2, 3, 5):
                with self.subTest(response=response, depth=depth):
                    queries = agent.plan_queries("PostgreSQL 17", depth=depth)
                    self.assertEqual(
                        len({query.casefold() for query in queries}), depth
                    )
                    self.assertEqual(queries[0], "PostgreSQL 17")
                    self.assertTrue(all("trends" not in query for query in queries))
                    self.assertNotIn(
                        "year", json.loads(agent._call_llm.call_args[0][1])
                    )

    def test_single_repair_keeps_claims_and_rechecks_exact_quotes(self):
        agent = DeepBriefAgent.__new__(DeepBriefAgent)
        sources = collect_sources(
            [
                {
                    "url": "https://example.org/release",
                    "snippet": "PostgreSQL 17 adds incremental backup.",
                }
            ],
            1,
        )
        agent._call_llm = Mock(
            side_effect=[
                '{"claims":[{"text":"PostgreSQL 17 adds incremental backup."},{"text":"Market share is 80%."}]}',
                (
                    '{"repairs":[{"claim":1,"evidence":[{"source":1,"quote":"adds incremental backup."}]},'
                    '{"claim":2,"evidence":[{"source":1,"quote":"Market share is 80%."}]}]}'
                ),
            ]
        )
        claims = agent._synthesize_claims("PostgreSQL 17", sources)
        self.assertEqual(agent._call_llm.call_count, 2)
        self.assertEqual(claims[0]["references"][0]["source_id"], sources[0]["id"])
        self.assertTrue(claims[0]["citation_repaired"])
        self.assertEqual(claims[1]["text"], "Market share is 80%.")
        self.assertEqual(claims[1]["references"], [])

    def test_malformed_repair_leaves_review_required(self):
        agent = DeepBriefAgent.__new__(DeepBriefAgent)
        sources = collect_sources(
            [{"url": "https://example.org", "snippet": "Evidence excerpt"}], 1
        )
        agent._call_llm = Mock(
            side_effect=['{"claims":[{"text":"An unsupported claim."}]}', "broken"]
        )
        claims = agent._synthesize_claims("topic", sources)
        self.assertEqual(agent._call_llm.call_count, 2)
        self.assertEqual(claims[0]["references"], [])
