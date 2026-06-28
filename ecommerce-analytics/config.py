from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    anthropic_api_key: str = ""
    model: str = "claude-opus-4-8"
    app_title: str = "电商客服智能分析平台"
    app_version: str = "1.0.0"

    # Prohibited words for quality inspection
    prohibited_words: list[str] = [
        "骗子", "傻逼", "垃圾", "去死", "滚", "废物",
        "不买拉倒", "爱买不买", "随便", "不知道", "没空"
    ]

    # Follow-up priority thresholds
    hot_threshold: float = 7.5
    warm_threshold: float = 5.0

    # Quality pass score
    quality_pass_score: float = 70.0


settings = Settings()
