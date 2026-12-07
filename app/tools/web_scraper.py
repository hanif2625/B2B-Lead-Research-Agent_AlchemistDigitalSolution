"""Tool 2: scrape_webpage. SSRF-safe page fetcher + extractor."""
import asyncio
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import get_settings
from app.utils import normalize_url

UA = "Mozilla/5.0 (compatible; B2BLeadAgent/0.2; +research)"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
INTERESTING = ("about", "career", "jobs", "team", "leadership", "pricing", "customers", "blog", "news", "press", "contact", "product")
TECH_SIGNATURES = {
    "HubSpot": ["js.hs-scripts.com", "hubspot"], "Salesforce": ["salesforce.com", "pardot"],
    "Marketo": ["munchkin.marketo"], "Segment": ["cdn.segment.com"], "Intercom": ["widget.intercom.io"],
    "Drift": ["js.driftt.com"], "Zendesk": ["zdassets.com"], "Stripe": ["js.stripe.com"],
    "Google Tag Manager": ["googletagmanager.com"], "Shopify": ["cdn.shopify.com"],
    "WordPress": ["wp-content"], "Next.js": ["_next/static", "__next_data__"], "Webflow": ["webflow.com"],
    "Cloudflare": ["cdnjs.cloudflare.com", "__cf_"], "Hotjar": ["static.hotjar.com"],
}


def _is_public_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            return False
    return True


async def _safe_get(url: str, timeout: float) -> httpx.Response:
    current = url
    async with httpx.AsyncClient(timeout=timeout, headers={"User-Agent": UA}, follow_redirects=False) as c:
        for _ in range(4):
            p = urlparse(current)
            if p.scheme not in ("http", "https") or not p.hostname:
                raise ValueError("Only http/https URLs are allowed")
            if not await asyncio.to_thread(_is_public_host, p.hostname):
                raise ValueError("Blocked: host is not a public address")
            r = await c.get(current)
            if r.is_redirect and r.headers.get("location"):
                current = urljoin(current, r.headers["location"])
                continue
            r.raise_for_status()
            return r
    raise ValueError("Too many redirects")


async def scrape_webpage(url: str, max_chars: int | None = None) -> dict:
    s = get_settings()
    limit = max(1000, min(int(max_chars or s.scrape_max_chars), 30000))
    target = normalize_url(url)
    if not target:
        return {"error": "Empty URL"}
    try:
        r = await _safe_get(target, s.http_timeout_seconds)
    except Exception as e:  # noqa: BLE001
        return {"url": target, "error": str(e)[:300]}

    html = r.text
    low = html.lower()
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else ""
    meta = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
    description = (meta.get("content") or "").strip() if meta else ""

    links: dict[str, str] = {}
    for a in soup.find_all("a", href=True):
        full = urljoin(str(r.url), a["href"])
        for kw in INTERESTING:
            if kw in full.lower() and kw not in links and urlparse(full).scheme in ("http", "https"):
                links[kw] = full

    for tag in soup(["script", "style", "noscript", "svg", "iframe"]):
        tag.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))

    return {
        "url": str(r.url),
        "title": title,
        "meta_description": description,
        "text": text[:limit],
        "text_truncated": len(text) > limit,
        "emails_found": sorted(set(EMAIL_RE.findall(html)))[:10],
        "useful_links": links,
        "detected_technologies": sorted(t for t, sigs in TECH_SIGNATURES.items() if any(x in low for x in sigs)),
    }
