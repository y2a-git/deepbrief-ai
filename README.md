# DeepBrief AI

DeepBrief turns a research question into a briefing with citations to retrieved web snippets. The briefing and evidence explorer show which excerpts the model cited, mark unmatched excerpts and numeric details, and surface possible discrepancies between similarly worded snippets. Search uses DuckDuckGo through `ddgs` and requires no separate search API key.

## Run locally

Use Python 3.11 or 3.12 on Windows, macOS or Linux.

```bash
python -m venv .venv
# macOS / Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Select Google Gemini, Groq or OpenAI and enter your provider key. Each provider controls model availability, cost and quotas. Free tiers are subject to provider terms. For the CLI, use `python agent.py` and set `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` in your shell. See [.env.example](.env.example) for variable names.

### Local models

Install and run Ollama, and pull a model such as `llama3.2`. Set `DEEPBRIEF_LOCAL_MODE=1` in your shell and start the UI with `python -m streamlit run app.py --server.address 127.0.0.1`. Select **Ollama** in the sidebar. For an OpenAI-compatible custom provider, set `DEEPBRIEF_CUSTOM_BASE_URL` to its exact API base before starting the app. The operator configures the URL. The UI accepts custom local credentials for the active session. Use HTTPS for remote custom providers. HTTP custom endpoints must use a loopback address.

Local models keep model inference at the configured local service. DuckDuckGo still needs internet access to retrieve snippets. The regression suite and benchmark run offline with deterministic data. Model quality and support for the OpenAI-style chat completions request, including the token limit, depend on the selected model and provider.

## Research modes

| Mode | Initial searches | Results per search | Retained snippets | Follow-up |
| --- | ---: | ---: | ---: | --- |
| Flash | 2 | 3 | 6 | Skipped |
| Standard | 3 | 4 | 12 | Up to 1 when at least two hostnames contribute snippets |
| Deep | 5 | 4 | 18 | Up to 1 when at least two hostnames contribute snippets |

These are upper limits. Search uses up to three workers per run by default. Set `DEEPBRIEF_SEARCH_WORKERS` to an integer from 1 to 5 to change it. Queries are deduplicated case-insensitively and results are processed in query order. A timed-out search can leave the briefing with partial or insufficient evidence. The UI shows planning, search, reflection with any follow-up, synthesis and total timings.

## Evidence and exports

- Cited excerpts must match a retrieved snippet. Missing references and numeric details without an excerpt match are marked for review.
- The evidence explorer displays source titles, original URLs, excerpts and associated claims. Distinct hostname counts indicate host diversity. They do not measure independent corroboration.
- Search snippets can omit context or repeat the same material. DeepBrief does not retrieve source pages or independently verify facts. Its discrepancy check identifies differing numbers in otherwise matching snippets. It does not cover general contradictions or semantic support.
- Export Markdown, Word (.docx) or PDF. Files are produced in memory and include citation numbers and original retrieved URLs. A Chromium download test and document parsers verified preservation of an accented Latin example. PDF embeds bundled Vera fonts with limited character coverage. Right-to-left layouts, CJK, emoji and full multilingual rendering remain unverified. Word rendering also depends on the fonts available in the reader.

## Privacy

The AI provider receives the topic and retrieved snippets. DuckDuckGo receives planned queries, which can contain information from the topic. Enter only material you can share with both services.

The web app keeps typed keys and research results in the current session. **Clear research** removes the current topic and result. Browser downloads go directly to that session and use fixed filenames. Files already downloaded remain wherever the browser saved them.

Hosted runs use preset provider endpoints and typed session credentials. Custom endpoints and Ollama require explicit operator activation, and the web interface requires a loopback bind in local mode. Provider requests use explicit credentials, disable redirects and do not use environment proxy settings. The CLI can read operator-set cloud credentials from the environment. Those credentials cannot fall back to custom endpoints.

## Verification and performance

```bash
python -m unittest discover -v
python benchmark_search.py
```

The benchmark runs five fixed searches with 60 ms simulated I/O per search. It alternates one and three workers and reports medians over seven runs per worker count. Both syntheses use mocked model output. No live provider or paid API is used.

| Workers | Median search | Median end-to-end |
| ---: | ---: | ---: |
| 1 | 301.4 ms | 301.5 ms |
| 3 | 121.4 ms | 121.5 ms |

This Linux Python 3.12 run measured a **2.48×** search-stage speedup on the fixture. Live timings depend on backend availability, network latency, model latency and quotas. The synthetic end-to-end measurements exclude live inference.

## Next checkpoint

Measure live search and model compatibility with non-sensitive topics, broaden document font and layout testing, and evaluate claim-to-excerpt alignment against a set of human-reviewed reports.
