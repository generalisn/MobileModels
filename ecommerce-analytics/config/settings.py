from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_title: str = "电商客服分析系统"
    app_version: str = "1.0.0"
    database_url: str = "sqlite+aiosqlite:///./ecommerce_analytics.db"
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-4-6"

    # Quality inspection thresholds
    max_response_seconds: int = 120       # 首次回复超时阈值（秒）
    min_quality_score: float = 60.0       # 质检合格线
    forbidden_words: list[str] = [
        "假货", "骗子", "去别家", "不管了", "随便", "烦死了"
    ]
    required_phrases: list[str] = [
        "您好", "感谢", "请问", "祝您"
    ]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
