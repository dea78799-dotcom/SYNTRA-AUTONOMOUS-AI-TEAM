from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # External AI calls are opt-in. The default never sends data outside this app.
    ai_mode: str = "free_rules"
    api_token: str = ""
    public_base_url: str = ""
    memory_db: str = "data/syntra_memory.sqlite3"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_timeout_seconds: float = 20.0
    gemini_max_output_tokens: int = 512
    max_agent_calls_per_run: int = 9
    backup_interval_seconds: int = 0
    backup_retention_count: int = 7
    backup_dir: str = "data/backups"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="SYNTRA_",
        extra="ignore",
    )


settings = Settings()
