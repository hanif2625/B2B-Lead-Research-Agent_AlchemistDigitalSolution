from functools import lru_cache

from supabase import Client, create_client

from app.config import get_settings
from app.exceptions import ConfigError


@lru_cache
def get_supabase() -> Client:
    s = get_settings()
    if not s.supabase_configured:
        raise ConfigError("Supabase is not configured. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env")
    return create_client(s.supabase_url, s.supabase_service_role_key)
