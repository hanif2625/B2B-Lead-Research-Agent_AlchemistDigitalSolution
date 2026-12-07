"""Tool declarations (what Gemini sees) + safe executor (what we run)."""
import asyncio
import logging
import time
from typing import Any, Awaitable, Callable

from app.tools.company_signals import SIGNAL_QUERIES, find_company_signals
from app.tools.web_scraper import scrape_webpage
from app.tools.web_search import web_search

logger = logging.getLogger(__name__)
TOOL_TIMEOUT_SECONDS = 45

TOOL_DECLARATIONS: list[dict] = [
    {
        "name": "web_search",
        "description": "Search the web. Use for finding a company's official website, profiles, funding, news, "
                       "executives and general facts. Returns title, url, snippet per result.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "query": {"type": "STRING", "description": "Specific search query, e.g. 'Acme Corp headquarters employees'"},
                "max_results": {"type": "INTEGER", "description": "Results to return, 1-10 (default 5)"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "scrape_webpage",
        "description": "Fetch a public web page and extract title, description, readable text, emails, useful links "
                       "(about/careers/pricing...) and detected technologies. Use on the company homepage first, "
                       "then on about/careers/customers pages.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "url": {"type": "STRING", "description": "Full URL or domain, e.g. https://acme.com/about"},
                "max_chars": {"type": "INTEGER", "description": "Max text characters to return (default 12000)"},
            },
            "required": ["url"],
        },
    },
    {
        "name": "find_company_signals",
        "description": "Run focused searches for buying signals of a company: funding, hiring, news, leadership, "
                       "tech_stack. Returns grouped search results per signal type.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "company_name": {"type": "STRING", "description": "Company name"},
                "signal_types": {
                    "type": "ARRAY",
                    "items": {"type": "STRING", "enum": list(SIGNAL_QUERIES)},
                    "description": "Subset of: " + ", ".join(SIGNAL_QUERIES) + " (default: funding, hiring, news, leadership)",
                },
            },
            "required": ["company_name"],
        },
    },
]

TOOL_FUNCTIONS: dict[str, Callable[..., Awaitable[dict]]] = {
    "web_search": web_search,
    "scrape_webpage": scrape_webpage,
    "find_company_signals": find_company_signals,
}


async def execute_tool(name: str, args: dict[str, Any]) -> tuple[dict, bool, int]:
    """Returns (result, ok, duration_ms). Never raises; errors are returned to the model."""
    start = time.perf_counter()
    fn = TOOL_FUNCTIONS.get(name)
    if fn is None:
        return {"error": f"Unknown tool '{name}'"}, False, 0
    try:
        result = await asyncio.wait_for(fn(**args), timeout=TOOL_TIMEOUT_SECONDS)
        ok = "error" not in result
    except TypeError as e:
        result, ok = {"error": f"Bad arguments for {name}: {e}"}, False
    except asyncio.TimeoutError:
        result, ok = {"error": f"{name} timed out"}, False
    except Exception as e:  # noqa: BLE001
        logger.warning("Tool %s failed: %s", name, e)
        result, ok = {"error": str(e)[:300]}, False
    return result, ok, int((time.perf_counter() - start) * 1000)
