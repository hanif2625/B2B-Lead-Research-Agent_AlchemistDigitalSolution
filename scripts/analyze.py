"""CLI test without API/DB:  python -m scripts.analyze "Stripe" --website stripe.com [--no-outreach]"""
import argparse
import asyncio
import json

from app.models import AnalyzeRequest
from app.services.pipeline import run_analysis


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("company")
    p.add_argument("--website")
    p.add_argument("--no-outreach", action="store_true")
    a = p.parse_args()
    result = await run_analysis(AnalyzeRequest(company_name=a.company, website=a.website,
                                               generate_outreach=not a.no_outreach))
    print(json.dumps(result.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    asyncio.run(main())
