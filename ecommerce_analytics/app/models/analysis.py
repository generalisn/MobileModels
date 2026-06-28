from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


# ── 商机挖掘模型 ──────────────────────────────────────────────────────────────

class IntentCategory(str, Enum):
    PURCHASE_INTENT = "purchase_intent"       # 明确购买意向
    PRICE_INQUIRY = "price_inquiry"           # 询价比价
    PRODUCT_CONSULT = "product_consult"       # 产品咨询
    COMPETITOR_MENTION = "competitor_mention" # 提及竞品
    REPURCHASE = "repurchase"                 # 复购信号
    UPSELL_OPPORTUNITY = "upsell_opportunity" # 增购机会
    REFERRAL_HINT = "referral_hint"           # 转介绍意向
    NO_INTENT = "no_intent"


class OpportunityPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class IntentSignal:
    category: IntentCategory
    confidence: float          # 0.0–1.0
    evidence_text: str         # 触发该信号的原始文本
    message_id: str
    suggested_action: str      # 建议的跟进动作


@dataclass
class CustomerProfile:
    customer_id: str
    inferred_budget: Optional[str]        # 如 "2000-3000元"
    interested_categories: List[str]
    pain_points: List[str]
    preferred_brands: List[str]
    sensitivity: str                      # price / quality / service / speed


@dataclass
class OpportunityRecord:
    opportunity_id: str
    conversation_id: str
    customer_id: str
    priority: OpportunityPriority
    intent_signals: List[IntentSignal]
    customer_profile: CustomerProfile
    opportunity_score: float              # 0–100
    recommended_products: List[str]
    follow_up_action: str
    follow_up_deadline: Optional[datetime]
    created_at: datetime
    competitor_mentions: List[str] = field(default_factory=list)


# ── 质检分析模型 ──────────────────────────────────────────────────────────────

class ViolationType(str, Enum):
    FORBIDDEN_WORD = "forbidden_word"           # 违禁词
    NEGATIVE_SENTIMENT = "negative_sentiment"   # 负面情绪/态度恶劣
    SCRIPT_DEVIATION = "script_deviation"       # 偏离话术
    SLOW_RESPONSE = "slow_response"             # 响应超时
    PROMISE_VIOLATION = "promise_violation"     # 承诺违规（如随意承诺退款）
    PRIVACY_LEAK = "privacy_leak"               # 客户隐私泄露风险
    COMPLAINT_MISHANDLE = "complaint_mishandle" # 投诉处理不当


class SentimentLabel(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    VERY_NEGATIVE = "very_negative"


@dataclass
class QAViolation:
    violation_id: str
    type: ViolationType
    severity: str           # critical / major / minor
    message_id: str
    evidence_text: str
    description: str
    deduction_points: float


@dataclass
class ScriptAdherence:
    greeting_correct: bool
    identity_disclosed: bool
    closing_correct: bool
    empathy_expressed: bool
    solution_offered: bool
    adherence_score: float  # 0–100


@dataclass
class ResponseTimeStats:
    first_reply_seconds: Optional[float]
    avg_reply_seconds: float
    max_reply_seconds: float
    timeout_count: int        # 超过阈值次数（默认60s）
    timeout_threshold_seconds: int = 60


@dataclass
class SentimentTimeline:
    customer_overall: SentimentLabel
    agent_overall: SentimentLabel
    escalation_detected: bool       # 情绪升级
    turning_points: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class QAReport:
    report_id: str
    conversation_id: str
    agent_id: str
    agent_name: str
    inspected_at: datetime
    total_score: float              # 0–100
    dimension_scores: Dict[str, float]   # 各维度得分
    violations: List[QAViolation]
    script_adherence: ScriptAdherence
    response_time_stats: ResponseTimeStats
    sentiment_timeline: SentimentTimeline
    resolution_achieved: bool
    customer_satisfaction_inferred: Optional[str]  # high/medium/low
    inspector_notes: str = ""


# ── 汇总报表模型 ──────────────────────────────────────────────────────────────

@dataclass
class AgentPerformanceSummary:
    agent_id: str
    agent_name: str
    period_start: datetime
    period_end: datetime
    total_conversations: int
    avg_qa_score: float
    avg_first_reply_seconds: float
    resolution_rate: float
    violation_count: int
    opportunity_conversion_rate: float
    score_trend: List[float] = field(default_factory=list)


@dataclass
class TeamDashboard:
    period_start: datetime
    period_end: datetime
    total_conversations: int
    avg_team_qa_score: float
    total_opportunities: int
    high_priority_opportunities: int
    top_violation_types: List[Dict[str, Any]]
    agent_rankings: List[AgentPerformanceSummary]
    daily_stats: List[Dict[str, Any]] = field(default_factory=list)
