from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    database_url: str = "sqlite+aiosqlite:///./ecommerce_analytics.db"
    claude_model: str = "claude-sonnet-4-6"

    # 质检评分权重
    qc_weight_response_time: float = 0.15
    qc_weight_attitude: float = 0.25
    qc_weight_professionalism: float = 0.25
    qc_weight_compliance: float = 0.20
    qc_weight_resolution: float = 0.15

    # 禁用词列表
    forbidden_words: list[str] = [
        "不知道", "随便", "不管", "不理", "去别家", "懒得",
        "烦死了", "什么鬼", "你自己看", "我也不清楚"
    ]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
