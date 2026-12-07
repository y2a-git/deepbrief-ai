<div align="center">

# 🔍 DeepBrief AI

**Autonomous Web Research & Executive Briefing Agent — Zero Search API Keys Required.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Check](https://github.com/y2a-git/deepbrief-ai/actions/workflows/python-check.yml/badge.svg)](https://github.com/y2a-git/deepbrief-ai/actions)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

[🚀 Live Demo](#) • [✨ Features](#-features) • [⚡ Quick Start](#-quick-start) • [🗺️ Roadmap](#%EF%B8%8F-roadmap)

</div>

---

## 🎯 Why DeepBrief AI?

Most AI research agents require **3+ paid API keys** and heavy frameworks just to run a single query. **DeepBrief AI** strips away the bloat:

* **Free Live Web Search:** Built-in web search via `ddgs`—no Tavily, Serper, or Google Search API keys required.
* **Bring Any LLM:** Works out-of-the-box with **Google Gemini (Free Tier)**, **Groq (Free Tier)**, **OpenAI**, and **Ollama (100% Local)**.
* **True Agentic Loop:** Plans queries → Searches live web → Fact-checks for missing gaps → Writes a cited Markdown report.
* **Clean Web UI + CLI:** Use the visual Streamlit dashboard or run headless in your terminal.

---

## 🎬 Demo

> *(Tip: Replace this section with a 15-second GIF or screenshot of your app in action!)*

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