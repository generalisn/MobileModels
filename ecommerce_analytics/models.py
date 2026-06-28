from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
import uuid


def new_id() -> str:
    return str(uuid.uuid4())


# ── Conversation ──────────────────────────────────────────────────────────────

class MessageIn(BaseModel):
    role: str = Field(..., pattern="^(agent|customer|system)$")
    content: str
    sent_at: str
    response_time_s: Optional[float] = None


class ConversationIn(BaseModel):
    session_id: str
    agent_id: Optional[str] = None
    agent_name: Optional[str] = None
    customer_id: Optional[str] = None
    channel: str = "chat"
    started_at: str
    ended_at: Optional[str] = None
    status: str = "closed"
    tags: List[str] = []
    messages: List[MessageIn] = []


class ConversationOut(BaseModel):
    id: str
    session_id: str
    agent_id: Optional[str]
    agent_name: Optional[str]
    customer_id: Optional[str]
    channel: str
    started_at: str
    ended_at: Optional[str]
    status: str
    tags: List[str]
    created_at: str


# ── Opportunity ───────────────────────────────────────────────────────────────

class OpportunityResult(BaseModel):
    id: str
    conversation_id: str
    opportunity_type: str
    confidence: float
    signals: List[str]
    product_hints: List[str]
    priority: str
    processed_at: str


# ── Quality ───────────────────────────────────────────────────────────────────

class QualityResult(BaseModel):
    id: str
    conversation_id: str
    total_score: float
    response_time_score: float
    resolution_score: float
    attitude_score: float
    compliance_score: float
    empathy_score: float
    first_response_s: Optional[float]
    avg_response_s: Optional[float]
    message_count: int
    violations: List[str]
    highlights: List[str]
    grade: str
    processed_at: str


# ── Alert Rule ────────────────────────────────────────────────────────────────

class AlertRuleIn(BaseModel):
    name: str
    rule_type: str
    condition: str
    threshold: Optional[float] = None
    enabled: bool = True


class AlertRuleOut(AlertRuleIn):
    id: str
    created_at: str


# ── Reports ───────────────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    total_conversations: int
    avg_quality_score: float
    high_opportunity_count: int
    active_alerts: int
    top_opportunity_types: List[dict]
    quality_distribution: dict
    agent_leaderboard: List[dict]
    daily_trend: List[dict]


class BatchAnalysisResult(BaseModel):
    processed: int
    opportunities_found: int
    quality_issues: int
    errors: List[str]
