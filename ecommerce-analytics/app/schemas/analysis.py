from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class OpportunityResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    session_id: str
    has_opportunity: bool
    opportunity_types: list[str]
    lead_level: Optional[str]
    confidence_score: float
    customer_intent: Optional[str]
    interested_products: list[str]
    price_sensitivity: Optional[str]
    purchase_urgency: Optional[str]
    sentiment_overall: Optional[str]
    churn_risk: Optional[str]
    complaint_detected: bool
    follow_up_action: Optional[str]
    follow_up_priority: Optional[str]
    recommended_products: list[str]
    suggested_discount: Optional[str]
    analyzed_at: datetime


class QualityInspectionResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    session_id: str
    total_score: float
    is_passed: bool
    grade: Optional[str]
    score_attitude: float
    score_timeliness: float
    score_professionalism: float
    score_compliance: float
    score_resolution: float
    first_response_seconds: Optional[float]
    avg_response_seconds: Optional[float]
    max_response_seconds: Optional[float]
    has_sensitive_words: bool
    sensitive_words_found: list[str]
    has_forbidden_content: bool
    missing_greeting: bool
    missing_closing: bool
    missing_solution: bool
    issue_resolved: Optional[bool]
    escalated: bool
    customer_satisfaction: Optional[str]
    highlights: list[str]
    deductions: list[dict]
    improvement_suggestions: list[str]
    inspected_at: datetime


class AnalysisTaskCreate(BaseModel):
    task_type: str = Field(..., pattern="^(opportunity|quality|both)$")
    shop_id: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    session_ids: Optional[list[str]] = None


class AnalysisTaskResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    task_type: str
    status: str
    shop_id: Optional[str]
    date_from: Optional[datetime]
    date_to: Optional[datetime]
    total_sessions: int
    processed_sessions: int
    failed_sessions: int
    error_message: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]


class OpportunityListFilter(BaseModel):
    shop_id: Optional[str] = None
    lead_level: Optional[str] = None
    has_opportunity: Optional[bool] = None
    follow_up_priority: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


class QualityListFilter(BaseModel):
    shop_id: Optional[str] = None
    is_passed: Optional[bool] = None
    grade: Optional[str] = None
    agent_id: Optional[str] = None
    has_sensitive_words: Optional[bool] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


# ---------- 数据看板 ----------

class OpportunityStats(BaseModel):
    total_opportunities: int
    hot_leads: int
    warm_leads: int
    cold_leads: int
    upsell_count: int
    cross_sell_count: int
    win_back_count: int
    avg_confidence: float
    top_interested_products: list[dict]
    opportunity_rate: float  # 有商机会话占比


class QualityStats(BaseModel):
    total_inspected: int
    pass_count: int
    pass_rate: float
    avg_score: float
    grade_distribution: dict[str, int]   # {A: 10, B: 20, ...}
    avg_score_attitude: float
    avg_score_timeliness: float
    avg_score_professionalism: float
    avg_score_compliance: float
    avg_score_resolution: float
    avg_first_response_seconds: float
    sensitive_word_sessions: int
    top_deduction_reasons: list[dict]


class AgentRanking(BaseModel):
    agent_id: str
    agent_name: Optional[str]
    session_count: int
    avg_score: float
    pass_rate: float
    avg_response_seconds: float
    opportunity_rate: float


class AnalyticsDashboard(BaseModel):
    shop_id: Optional[str]
    date_from: Optional[datetime]
    date_to: Optional[datetime]
    total_sessions: int
    analyzed_sessions: int
    opportunity_stats: Optional[OpportunityStats]
    quality_stats: Optional[QualityStats]
    agent_rankings: list[AgentRanking]
    daily_trend: list[dict]   # [{date, session_count, avg_score, opportunity_count}]
