"""Tool 1: web_search. Tavily if TAVILY_API_KEY set, else DuckDuckGo HTML fallback (no key needed)."""
import logging
from urllib.parse import parse_qs, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import get_settings

logger = logging.getLogger(__name__)
UA = "Mozilla/5.0 (compatible; B2BLeadAgent/0.2; +research)"


async def _tavily(query: str, n: int) -> list[dict]:
    s = get_settings()
    async with httpx.AsyncClient(timeout=s.http_timeout_seconds) as c:
        r = await c.post(
            "https://api.tavily.com/search",
            json={"api_key": s.tavily_api_key, "query": query, "max_results": n, "search_depth": "basic"},
        )
        r.raise_for_status()
        return [
            {"title": x.get("title", ""), "url": x.get("url", ""), "snippet": (x.get("content") or "")[:400]}
            for x in r.json().get("results", [])
        ]


def _unwrap(href: str) -> str:
    if "uddg=" in href:
        q = parse_qs(urlparse(href).query)
        if q.get("uddg"):
            return q["uddg"][0]
    return "https:" + href if href.startswith("//") else href


async def _ddg(query: str, n: int) -> list[dict]:
    s = get_settings()
    async with httpx.AsyncClient(timeout=s.http_timeout_seconds, headers={"User-Agent": UA}) as c:
        r = await c.post("https://html.duckduckgo.com/html/", data={"q": query})
        r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out: list[dict] = []
    for res in soup.select("div.result"):
        a = res.select_one("a.result__a")
        if not a:
            continue
        snip = res.select_one(".result__snippet")
        out.append({
            "title": a.get_text(" ", strip=True),
            "url": _unwrap(a.get("href", "")),
            "snippet": snip.get_text(" ", strip=True)[:400] if snip else "",
        })
        if len(out) >= n:
            break
    return out


async def web_search(query: str, max_results: int = 5) -> dict:
    n = max(1, min(int(max_results or 5), 10))
    s = get_settings()
    provider, results = "duckduckgo", []
    if s.tavily_api_key:
        try:
            provider, results = "tavily", await _tavily(query, n)
        except Exception as e:  # noqa: BLE001
            logger.warning("Tavily failed, falling back to DDG: %s", e)
    if not results:
        results = await _ddg(query, n)
        provider = "duckduckgo"
    return {"query": query, "provider": provider, "results": results}
