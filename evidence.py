"""Bound retrieved evidence and validate model references without judging truth."""

import hashlib
import ipaddress
import re
from urllib.parse import urlsplit, urlunsplit

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "gclid",
    "fbclid",
}
SECTIONS = ("Executive summary", "Key findings", "Opportunities and risks")
CITATION = re.compile(r"\[([0-9]+)\]")
MODEL_URL = re.compile(r"(?i)\b(?:[a-z][a-z0-9+.-]*://|www\.)[^\s<>]+")
NUMBER = re.compile(r"(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?%?(?!\w)")


def plain(value, limit):
    if not isinstance(value, str):
        return ""
    return " ".join(
        "".join(
            char if char.isprintable() else " " for char in value[: limit * 2]
        ).split()
    )[:limit]


def canonical_url(url):
    if (
        not isinstance(url, str)
        or len(url) > 2048
        or re.search(
            r"%(?![0-9a-f]{2})|%(?:0[0-9a-f]|1[0-9a-f]|7f)", url, re.IGNORECASE
        )
        or any(c.isspace() or not c.isprintable() or c in '<>\\()[]"\x60' for c in url)
    ):
        return None
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"}
            or not host
            or parsed.username is not None
            or parsed.password is not None
            or port == 0
            or parsed.netloc.endswith(":")
        ):
            return None
        ascii_host = host.encode("idna").decode("ascii").lower()
    except (UnicodeError, ValueError):
        return None
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.?", ascii_host):
        return None
    hostname = ascii_host.rstrip(".")
    if "." not in hostname or hostname.endswith(
        (".localhost", ".local", ".internal", ".home.arpa")
    ):
        return None
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        if re.fullmatch(
            r"(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+))*", hostname
        ):
            return None
    else:
        if not address.is_global:
            return None
    if port and (parsed.scheme, port) not in {("https", 443), ("http", 80)}:
        ascii_host += f":{port}"
    # Preserve unknown parameters, their order, and SPA route fragments.
    query = "&".join(
        part
        for part in parsed.query.split("&")
        if part.partition("=")[0].lower() not in TRACKING_PARAMS
    )
    fragment = parsed.fragment if parsed.fragment.startswith(("/", "!")) else ""
    return urlunsplit((parsed.scheme, ascii_host, parsed.path or "/", query, fragment))


def source_title(value):
    title = plain(value, 360)
    prefix = re.match(r"[\w-]+(?: [\w-]+)?", title)
    if prefix and re.search(r"(?<=[!?])" + re.escape(prefix[0]) + r"\b", title):
        return ""
    return title[:180]


def collect_sources(findings, limit):
    sources = {}
    for item in findings:
        if not isinstance(item, dict):
            continue
        url = canonical_url(item.get("url"))
        snippet = plain(item.get("snippet"), 700)
        if not url or not snippet or url in sources:
            continue
        sources[url] = {
            "id": hashlib.sha256(url.encode()).hexdigest()[:16],
            "index": len(sources) + 1,
            "title": source_title(item.get("title")) or "Untitled result",
            "url": item["url"],
            "hostname": urlsplit(url).hostname,
            "snippet": snippet,
            "search_backend": plain(item.get("search_backend"), 30),
        }
        if len(sources) == limit:
            break
    return list(sources.values())


def model_text(value):
    return CITATION.sub(
        "", MODEL_URL.sub("(model URL removed)", plain(value, 1000))
    ).strip()


def validate_claims(parsed, sources):
    claims = []
    raw_claims = parsed.get("claims")
    if not isinstance(raw_claims, list):
        return claims
    for raw in raw_claims[:18]:
        if not isinstance(raw, dict):
            continue
        model_content = plain(raw.get("text"), 1000)
        text = model_text(model_content)
        if not text:
            continue
        section = raw.get("section")
        if type(section) is not int or not 1 <= section <= len(SECTIONS):
            section = 2
        references = []
        invalid = any(
            not 1 <= int(index) <= len(sources)
            for index in CITATION.findall(model_content)
        )
        supplied = raw.get("evidence")
        if isinstance(supplied, list):
            for ref in supplied[:8]:
                if not isinstance(ref, dict):
                    invalid = True
                    continue
                index = ref.get("source")
                quote = plain(ref.get("quote"), 300)
                if type(index) is not int or not 1 <= index <= len(sources):
                    invalid = True
                    continue
                source = sources[index - 1]
                if len(quote) < 8 or quote not in source["snippet"]:
                    invalid = True
                    continue
                evidence = {"source_id": source["id"], "index": index, "quote": quote}
                if evidence not in references:
                    references.append(evidence)
            invalid |= len(supplied) > 8
        elif supplied is not None:
            invalid = True
        claimed_numbers = {value.replace(",", "") for value in NUMBER.findall(text)}
        cited_numbers = {
            value.replace(",", "")
            for ref in references
            for value in NUMBER.findall(ref["quote"])
        }
        claims.append(
            {
                "text": text,
                "section": section,
                "references": references,
                "invalid": invalid,
                "unmatched_numbers": bool(
                    references and claimed_numbers - cited_numbers
                ),
            }
        )
    return claims


def unstructured_claims(report, sources):
    # Preserve legible text when a provider disregards the response schema.
    claims = []
    for line in report[:8000].splitlines()[:18]:
        trial = MODEL_URL.sub("(model URL removed)", plain(line, 1000))
        if not model_text(trial):
            continue
        indexes = {int(match) for match in CITATION.findall(trial)}
        claims.append(
            {
                "text": CITATION.sub(
                    lambda match: (
                        match[0]
                        if 1 <= int(match[1]) <= len(sources)
                        else "[unverified citation]"
                    ),
                    trial,
                ),
                "section": 2,
                "references": [],
                "invalid": any(index < 1 or index > len(sources) for index in indexes),
                "unstructured": True,
                "unconfirmed_indexes": any(
                    1 <= index <= len(sources) for index in indexes
                ),
            }
        )
    return claims


def possible_conflicts(sources):
    """Detect divergent numbers in otherwise matching snippets from different hosts."""
    seen = {}
    conflicts = []
    for source in sources:
        snippet = source["snippet"].casefold()
        numbers = tuple(NUMBER.findall(snippet))
        if not numbers or len(snippet) < 25:
            continue
        signature = NUMBER.sub("<number>", snippet)
        earlier = seen.setdefault(signature, [])
        for previous_numbers, other in earlier:
            if numbers != previous_numbers and source["hostname"] != other["hostname"]:
                conflicts.append((other["index"], source["index"]))
                break
        earlier.append((numbers, source))
    return conflicts


def markdown_literal(value):
    return re.sub(r"([\\\x60*_{}\[\]<>#!|~])", r"\\\1", value)


def render_report(claims, sources, conflicts):
    if not sources:
        return "## Insufficient evidence\n\nNo usable search snippets were retrieved. Try again or revise the topic."
    lines = []
    for section, title in enumerate(SECTIONS, 1):
        items = [claim for claim in claims if claim["section"] == section]
        if not items:
            continue
        lines.extend((f"## {title}", ""))
        for claim in items:
            citations = sorted({ref["index"] for ref in claim["references"]})
            labels = [f"[{index}]" for index in citations]
            if not citations:
                labels.append("[no validated excerpt]")
            text = markdown_literal(claim["text"])
            if claim.get("unstructured"):
                text = re.sub(r"\\\[([0-9]+|unverified citation)\\\]", r"[\1]", text)
                if claim["unconfirmed_indexes"]:
                    labels.append("[citation indexes only]")
            elif claim["invalid"]:
                labels.append("[unverified citation]")
            if claim.get("citation_repaired"):
                labels.append("[citation repaired by model; review required]")
            if claim.get("unmatched_numbers"):
                labels.append("[numeric detail not present in cited excerpts]")
            lines.append(f"- {text} {' '.join(labels)}")
        lines.append("")
    lines.extend(("## Evidence limitations", ""))
    if not claims:
        lines.extend(("No usable claims were returned by the model.", ""))
    lines.extend(
        (
            "Citations refer to retrieved search snippets. Matching an excerpt does not establish that it supports the surrounding claim. Source pages were not fetched or independently verified.",
            "",
        )
    )
    for first, second in conflicts:
        lines.append(
            f"- Possible numerical discrepancy between snippets [{first}] and [{second}]. Compare their original context."
        )
    if conflicts:
        lines.append("")
    lines.extend(("## Retrieved sources", ""))
    lines.extend(f"{source['index']}. {source['url']}" for source in sources)
    return "\n".join(lines)
