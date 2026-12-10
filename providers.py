"""Provider allowlist and isolated outbound client."""

import os
import re
from urllib.parse import urlsplit

import httpx

CLOUD_PROVIDERS = {
    "Google Gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "gemini-2.5-flash",
    ),
    "Groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-120b"),
    "OpenAI": ("https://api.openai.com/v1", "gpt-4o-mini"),
}
OLLAMA_URL = "http://127.0.0.1:11434/v1"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
CLOUD_URLS = {url for url, _ in CLOUD_PROVIDERS.values()}


def local_mode_enabled():
    return os.getenv("DEEPBRIEF_LOCAL_MODE") == "1"


def valid_local_url(endpoint):
    if (
        not endpoint
        or len(endpoint) > 2048
        or any(not c.isprintable() or c.isspace() or c in "\\<>?#" for c in endpoint)
    ):
        return False
    try:
        url = urlsplit(endpoint)
        port = url.port
    except ValueError:
        return False
    return bool(
        url.hostname
        and url.username is None
        and url.password is None
        and port != 0
        and (
            url.scheme == "https"
            or url.scheme == "http"
            and url.hostname in LOOPBACK_HOSTS
        )
    )


def endpoint_and_key(base_url, api_key):
    endpoint = (
        base_url
        if base_url is not None
        else os.getenv("LLM_BASE_URL", CLOUD_PROVIDERS["OpenAI"][0])
    )
    if not isinstance(endpoint, str) or len(endpoint) > 2048:
        raise ValueError("Invalid provider endpoint.")
    endpoint = endpoint.rstrip("/")
    if endpoint in CLOUD_URLS:
        key = api_key if api_key is not None else os.getenv("LLM_API_KEY", "")
    else:
        custom_url = os.getenv("DEEPBRIEF_CUSTOM_BASE_URL", "").rstrip("/")
        if (
            not local_mode_enabled()
            or endpoint not in {OLLAMA_URL, custom_url}
            or not valid_local_url(endpoint)
        ):
            raise ValueError("Provider endpoint is not enabled.")
        key = (
            api_key
            if api_key is not None
            else "ollama"
            if endpoint == OLLAMA_URL
            else ""
        )
    if not isinstance(key, str) or not key.strip() or len(key) > 4096:
        raise ValueError("A provider credential is required.")
    return endpoint, key.strip()


def valid_model(model):
    return isinstance(model, str) and re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}", model
    )


def provider_http_client():
    return httpx.Client(follow_redirects=False, trust_env=False)
