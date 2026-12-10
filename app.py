import os
from exports import export_docx, export_pdf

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
    st.session_state.pop("research_result", None)
    if not topic.strip():
        st.warning("Please enter a research topic first.")
    elif not api_key.strip():
        st.error("Please enter an API key in the left sidebar.")
    elif not model_name.strip():
        st.error("Enter a valid model ID.")
    else:
        try:
            if not LOCAL_MODE and base_url != preset["base_url"]:
                raise ValueError("Unsupported hosted endpoint")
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

            st.session_state["research_result"] = result

        except Exception:
            st.error("Research failed. Check your endpoint, model, credentials and network connection.")

if "research_result" in st.session_state:
    result = st.session_state["research_result"]
    st.subheader(result["topic"])
    if "timings" in result:
        st.caption(f"Research duration: {result['timings']['total']:.1f} seconds")
        with st.expander("Performance breakdown"):
            for stage, seconds in result["timings"].items():
                st.text(f"{stage}: {seconds:.2f} s")
    metrics = st.columns(3)
    metrics[0].metric("Search queries", len(result["queries"]))
    metrics[1].metric("Retrieved sources", len(result["sources"]))
    metrics[2].metric("Evidence status", "Retrieved" if result["sources"] else "Insufficient")
    briefing, evidence = st.tabs(["Executive briefing", "Evidence explorer"])
    with briefing:
        st.markdown(result["report"])

        st.download_button("Download Word (.docx)", data=export_docx(result["topic"], result["report"]), file_name="deepbrief_report.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        st.download_button("Download PDF", data=export_pdf(result["topic"], result["report"]), file_name="deepbrief_report.pdf", mime="application/pdf")
        st.download_button("Download briefing (.md)", data=result["report"], file_name="deepbrief_report.md", mime="text/markdown")
    with evidence:
        st.caption("Retrieved search snippets, not independently verified.")
        with st.expander("Executed queries"):
            for query in result["queries"]:
                st.text(query)
        for index, source in enumerate(result["sources"], 1):
            with st.container(border=True):
                st.text(f"{index}. {source['title']}")
                st.text(source["url"])
                st.write(source["snippet"])
    if st.button("Clear research"):
        del st.session_state["research_result"]
        st.rerun()
