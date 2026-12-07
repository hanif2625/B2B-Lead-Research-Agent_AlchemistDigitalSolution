"""Tool 3: find_company_signals. Focused searches for funding / hiring / news / leadership / tech signals."""
import asyncio

from app.tools.web_search import web_search

SIGNAL_QUERIES = {
    "funding": "{c} funding round raised investors valuation",
    "hiring": "{c} hiring open roles careers jobs",
    "news": "{c} latest news announcement partnership launch",
    "leadership": "{c} CEO CTO CRO VP leadership team executives",
    "tech_stack": "{c} technology stack tools software uses",
}
DEFAULT_SIGNALS = ["funding", "hiring", "news", "leadership"]


async def find_company_signals(company_name: str, signal_types: list[str] | None = None) -> dict:
    wanted = [t for t in (signal_types or DEFAULT_SIGNALS) if t in SIGNAL_QUERIES] or DEFAULT_SIGNALS

    async def one(kind: str):
        try:
            res = await web_search(SIGNAL_QUERIES[kind].format(c=company_name), max_results=4)
            return kind, res["results"]
        except Exception as e:  # noqa: BLE001
            return kind, [{"error": str(e)[:200]}]

    pairs = await asyncio.gather(*(one(k) for k in wanted))
    return {"company": company_name, "signals": {k: v for k, v in pairs}}
