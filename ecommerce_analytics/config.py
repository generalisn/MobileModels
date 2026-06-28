from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    database_url: str = "sqlite+aiosqlite:///./ecommerce_analytics.db"
    app_title: str = "电商客服分析平台"
    app_version: str = "1.0.0"

    # 质检评分权重
    qa_weight_first_response: float = 0.15   # 首响时长
    qa_weight_resolution: float = 0.25       # 解决率
    qa_weight_attitude: float = 0.25         # 服务态度
    qa_weight_compliance: float = 0.20       # 合规话术
    qa_weight_satisfaction: float = 0.15     # 客户满意度

    # 商机评分阈值
    opportunity_high_intent_threshold: float = 0.7
    opportunity_medium_intent_threshold: float = 0.4

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
