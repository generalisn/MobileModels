"""Runtime configuration — reads from environment variables with sensible defaults."""

import os
from dataclasses import dataclass, field


@dataclass
class Settings:
    # Anthropic
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    analysis_model: str = field(default_factory=lambda: os.getenv("ANALYSIS_MODEL", "claude-sonnet-4-6"))

    # App
    app_title: str = "电商客服智能分析平台"
    app_version: str = "1.0.0"
    debug: bool = field(default_factory=lambda: os.getenv("DEBUG", "false").lower() == "true")

    # Quality inspection thresholds (seconds)
    first_response_sla_seconds: int = field(
        default_factory=lambda: int(os.getenv("FIRST_RESPONSE_SLA", "60"))
    )
    avg_response_sla_seconds: int = field(
        default_factory=lambda: int(os.getenv("AVG_RESPONSE_SLA", "120"))
    )

    # Prohibited words — comma-separated env var, with sensible defaults
    prohibited_words: list[str] = field(default_factory=lambda: [
        w.strip()
        for w in os.getenv(
            "PROHIBITED_WORDS",
            "投诉死了,傻,笨,滚,你懂不懂,废话,随便你,不管你,关我什么事"
        ).split(",")
        if w.strip()
    ])

    # Competitor brands to detect
    competitor_brands: list[str] = field(default_factory=lambda: [
        b.strip()
        for b in os.getenv(
            "COMPETITOR_BRANDS",
            "华为,苹果,三星,OPPO,vivo,小米,荣耀,一加,魅族,真我"
        ).split(",")
        if b.strip()
    ])


settings = Settings()
