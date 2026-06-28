from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class ProductInterest(BaseModel):
    name: str
    sku: Optional[str] = None
    interest_score: float = Field(..., ge=0, le=1)


class UpsellOpportunity(BaseModel):
    product: str
    reason: str
    estimated_value: Optional[float] = None


class CrossSellOpportunity(BaseModel):
    product: str
    reason: str


class RecommendedAction(BaseModel):
    action: str
    priority: str  # high/medium/low
    timing: str    # immediate/within_24h/within_week


class OpportunityResponse(BaseModel):
    session_id: str
    purchase_intent_score: float = Field(..., ge=0, le=1)
    intent_level: str                    # high/medium/low
    product_interests: list[ProductInterest]
    customer_tags: list[str]
    repurchase_probability: float = Field(..., ge=0, le=1)
    upsell_opportunities: list[UpsellOpportunity]
    cross_sell_opportunities: list[CrossSellOpportunity]
    pain_points: list[str]
    decision_blockers: list[str]
    recommended_actions: list[RecommendedAction]
    summary: str
    analyzed_at: datetime

    class Config:
        from_attributes = True


class ComplianceViolation(BaseModel):
    type: str           # 违规类型
    content: str        # 违规内容
    severity: str       # high/medium/low
    suggestion: str     # 改进建议


class SentimentPoint(BaseModel):
    turn: int
    sentiment: float    # -1(负面) 到 1(正面)
    label: str          # positive/neutral/negative


class QualityResponse(BaseModel):
    session_id: str
    total_score: float = Field(..., ge=0, le=100)
    grade: str                           # A/B/C/D/E

    first_response_seconds: int
    first_response_score: float
    avg_response_seconds: float
    resolution_status: str               # resolved/partial/unresolved
    resolution_score: float
    attitude_score: float
    compliance_score: float
    compliance_violations: list[ComplianceViolation]
    satisfaction_score: float

    sentiment_trend: list[SentimentPoint]
    highlights: list[str]
    improvement_suggestions: list[str]
    risk_flags: list[str]
    summary: str
    analyzed_at: datetime

    class Config:
        from_attributes = True


# ── 看板 & 报表模型 ──────────────────────────────────────────────

class DashboardOverview(BaseModel):
    period: str
    total_sessions: int
    analyzed_sessions: int
    avg_quality_score: float
    high_intent_count: int               # 高意向商机数
    medium_intent_count: int
    risk_session_count: int              # 风险会话数（投诉/差评风险）
    avg_first_response_seconds: float
    resolution_rate: float               # 解决率
    top_platform: str


class OpportunityFunnel(BaseModel):
    period: str
    total_sessions: int
    has_purchase_intent: int
    high_intent: int
    medium_intent: int
    low_intent: int
    with_upsell: int
    with_cross_sell: int
    top_customer_tags: list[dict]
    top_pain_points: list[dict]


class QualitySummary(BaseModel):
    period: str
    total_analyzed: int
    avg_score: float
    score_distribution: dict            # {A: n, B: n, C: n, D: n, E: n}
    avg_first_response_seconds: float
    resolution_rate: float
    top_violations: list[dict]
    top_risks: list[dict]


class AgentPerformance(BaseModel):
    agent_id: str
    agent_name: Optional[str]
    period: str
    session_count: int
    avg_quality_score: float
    avg_first_response_seconds: float
    resolution_rate: float
    opportunity_conversion_rate: float
    violation_count: int
    rank: int
