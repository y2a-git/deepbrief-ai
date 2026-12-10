"""Run a deterministic, network-free comparison of search worker counts."""

from statistics import median
from time import sleep

from agent import DeepBriefAgent


class MockResearch(DeepBriefAgent):
    def __init__(self, workers):
        self.search_workers = workers

    def plan_queries(self, topic, depth=3):
        return [f"query-{index}" for index in range(depth)]

    def web_search(self, query, max_results=5):
        sleep(0.060)
        return [
            {
                "title": query,
                "url": f"https://example.org/{query}",
                "snippet": "Deterministic test evidence returned by the mock search provider.",
            }
        ]

    def _call_llm(self, *args, **kwargs):
        return '{"claims":[]}'


def main():
    samples = {1: [], 3: []}
    totals = {1: [], 3: []}
    for _ in range(7):
        for workers, worker_samples in samples.items():
            result = MockResearch(workers).run_research("Synthetic topic", mode="Deep")
            assert len(result["queries"]) == len(result["sources"]) == 5
            worker_samples.append(result["timings"]["search"])
            totals[workers].append(result["timings"]["total"])
    print("Five fixed searches, 60 ms simulated I/O each, seven runs per configuration")
    for workers, worker_samples in samples.items():
        print(
            f"{workers} workers: search {median(worker_samples) * 1000:.1f} ms median, "
            f"end-to-end {median(totals[workers]) * 1000:.1f} ms median"
        )
    print(f"Search speedup: {median(samples[1]) / median(samples[3]):.2f}x")


if __name__ == "__main__":
    main()
