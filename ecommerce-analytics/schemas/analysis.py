from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from models.database import IntentLevel, QCResult


class OpportunityOut(BaseModel):
    id: str
    conversation_id: str
    intent_level: IntentLevel
    conversion_prob: float
    interested_products: list[dict]
    price_range: Optional[str]
    budget_sensitive: bool
    competitor_mentions: list[str]
    follow_up_priority: int
    follow_up_action: Optional[str]
    customer_tags: list[str]
    key_quotes: list[str]
    summary: Optional[str]
    analyzed_at: datetime

    model_config = {"from_attributes": True}


class QualityOut(BaseModel):
    id: str
    conversation_id: str
    total_score: float
    result: QCResult
    score_response_time: float
    score_attitude: float
    score_professionalism: float
    score_compliance: float
    score_resolution: float
    avg_response_seconds: Optional[float]
    max_response_seconds: Optional[float]
    forbidden_words_hit: list[str]
    required_phrases_hit: list[str]
    required_phrases_miss: list[str]
    issue_resolved: Optional[bool]
    customer_sentiment: Optional[str]
    agent_sentiment: Optional[str]
    deduction_reasons: list[str]
    highlights: list[str]
    ai_comment: Optional[str]
    inspected_at: datetime

    model_config = {"from_attributes": True}


class DashboardStats(BaseModel):
    period: str
    total_conversations: int
    analyzed_conversations: int
    # 商机
    high_intent_count: int
    medium_intent_count: int
    low_intent_count: int
    avg_conversion_prob: float
    top_interested_products: list[dict]
    top_competitor_mentions: list[dict]
    # 质检
    qc_pass_count: int
    qc_fail_count: int
    qc_review_count: int
    avg_quality_score: float
    avg_response_seconds: float
    # 趋势（按日）
    daily_stats: list[dict]


class AgentLeaderboard(BaseModel):
    agent_id: str
    agent_name: Optional[str]
    conversation_count: int
    avg_quality_score: float
    pass_rate: float
    avg_response_seconds: float
    high_intent_rate: float
