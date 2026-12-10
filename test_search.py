import json
import os
import unittest
from io import BytesIO
from unittest.mock import Mock, patch

from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException
from docx import Document

from agent import DeepBriefAgent
from exports import export_docx, export_pdf
from search import DDGSSearchProvider, SearchConfigurationError


class DDGSContractTests(unittest.TestCase):
    @patch("search.DDGS")
    def test_routes_auto_and_explicit_backend(self, ddgs):
        client = ddgs.return_value.__enter__.return_value
        client.text.return_value = [{"href": "https://example.org", "body": "Snippet"}]
        with patch.dict(os.environ, {}, clear=True):
            result = DDGSSearchProvider().search("example", 2)
            client.text.assert_called_once_with(
                "example", max_results=2, backend="auto"
            )
            self.assertEqual(result[0]["search_backend"], "auto")
        with patch.dict(os.environ, {"DEEPBRIEF_SEARCH_BACKEND": " Brave "}):
            DDGSSearchProvider().search("example", 2)
            client.text.assert_called_with("example", max_results=2, backend="brave")

    @patch("search.DDGS")
    def test_invalid_configuration_fails_before_requests(self, ddgs):
        for invalid in ("", "invented", "brave,auto", "https://example.org"):
            with (
                self.subTest(backend=invalid),
                self.assertRaises(SearchConfigurationError),
            ):
                DDGSSearchProvider(invalid)
        ddgs.assert_not_called()


class SearchReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.provider = Mock()
        self.agent = self.enterContext(
            DeepBriefAgent(
                api_key="test-key", search_workers=1, search_provider=self.provider
            )
        )
        self.agent.plan_queries = Mock(return_value=["first", "second"])
        self.agent.reflect_and_expand = Mock(return_value="followup")
        self.agent._call_llm = Mock(return_value='{"claims":[]}')
        self.sleep = self.enterContext(patch("agent.sleep"))

    def test_empty_and_provider_failure_are_distinct_without_retry(self):
        self.provider.search.side_effect = [[], DDGSException("provider error")]
        result = self.agent.run_research("topic", mode="Flash")
        self.assertEqual(
            [row["reason"] for row in result["search_errors"]], ["empty", "unavailable"]
        )
        self.assertEqual(result["sources"], [])
        self.sleep.assert_not_called()
        self.agent._call_llm.assert_not_called()

    def test_ddgs_no_results_exception_is_empty(self):
        self.provider.search.side_effect = DDGSException("No results found.")
        result = self.agent.run_research("topic", mode="Flash")
        self.assertEqual(
            [row["reason"] for row in result["search_errors"]], ["empty", "empty"]
        )
        self.assertEqual(self.provider.search.call_count, 2)

    def test_rate_limit_suppresses_retry_and_followup(self):
        self.agent.plan_queries.return_value = ["one", "two", "timeout", "limit"]
        self.provider.search.side_effect = [
            [row("https://one.example/")],
            [row("https://two.example/")],
            TimeoutException("timeout"),
            DDGSException(RatelimitException("rate-limit")),
        ]
        result = self.agent.run_research("topic", mode="Deep")
        self.assertEqual(
            [row["reason"] for row in result["search_errors"]],
            ["timeout", "rate_limited"],
        )
        self.assertEqual(self.provider.search.call_count, 4)
        self.agent.reflect_and_expand.assert_not_called()
        self.sleep.assert_not_called()

    def test_retry_exhaustion_spends_only_one_attempt(self):
        self.provider.search.side_effect = TimeoutException("timeout")
        result = self.agent.run_research("topic", mode="Flash")
        self.assertEqual(self.provider.search.call_count, 3)
        self.assertEqual(result["search_retries"], 1)
        self.assertEqual(
            [row["reason"] for row in result["search_errors"]], ["timeout", "timeout"]
        )
        self.sleep.assert_called_once()

    def test_followup_shares_retry_budget(self):
        self.provider.search.side_effect = [
            ConnectionResetError(),
            [row("https://two.example/")],
            [row("https://one.example/")],
            TimeoutException("timeout"),
        ]
        result = self.agent.run_research("topic", mode="Standard")
        self.assertEqual(result["queries"], ["first", "second", "followup"])
        self.assertEqual(
            result["search_errors"], [{"query": "followup", "reason": "timeout"}]
        )
        self.assertEqual(result["search_retries"], 1)
        self.assertEqual(self.provider.search.call_count, 4)

    def test_recovery_preserves_order_dedup_citations_and_exports(self):
        first_url = "https://first.example/license?utm_source=test"
        self.provider.search.side_effect = [
            DDGSException(ConnectionResetError("reset")),
            [
                row("https://first.example/license"),
                row("https://second.example/license"),
            ],
            [row(first_url)],
        ]
        self.agent._call_llm.return_value = json.dumps(
            {
                "claims": [
                    {
                        "section": 2,
                        "text": "The license permits distribution.",
                        "evidence": [
                            {"source": 1, "quote": "The license permits distribution."}
                        ],
                    }
                ]
            }
        )
        result = self.agent.run_research("topic", mode="Flash")
        self.assertEqual(result["search_errors"], [])
        self.assertEqual(
            [entry["url"] for entry in result["sources"]],
            [first_url, "https://second.example/license"],
        )
        self.assertEqual(result["sources"][0]["search_backend"], "auto")
        self.assertEqual(
            result["claims"][0]["references"][0]["source_id"],
            result["sources"][0]["id"],
        )
        report = result["report"]
        for token in ("[1]", first_url):
            self.assertIn(token, report)
        word = Document(BytesIO(export_docx("topic", report)))
        self.assertIn(first_url, "\n".join(p.text for p in word.paragraphs))
        self.assertIn("[1]", "\n".join(p.text for p in word.paragraphs))
        self.assertTrue(export_pdf("topic", report).startswith(b"%PDF"))

    def test_mode_initial_search_limits(self):
        self.agent.plan_queries.return_value = [str(number) for number in range(8)]
        for mode, count, size in (("Flash", 2, 3), ("Standard", 3, 4), ("Deep", 5, 4)):
            with self.subTest(mode=mode):
                self.provider.reset_mock()
                self.provider.search.return_value = []
                self.agent.run_research("topic", mode=mode)
                self.assertEqual(
                    [call.args for call in self.provider.search.call_args_list],
                    [(str(i), size) for i in range(count)],
                )


def row(url):
    return {
        "title": "License",
        "url": url,
        "snippet": "The license permits distribution.",
        "search_backend": "auto",
    }
