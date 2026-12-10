<div align="center">

# 🔍 DeepBrief AI

**Autonomous Web Research & Executive Briefing Agent — Zero Search API Keys Required.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Check](https://github.com/y2a-git/deepbrief-ai/actions/workflows/python-check.yml/badge.svg)](https://github.com/y2a-git/deepbrief-ai/actions)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

[🚀 Live Demo](https://deepbrief-ai-demo.streamlit.app/) • [✨ Features](#-features) • [⚡ Quick Start](#-quick-start) • [🗺️ Roadmap](#%EF%B8%8F-roadmap)

</div>

---

## 🎯 Why DeepBrief AI?

Most AI research agents require **3+ paid API keys** and heavy frameworks just to run a single query. **DeepBrief AI** strips away the bloat:

* **Free Live Web Search:** Built-in web search via `ddgs`—no Tavily, Serper, or Google Search API keys required.
* **Supported LLM endpoints:** Works out-of-the-box with **Google Gemini (Free Tier)**, **Groq (Free Tier)**, **OpenAI**, and **Ollama (100% Local)**.
* **True Agentic Loop:** Plans queries → Searches live web → Checks for information gaps → Writes a cited Markdown report.
* **Clean Web UI + CLI:** Use the visual Streamlit dashboard or run headless in your terminal.

---

## 🎬 Demo

> https://deepbrief-ai-demo.streamlit.app/

---

## 🧠 How the Agent Works

```mermaid
graph LR
    A[User Topic] --> B[🧠 Planner Agent]
    B --> C[🌐 Live Web Search]
    C --> D{🔎 Gap Checker}
    D -->|Missing Info| E[➕ Follow-up Search]
    E --> F[📝 Report Synthesizer]
    D -->|Complete| F
    F --> G[📥 Cited Markdown Report]

```

## Quick start

```bash
python -m venv .venv
# Activate the environment for your operating system.
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Configure a supported provider and model in the app. Search does not require a separate search API key; model providers may require credentials or charge fees. Web search requires internet access, including when using a local model. Reports are based on search results and model synthesis; independently verify citations and important claims. Avoid sending confidential research to external providers.


## Development checkpoint

Development branch: bounded research requests, source URL filtering, numeric citation range checks, insufficient-evidence handling and regression tests. Source snippets are not independently fact-checked. Enter provider credentials explicitly in the web interface.

Run regression tests with `python -m unittest discover -v` after installing any required dependencies. Test and release verification are pending.


### Model integration checkpoint

Hosted UI now restricts endpoints to built-in cloud providers. For a trusted local installation, set `DEEPBRIEF_LOCAL_MODE=1` before starting Streamlit to enable Ollama and custom endpoints. Do not enable this flag on a public deployment. Live provider compatibility remains unverified.


### Workspace checkpoint

Added a briefing/evidence tab layout, retrieved-source and query counts, session-persistent reports, and a clear-research action. Browser visual and accessibility verification is pending.


### Stabilization checkpoint

Search execution now uses up to three concurrent workers and avoids duplicate follow-up queries. Added regression tests for deduplication and bounded fallback planning. Latency benchmarks remain pending.


### Document capabilities

Download research briefings as Markdown, PDF or DOCX. Exports are generated in memory using local libraries and preserve source reference text.
Basic formatting only; complex layouts and full multilingual PDF rendering are not guaranteed. Browser and office application acceptance remains pending.
