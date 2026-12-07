import json
import re
from urllib.parse import urlparse


def normalize_url(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip()
    if not v:
        return None
    if "://" not in v:
        v = "https://" + v
    return v


def normalize_domain(value: str | None) -> str | None:
    url = normalize_url(value)
    if not url:
        return None
    host = (urlparse(url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host or None


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "…[truncated]"


def extract_json(text: str) -> str:
    """Pull a JSON object out of an LLM reply (handles ```json fences / stray prose)."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    start, end = t.find("{"), t.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("No JSON object found in model output")
    candidate = t[start : end + 1]
    json.loads(candidate)  # validate early
    return candidate
