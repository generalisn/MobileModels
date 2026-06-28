"""API 请求/响应 Schema（Pydantic 模型）"""

from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# -------- 会话导入 --------

class MessageIn(BaseModel):
    message_id: str
    role: str = Field(..., description="customer | agent | bot")
    content: str
    timestamp: datetime
    agent_id: Optional[str] = None
    is_recalled: bool = False


class SessionIn(BaseModel):
    session_id: str
    shop_id: str
    customer_id: str
    channel: str = Field(default="other", description="taobao|jd|wechat|douyin|app|web|other")
    messages: List[MessageIn]
    started_at: datetime
    ended_at: Optional[datetime] = None
    agent_id: Optional[str] = None
    order_id: Optional[str] = None
    product_ids: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)


class BatchSessionIn(BaseModel):
    sessions: List[SessionIn]


# -------- 商机 --------

class IntentSignalOut(BaseModel):
    intent_type: str
    confidence: float
    matched_keywords: List[str]
    evidence_text: str


class OpportunityOut(BaseModel):
    opportunity_id: str
    session_id: str
    shop_id: str
    customer_id: str
    detected_at: datetime
    score: float
    level: str
    primary_intent: Optional[str]
    intent_signals: List[IntentSignalOut]
    interested_products: List[str]
    competitor_mentions: List[str]
    hot_keywords: List[str]
    score_breakdown: Dict[str, float]
    followup_suggestion: str


class BatchOpportunityOut(BaseModel):
    total: int
    opportunities: List[OpportunityOut]


# -------- 质检 --------

class ViolationOut(BaseModel):
    violation_type: str
    description: str
    evidence: str
    message_id: str
    severity: str
    deduct_score: float


class SentimentPointOut(BaseModel):
    message_id: str
    role: str
    score: float
    label: str
    trigger_words: List[str]


class ResponseMetricsOut(BaseModel):
    first_response_seconds: Optional[float]
    avg_response_seconds: Optional[float]
    max_response_seconds: Optional[float]
    timeout_count: int
    first_response_pass: bool
    avg_response_pass: bool


class QualityScoreOut(BaseModel):
    compliance_score: float
    script_score: float
    response_score: float
    sentiment_score: float
    resolution_score: float
    total_score: float
    grade: str


class QualityReportOut(BaseModel):
    report_id: str
    session_id: str
    shop_id: str
    agent_id: Optional[str]
    inspected_at: datetime
    score: QualityScoreOut
    violations: List[ViolationOut]
    sentiment_points: List[SentimentPointOut]
    response_metrics: Optional[ResponseMetricsOut]
    customer_sentiment_avg: float
    agent_sentiment_avg: float
    is_resolved: bool
    resolution_type: Optional[str]
    improvement_suggestions: List[str]
    has_critical_violation: bool


class BatchQualityOut(BaseModel):
    total: int
    reports: List[QualityReportOut]


# -------- 分析报表 --------

class ShopOverviewOut(BaseModel):
    period_days: int
    total_sessions: int
    quality: Dict[str, Any]
    opportunity: Dict[str, Any]


class AgentPerformanceOut(BaseModel):
    agent_id: str
    rank: int
    session_count: int
    avg_score: float
    max_score: float
    min_score: float
    grade_distribution: Dict[str, int]
    resolution_rate: float
    violation_count: int
    critical_violation_count: int
    avg_customer_sentiment: float
    rank_hint: str


class TrendReportOut(BaseModel):
    quality_trend: List[Dict[str, Any]]
    opportunity_trend: List[Dict[str, Any]]


# -------- 告警 --------

class AlertOut(BaseModel):
    alert_id: str
    alert_type: str
    level: str
    session_id: str
    shop_id: str
    agent_id: Optional[str]
    triggered_at: datetime
    title: str
    description: str
    recommended_action: str
    data: Dict[str, Any]


# -------- 通用 --------

class SuccessResponse(BaseModel):
    success: bool = True
    message: str = "ok"


class ErrorResponse(BaseModel):
    success: bool = False
    error: str
    detail: Optional[str] = None
