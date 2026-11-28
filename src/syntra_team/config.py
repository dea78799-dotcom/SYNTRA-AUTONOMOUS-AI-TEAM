from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Free rules mode is the default. OpenAI is optional and intentionally disabled.
    ai_mode: str = "free_rules"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    openai_timeout_seconds: float = 30.0
    max_agent_calls_per_run: int = 10
    max_parallel_agents: int = 1
    github_token: str = ""
    github_repository: str = "dea78799-dotcom/SYNTRA-AUTONOMOUS-AI-TEAM"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
