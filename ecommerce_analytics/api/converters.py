"""Schema <-> Model 转换工具"""

from __future__ import annotations
from datetime import datetime

from ..models.chat import ChatSession, ChannelType, Message, MessageRole
from ..models.opportunity import Opportunity
from ..models.quality import QualityReport
from .schemas import (
    AgentPerformanceOut,
    AlertOut,
    IntentSignalOut,
    MessageIn,
    OpportunityOut,
    QualityReportOut,
    QualityScoreOut,
    ResponseMetricsOut,
    SentimentPointOut,
    SessionIn,
    ViolationOut,
)
from ..analytics.alert_engine import Alert


def session_in_to_model(data: SessionIn) -> ChatSession:
    messages = [_msg_in_to_model(m) for m in data.messages]
    try:
        channel = ChannelType(data.channel)
    except ValueError:
        channel = ChannelType.OTHER
    return ChatSession(
        session_id=data.session_id,
        shop_id=data.shop_id,
        customer_id=data.customer_id,
        channel=channel,
        messages=messages,
        started_at=data.started_at,
        ended_at=data.ended_at,
        agent_id=data.agent_id,
        order_id=data.order_id,
        product_ids=data.product_ids,
        tags=data.tags,
    )


def _msg_in_to_model(m: MessageIn) -> Message:
    try:
        role = MessageRole(m.role)
    except ValueError:
        role = MessageRole.AGENT
    return Message(
        message_id=m.message_id,
        session_id="",  # back-filled by pipeline
        role=role,
        content=m.content,
        timestamp=m.timestamp,
        agent_id=m.agent_id,
        is_recalled=m.is_recalled,
    )


def opportunity_to_out(o: Opportunity) -> OpportunityOut:
    return OpportunityOut(
        opportunity_id=o.opportunity_id,
        session_id=o.session_id,
        shop_id=o.shop_id,
        customer_id=o.customer_id,
        detected_at=o.detected_at,
        score=o.score,
        level=o.level.value,
        primary_intent=o.primary_intent.value if o.primary_intent else None,
        intent_signals=[
            IntentSignalOut(
                intent_type=s.intent_type.value,
                confidence=s.confidence,
                matched_keywords=s.matched_keywords,
                evidence_text=s.evidence_text,
            )
            for s in o.intent_signals
        ],
        interested_products=o.interested_products,
        competitor_mentions=o.competitor_mentions,
        hot_keywords=o.hot_keywords,
        score_breakdown=o.score_breakdown,
        followup_suggestion=o.followup_suggestion,
    )


def quality_report_to_out(r: QualityReport) -> QualityReportOut:
    score_out = QualityScoreOut(
        compliance_score=r.score.compliance_score,
        script_score=r.score.script_score,
        response_score=r.score.response_score,
        sentiment_score=r.score.sentiment_score,
        resolution_score=r.score.resolution_score,
        total_score=r.score.total_score,
        grade=r.score.grade,
    )
    violations_out = [
        ViolationOut(
            violation_type=v.violation_type.value,
            description=v.description,
            evidence=v.evidence,
            message_id=v.message_id,
            severity=v.severity,
            deduct_score=v.deduct_score,
        )
        for v in r.violations
    ]
    sentiment_out = [
        SentimentPointOut(
            message_id=p.message_id,
            role=p.role,
            score=p.score,
            label=p.label.value,
            trigger_words=p.trigger_words,
        )
        for p in r.sentiment_points
    ]
    metrics_out = None
    if r.response_metrics:
        m = r.response_metrics
        metrics_out = ResponseMetricsOut(
            first_response_seconds=m.first_response_seconds,
            avg_response_seconds=m.avg_response_seconds,
            max_response_seconds=m.max_response_seconds,
            timeout_count=m.timeout_count,
            first_response_pass=m.first_response_pass,
            avg_response_pass=m.avg_response_pass,
        )
    return QualityReportOut(
        report_id=r.report_id,
        session_id=r.session_id,
        shop_id=r.shop_id,
        agent_id=r.agent_id,
        inspected_at=r.inspected_at,
        score=score_out,
        violations=violations_out,
        sentiment_points=sentiment_out,
        response_metrics=metrics_out,
        customer_sentiment_avg=r.customer_sentiment_avg,
        agent_sentiment_avg=r.agent_sentiment_avg,
        is_resolved=r.is_resolved,
        resolution_type=r.resolution_type,
        improvement_suggestions=r.improvement_suggestions,
        has_critical_violation=r.has_critical_violation,
    )


def alert_to_out(a: Alert) -> AlertOut:
    return AlertOut(
        alert_id=a.alert_id,
        alert_type=a.alert_type.value,
        level=a.level.value,
        session_id=a.session_id,
        shop_id=a.shop_id,
        agent_id=a.agent_id,
        triggered_at=a.triggered_at,
        title=a.title,
        description=a.description,
        recommended_action=a.recommended_action,
        data=a.data,
    )
