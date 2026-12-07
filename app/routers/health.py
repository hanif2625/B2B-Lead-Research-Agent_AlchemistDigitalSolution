from fastapi import APIRouter

from app import __version__
from app.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    s = get_settings()
    return {"status": "ok", "version": __version__, "env": s.app_env, "model": s.gemini_model,
            "gemini_configured": s.gemini_configured, "supabase_configured": s.supabase_configured,
            "search_provider": "tavily" if s.tavily_api_key else "duckduckgo"}
