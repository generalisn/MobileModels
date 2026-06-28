from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "电商客服分析平台"
    APP_ENV: str = "development"
    SECRET_KEY: str = "dev-secret-key"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "sqlite:///./ecommerce_analytics.db"

    ANTHROPIC_API_KEY: str = ""
    CLAUDE_MODEL: str = "claude-sonnet-4-6"

    BATCH_SIZE: int = 10
    QI_SCORE_PASS_THRESHOLD: int = 75
    OPPORTUNITY_CONFIDENCE_THRESHOLD: float = 0.6


settings = Settings()
