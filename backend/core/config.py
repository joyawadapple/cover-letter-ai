from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str
    model_fast: str = "claude-haiku-4-5-20251001"
    model_quality: str = "claude-sonnet-4-6"
    claude_timeout_seconds: int = 120
    log_level: str = "INFO"
    allowed_origins: str = "http://localhost:5173"
    search_provider: str = "tavily"  # "tavily" | "claude"
    tavily_api_key: str = ""

    @property
    def origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",")]


settings = Settings()
