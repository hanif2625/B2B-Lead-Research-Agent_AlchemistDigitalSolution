
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    app_name: str = "B2B Lead Agent"
    app_env: str = "development"
    log_level: str = "INFO"
    api_key: str = ""
    cors_origins: str = "*"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_temperature: float = 0.3
    gemini_max_output_tokens: int = 8192

    supabase_url: str = ""
    supabase_service_role_key: str = ""

    tavily_api_key: str = ""

    http_timeout_seconds: float = 20.0
    scrape_max_chars: int = 12000
    agent_max_iterations: int = 8
    min_icp_score_for_outreach: int = 60
    max_batch_size: int = 5
    max_concurrent_jobs: int = 2
    max_stored_jobs: int = 200

    sender_name: str = "Muhammad Hanif"
    sender_company: str = "Website Developer & Tool Creator"
    sender_email: str = "hanifmazari5@gmail.com"
    sender_value_proposition: str = (
        "We help businesses grow with professional websites, "
        "WordPress development, e-commerce solutions, and custom web tools."
    )
    sender_offer: str = (
        "Free initial consultation and website requirements assessment."
    )

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_role_key)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()] or ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()

