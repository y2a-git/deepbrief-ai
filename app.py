"""Streamlit interface. Research and credentials live in the current session."""

import os
from base64 import b64encode

import streamlit as st

from agent import MODES, DeepBriefAgent
from evidence import SECTIONS, markdown_literal, plain
from exports import export_docx, export_pdf
from providers import (
    CLOUD_PROVIDERS,
    LOOPBACK_HOSTS,
    OLLAMA_URL,
    local_mode_enabled,
    valid_local_url,
)
from search import SearchConfigurationError

SEARCH_MESSAGES = {
    "empty": "No results returned.",
    "unusable": "Results were returned without a usable destination and excerpt.",
    "timeout": "Search timed out.",
    "rate_limited": "The search service limited requests. Try again later.",
    "transient": "The search service was temporarily unreachable.",
    "unavailable": "The search service could not complete the request.",
}

MODE_HELP = {
    "Flash": "Up to 2 searches, 3 results per search, 6 snippets. Skips reflection.",
    "Standard": "Up to 3 initial searches plus 1 follow-up, 4 results per search, 12 snippets.",
    "Deep": "Up to 5 initial searches plus 1 follow-up, 4 results per search, 18 snippets.",
}


def show_briefing(result):
    if not result["sources"]:
        st.warning(
            "No usable search snippets were retrieved. Try again or revise the topic."
        )
    elif not result["claims"]:
        st.warning("The model returned no usable claims.")
    for section, title in enumerate(SECTIONS, 1):
        items = [claim for claim in result["claims"] if claim["section"] == section]
        if not items:
            continue
        st.subheader(title)
        for claim in items:
            references = sorted({ref["index"] for ref in claim["references"]})
            citations = " ".join(f"[{index}]" for index in references)
            st.text(f"{claim['text']} {citations}".strip())
            if not references or claim["invalid"]:
                st.caption(
                    "Review required. One or more references lacked a matching snippet excerpt."
                )
            if claim.get("citation_repaired"):
                st.caption(
                    "Review required. The model added this citation in a second pass."
                )
            if claim.get("unmatched_numbers"):
                st.caption(
                    "Review required. A numeric detail is absent from the cited excerpts."
                )
    st.caption(
        "Citations refer to search snippets. Review the source pages and original context before relying on the claims."
    )
    for first, second in result["conflicts"]:
        st.warning(
            f"Possible numerical discrepancy between snippets [{first}] and [{second}]."
        )

    show_downloads(result["topic"], result["report"])


def show_downloads(topic, report):
    safe_title = markdown_literal(plain(topic, 2000)) or "Research briefing"
    documents = (
        (
            "Download Word (.docx)",
            "docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            export_docx(topic, report),
        ),
        ("Download PDF", "pdf", "application/pdf", export_pdf(topic, report)),
        (
            "Download Markdown",
            "md",
            "text/markdown",
            f"# {safe_title}\n\n{report}".encode(),
        ),
    )
    # Send the bytes within this session's iframe. Streamlit's standard media
    # route is shared across sessions and identifies downloads by content hash.
    links = []
    for label, extension, mime, data in documents:
        encoded = b64encode(data).decode("ascii")
        links.append(
            f'<a download="deepbrief_report.{extension}" href="data:{mime};base64,{encoded}">{label}</a>'
        )
    st.iframe(
        """<!DOCTYPE html><html lang="en"><meta charset="utf-8">
        <style>
        body { margin: 0; font: 15px system-ui, sans-serif; color-scheme: light dark; }
        nav { display: flex; gap: 8px; flex-wrap: wrap; padding: 6px 3px; }
        a { background: Field; color: FieldText; border: 1px solid GrayText; border-radius: 8px;
            padding: 8px 11px; text-decoration: none; }
        a:focus-visible { outline: 2px solid Highlight; outline-offset: 2px; }
        </style><nav aria-label="Briefing downloads">"""
        + "".join(links)
        + "</nav></html>",
        alt="Briefing downloads",
    )


def show_evidence(result):
    st.caption(
        "Retrieved search snippets. Multiple hostnames may publish the same underlying material."
    )
    with st.expander("Executed queries"):
        for query in result["queries"]:
            st.text(query)
    for source in result["sources"]:
        with st.container(border=True):
            st.text(f"[{source['index']}] {source['title']}")
            st.text(source["url"])
            if source.get("search_backend"):
                st.caption(f"DDGS routing: {source['search_backend']}")
            st.text(source["snippet"])
            for claim in result["claims"]:
                for ref in claim["references"]:
                    if ref["source_id"] == source["id"]:
                        st.text(f"Claim: {claim['text']}")
                        st.text(f"Matched excerpt: {ref['quote']}")


def clear_research():
    st.session_state.pop("research_result", None)
    st.session_state["research_topic"] = ""


def show_result(result):
    st.button("Clear research", on_click=clear_research)

    st.text(result["topic"])
    st.caption(f"Research duration: {result['timings']['total']:.1f} seconds")
    with st.expander("Performance breakdown"):
        for stage, seconds in result["timings"].items():
            st.text(f"{stage.replace('_', ' ').capitalize()}: {seconds:.2f} s")
    if "raw_search_rows" in result:
        st.caption(
            f"{result['raw_search_rows']} search rows · {len(result['sources'])} retained sources"
        )
    if result.get("search_fallbacks"):
        st.caption("An alternative search route was tried.")
    if result.get("search_retries"):
        st.caption(f"Search retries used: {result['search_retries']}")
    if result["search_errors"]:
        st.warning(
            "Some searches did not return results. The briefing uses the available snippets."
            if result["sources"]
            else "Search returned no usable evidence."
        )
        with st.expander("Search details"):
            for item in result["search_errors"]:
                st.text(f"{item['query']} — {SEARCH_MESSAGES[item['reason']]}")
    metrics = st.columns(3)
    metrics[0].metric("Search queries", len(result["queries"]))
    metrics[1].metric("Retrieved sources", len(result["sources"]))
    metrics[2].metric("Distinct hostnames", len(result["hostnames"]))
    briefing, evidence = st.tabs(["Executive briefing", "Evidence explorer"])
    with briefing:
        show_briefing(result)
    with evidence:
        show_evidence(result)


def main():
    st.set_page_config(page_title="DeepBrief AI", page_icon="🔍", layout="wide")
    st.title("DeepBrief AI")
    st.caption("Live web research with snippet-linked briefings")
    local_mode = local_mode_enabled()
    if local_mode and st.get_option("server.address") not in LOOPBACK_HOSTS:
        st.error(
            "Local mode requires binding Streamlit to loopback. Use --server.address 127.0.0.1."
        )
        st.stop()
    providers = CLOUD_PROVIDERS.copy()
    if local_mode:
        providers["Ollama"] = (OLLAMA_URL, "llama3.2")
        custom_url = os.getenv("DEEPBRIEF_CUSTOM_BASE_URL", "").rstrip("/")
        if valid_local_url(custom_url):
            providers["Custom OpenAI-compatible"] = (custom_url, "")

    with st.sidebar:
        provider = st.selectbox("AI provider", list(providers))
        endpoint, default_model = providers[provider]
        model = st.text_input(
            "Model ID", value=default_model, max_chars=160, key=f"model_{provider}"
        )
        key = st.text_input(
            "API key",
            type="password",
            value="ollama" if provider == "Ollama" else "",
            max_chars=4096,
            key=f"key_{provider}",
        )
        mode = st.selectbox("Research mode", list(MODES), index=1)
        st.caption(MODE_HELP[mode])

    topic = st.text_input("Research topic", max_chars=2000, key="research_topic")
    st.info(
        "The AI provider receives your topic and retrieved snippets. The configured web search backend receives search queries "
        "derived from your topic, including when the model runs locally. Enter only information you can "
        "share with those providers. Automatic routing and fallback may send a query to several search services."
    )
    if st.button("Launch research", type="primary"):
        st.session_state.pop("research_result", None)
        if not topic.strip() or not model.strip() or not key.strip():
            st.warning("Enter a topic, model ID and API key.")
        else:
            status = st.status("Research in progress", expanded=True)
            try:
                with (
                    DeepBriefAgent(
                        api_key=key, base_url=endpoint, model=model
                    ) as agent,
                    status,
                ):
                    result = agent.run_research(
                        topic.strip(), mode=mode, status_callback=st.text
                    )
                    status.update(
                        label="Research finished", state="complete", expanded=False
                    )
                st.session_state["research_result"] = result
            except SearchConfigurationError as error:
                status.update(label="Research failed", state="error", expanded=False)
                st.error(str(error))
            except Exception:  # noqa: BLE001 - avoid logging provider or research data.
                status.update(label="Research failed", state="error", expanded=False)
                st.error(
                    "Research failed. Check the model, credentials and network connection."
                )

    if "research_result" in st.session_state:
        show_result(st.session_state["research_result"])


if __name__ == "__main__":
    main()
