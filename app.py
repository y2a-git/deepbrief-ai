import os
from urllib.parse import urlsplit

LOCAL_MODE = os.getenv("DEEPBRIEF_LOCAL_MODE") == "1"
import streamlit as st
from agent import DeepBriefAgent

st.set_page_config(
    page_title="DeepBrief AI — Autonomous Research Agent",
    page_icon="🔍",
    layout="wide",
)

PROVIDERS = {
    "Google Gemini (Free Tier Available)": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-3.5-flash-lite",
        "key_hint": "Get a free key at aistudio.google.com",
    },
    "Groq (Ultra-Fast Free Tier)": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "openai/gpt-oss-120b",
        "key_hint": "Get a free key at console.groq.com",
    },
    "OpenAI": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-6.1-terra",
        "key_hint": "Get a key at platform.openai.com",
    },
    "Ollama (100% Free Local)": {
        "base_url": "http://localhost:11434/v1",
        "model": "llama3.2",
        "key_hint": "Use 'ollama' as the API key",
    },
    "Custom OpenAI-Compatible": {
        "base_url": "",
        "model": "",
        "key_hint": "Enter your custom endpoint details",
    },
}

st.title("🔍 DeepBrief AI")
st.caption("Autonomous Web Research & Executive Briefing Agent • Free Live Web Search • Multi-LLM")

with st.sidebar:
    st.header("⚙️ Agent Configuration")
    available = [name for name in PROVIDERS if LOCAL_MODE or not name.startswith(("Ollama", "Custom"))]
    provider_name = st.selectbox("Select AI Provider", available)
    preset = PROVIDERS[provider_name]

    base_url = st.text_input("Base URL", value=preset["base_url"], disabled=not LOCAL_MODE)
    model_name = st.text_input("Model ID", value=preset["model"])

    default_key = ""
    api_key = st.text_input(
        "API Key",
        value="ollama" if "Ollama" in provider_name else default_key,
        type="password",
        help=preset["key_hint"],
    )

    research_depth = st.slider(
        "Search Breadth (Queries)",
        min_value=2,
        max_value=5,
        value=3,
        help="More queries = deeper research, slightly longer run time.",
    )

    st.divider()
    st.markdown(
        "**How it works:**\n"
        "1. 🧠 Plans search queries\n"
        "2. 🌐 Searches live web (no search key needed)\n"
        "3. 🔎 Checks for missing facts\n"
        "4. 📝 Writes a cited briefing"
    )

topic = st.text_input(
    "What would you like DeepBrief AI to research?",
    placeholder="e.g., Competitive landscape of AI coding assistants in 2026",
)

st.info("Research topics are sent to web search and the selected AI provider. Do not enter confidential data. Retrieved citations are not independently verified.")

run_btn = st.button("🚀 Launch Research Agent", type="primary", use_container_width=True)

if run_btn:
    if not topic.strip():
        st.warning("Please enter a research topic first.")
    elif not api_key.strip():
        st.error("Please enter an API key in the left sidebar.")
    else:
        try:
            agent = DeepBriefAgent(api_key=api_key, base_url=base_url, model=model_name)

            with st.status("🤖 Agent is working...", expanded=True) as status:
                def update_ui(message: str) -> None:
                    st.write(f"• {message}")

                result = agent.run_research(
                    topic=topic.strip(),
                    depth=research_depth,
                    status_callback=update_ui,
                )
                status.update(label="✅ Executive Briefing Ready!", state="complete", expanded=False)

            st.markdown(result["report"])

            col1, col2 = st.columns([1, 3])
            with col1:
                st.download_button(
                    label="📥 Download Report (.md)",
                    data=result["report"],
                    file_name="deepbrief_report.md",
                    mime="text/markdown",
                )

            with st.expander("🔗 View Raw Search Queries & Sources"):
                st.write("**Executed Queries:**", result["queries"])
                for src in result["sources"]:
                    if src.get("url"):
                        st.write(src["title"], src["url"])

        except Exception as exc:
            st.error("Research failed. Check your endpoint, model, credentials and network connection.")