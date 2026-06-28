"""
Pydantic data models for the analytics platform.

Hierarchy:
  ConversationMessage  — single turn (user or agent)
  Conversation         — full session with metadata
  OpportunityResult    — business-opportunity mining output
  QualityResult        — quality-inspection output
  AnalysisReport       — combined result for one conversation
  BatchRequest/Result  — batch analysis wrappers
  SummaryStats         — aggregated dashboard metrics
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ── Enums ────────────────────────────────────────────────────────────────────

class SenderRole(str, Enum):
    USER = "user"       # customer
    AGENT = "agent"     # customer service rep
    BOT = "bot"         # chatbot / auto-reply


class IntentLevel(str, Enum):
    """Purchase intent grading (A = hottest)."""
    A = "A"  # 强意向：明确询价/下单/催单
    B = "B"  # 中意向：对比选型、反复咨询
    C = "C"  # 弱意向：泛泛了解、暂无购买信号
    D = "D"  # 无意向：纯售后/投诉/闲聊


class PurchaseStage(str, Enum):
    AWARENESS = "awareness"         # 认知阶段
    CONSIDERATION = "consideration" # 对比考虑
    DECISION = "decision"           # 决策阶段
    REPURCHASE = "repurchase"       # 复购/追加
    POST_SALE = "post_sale"         # 纯售后


class QualityGrade(str, Enum):
    EXCELLENT = "优秀"   # 90-100
    GOOD = "良好"        # 75-89
    PASS = "合格"        # 60-74
    FAIL = "不合格"      # 0-59


class AlertLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


# ── Input models ──────────────────────────────────────────────────────────────

class ConversationMessage(BaseModel):
    id: str = Field(..., description="消息唯一ID")
    sender_role: SenderRole
    sender_id: str = Field(..., description="发送者ID（客服工号/用户ID）")
    content: str
    timestamp: datetime
    message_type: str = Field(default="text", description="text | image | order | product_card")


class Conversation(BaseModel):
    conversation_id: str = Field(..., description="会话唯一ID")
    platform: str = Field(default="unknown", description="淘宝/京东/拼多多/抖音/自有APP")
    channel: str = Field(default="im", description="im | phone | email | social")
    agent_id: Optional[str] = Field(None, description="接待客服工号")
    agent_name: Optional[str] = None
    customer_id: str
    customer_tier: Optional[str] = Field(None, description="普通/银牌/金牌/钻石")
    product_category: Optional[str] = Field(None, description="主要咨询品类")
    messages: list[ConversationMessage]
    started_at: datetime
    ended_at: Optional[datetime] = None
    tags: list[str] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)


# ── Opportunity Mining output ─────────────────────────────────────────────────

class ProductInterest(BaseModel):
    product_name: str
    model_or_sku: Optional[str] = None
    interest_signals: list[str] = Field(description="触发判断的原话片段")
    price_point_mentioned: Optional[str] = None


class OpportunityResult(BaseModel):
    conversation_id: str
    intent_level: IntentLevel
    purchase_stage: PurchaseStage
    opportunity_score: float = Field(ge=0, le=100, description="商机评分 0-100")

    products_of_interest: list[ProductInterest] = Field(default_factory=list)
    budget_signals: list[str] = Field(default_factory=list, description="预算相关原话")
    competitor_mentions: list[str] = Field(default_factory=list, description="提到的竞品")
    price_sensitivity: str = Field(default="unknown", description="high/medium/low/unknown")

    follow_up_priority: str = Field(description="immediate / within_24h / within_week / no_action")
    follow_up_suggestions: list[str] = Field(default_factory=list, description="跟进话术建议")

    key_pain_points: list[str] = Field(default_factory=list, description="客户核心痛点")
    upsell_opportunities: list[str] = Field(default_factory=list, description="增购/连带销售机会")

    summary: str = Field(description="商机摘要（1-2句话）")
    analyzed_at: datetime = Field(default_factory=datetime.utcnow)


# ── Quality Inspection output ─────────────────────────────────────────────────

class ResponseTimeStats(BaseModel):
    first_response_seconds: Optional[float] = None
    avg_response_seconds: Optional[float] = None
    max_response_seconds: Optional[float] = None
    first_response_sla_met: Optional[bool] = None
    avg_response_sla_met: Optional[bool] = None


class ProhibitedWordHit(BaseModel):
    word: str
    message_id: str
    context_snippet: str


class ScoreBreakdown(BaseModel):
    response_timeliness: float = Field(ge=0, le=20, description="响应及时性 /20")
    issue_resolution: float = Field(ge=0, le=25, description="问题解决率 /25")
    service_attitude: float = Field(ge=0, le=20, description="服务态度 /20")
    script_compliance: float = Field(ge=0, le=15, description="话术规范 /15")
    professionalism: float = Field(ge=0, le=10, description="专业度 /10")
    complaint_risk: float = Field(ge=0, le=10, description="投诉风险（反向）/10")


class QualityResult(BaseModel):
    conversation_id: str
    agent_id: Optional[str] = None

    total_score: float = Field(ge=0, le=100, description="综合质检评分")
    grade: QualityGrade

    score_breakdown: ScoreBreakdown
    response_time_stats: ResponseTimeStats

    prohibited_word_hits: list[ProhibitedWordHit] = Field(default_factory=list)
    compliance_issues: list[str] = Field(default_factory=list, description="话术合规问题列表")
    positive_highlights: list[str] = Field(default_factory=list, description="优秀服务亮点")

    issue_resolved: Optional[bool] = None
    customer_sentiment: str = Field(default="neutral", description="positive/neutral/negative/escalated")
    complaint_risk_level: AlertLevel = Field(default=AlertLevel.LOW)

    improvement_suggestions: list[str] = Field(default_factory=list)
    summary: str = Field(description="质检摘要（1-2句话）")
    analyzed_at: datetime = Field(default_factory=datetime.utcnow)


# ── Combined report ───────────────────────────────────────────────────────────

class AnalysisReport(BaseModel):
    conversation_id: str
    opportunity: Optional[OpportunityResult] = None
    quality: Optional[QualityResult] = None
    processing_time_ms: Optional[float] = None


# ── Batch API ─────────────────────────────────────────────────────────────────

class BatchAnalysisRequest(BaseModel):
    conversations: list[Conversation]
    run_opportunity: bool = True
    run_quality: bool = True


class BatchAnalysisResult(BaseModel):
    total: int
    succeeded: int
    failed: int
    reports: list[AnalysisReport]
    errors: list[dict] = Field(default_factory=list)


# ── Dashboard / aggregated stats ──────────────────────────────────────────────

class OpportunityFunnelItem(BaseModel):
    intent_level: IntentLevel
    count: int
    percentage: float
    avg_score: float


class AgentPerformance(BaseModel):
    agent_id: str
    agent_name: Optional[str] = None
    total_conversations: int
    avg_quality_score: float
    avg_first_response_seconds: Optional[float] = None
    complaint_count: int
    excellent_rate: float   # 优秀率
    fail_rate: float        # 不合格率


class SummaryStats(BaseModel):
    period_start: datetime
    period_end: datetime
    total_conversations: int

    # Quality
    avg_quality_score: float
    grade_distribution: dict[str, int]   # {"优秀": 12, "良好": 34, ...}
    complaint_risk_high_count: int
    prohibited_word_hit_count: int
    sla_compliance_rate: Optional[float] = None

    # Opportunity
    opportunity_funnel: list[OpportunityFunnelItem]
    top_competitor_mentions: list[dict]   # [{"brand": "华为", "count": 8}]
    avg_opportunity_score: float
    high_value_lead_count: int            # intent A+B

    # Agent performance
    agent_performance: list[AgentPerformance]
