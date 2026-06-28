"""
Quality Inspection Engine

Combines rule-based metrics (response time, prohibited words) with
LLM-powered scoring across 6 dimensions to produce QualityResult.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime

import anthropic

from .config import settings
from .models import (
    AlertLevel,
    Conversation,
    ProhibitedWordHit,
    QualityGrade,
    QualityResult,
    ResponseTimeStats,
    ScoreBreakdown,
    SenderRole,
)
from .prompts import QUALITY_SYSTEM, QUALITY_USER

logger = logging.getLogger(__name__)


# ── Rule-based pre-processors ─────────────────────────────────────────────────

def _compute_response_times(conv: Conversation) -> ResponseTimeStats:
    """
    Calculate first/average/max agent response latency from message timestamps.
    Only counts transitions where the previous message was from a customer.
    """
    messages = sorted(conv.messages, key=lambda m: m.timestamp)
    response_gaps: list[float] = []
    first_response: float | None = None

    for i, msg in enumerate(messages):
        if msg.sender_role != SenderRole.AGENT:
            continue
        # Find the most recent preceding customer message
        for j in range(i - 1, -1, -1):
            prev = messages[j]
            if prev.sender_role == SenderRole.USER:
                gap = (msg.timestamp - prev.timestamp).total_seconds()
                if gap >= 0:
                    response_gaps.append(gap)
                    if first_response is None:
                        first_response = gap
                break

    if not response_gaps:
        return ResponseTimeStats()

    avg = sum(response_gaps) / len(response_gaps)
    return ResponseTimeStats(
        first_response_seconds=first_response,
        avg_response_seconds=avg,
        max_response_seconds=max(response_gaps),
        first_response_sla_met=(
            first_response <= settings.first_response_sla_seconds
            if first_response is not None else None
        ),
        avg_response_sla_met=avg <= settings.avg_response_sla_seconds,
    )


def _detect_prohibited_words(conv: Conversation) -> list[ProhibitedWordHit]:
    hits: list[ProhibitedWordHit] = []
    for msg in conv.messages:
        if msg.sender_role != SenderRole.AGENT:
            continue
        for word in settings.prohibited_words:
            if word in msg.content:
                snippet_start = max(0, msg.content.find(word) - 20)
                snippet = msg.content[snippet_start: snippet_start + 60]
                hits.append(ProhibitedWordHit(
                    word=word,
                    message_id=msg.id,
                    context_snippet=f"...{snippet}...",
                ))
    return hits


def _build_conversation_text(conv: Conversation) -> str:
    lines: list[str] = []
    for msg in sorted(conv.messages, key=lambda m: m.timestamp):
        role_label = {
            SenderRole.USER: "【客户】",
            SenderRole.AGENT: "【客服】",
            SenderRole.BOT: "【机器人】",
        }.get(msg.sender_role, "【未知】")
        ts = msg.timestamp.strftime("%H:%M:%S")
        lines.append(f"{ts} {role_label} {msg.content}")
    return "\n".join(lines)


def _grade(score: float) -> QualityGrade:
    if score >= 90:
        return QualityGrade.EXCELLENT
    if score >= 75:
        return QualityGrade.GOOD
    if score >= 60:
        return QualityGrade.PASS
    return QualityGrade.FAIL


def _parse_llm_response(raw: str, conversation_id: str) -> dict:
    cleaned = re.sub(r"```(?:json)?\s*", "", raw).replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error(
            "Failed to parse LLM JSON for conversation %s: %s\nRaw: %s",
            conversation_id, exc, raw[:500]
        )
        raise ValueError(f"LLM returned invalid JSON: {exc}") from exc


# ── Main entry-point ──────────────────────────────────────────────────────────

def analyze_quality(conv: Conversation) -> QualityResult:
    """
    Run quality inspection on a single conversation.

    Rule-based metrics (response time, prohibited words) are computed
    first and injected into the LLM prompt as context so the model can
    score more accurately.
    """
    response_stats = _compute_response_times(conv)
    prohibited_hits = _detect_prohibited_words(conv)

    # Serialize pre-computed metrics for the prompt
    stats_text = (
        f"首响时长: {response_stats.first_response_seconds:.1f}s "
        f"(SLA {'达标' if response_stats.first_response_sla_met else '未达标'}), "
        f"平均响应: {response_stats.avg_response_seconds:.1f}s"
        if response_stats.first_response_seconds is not None
        else "无法计算（数据缺失）"
    )
    hits_text = (
        "、".join(f"[{h.word}]" for h in prohibited_hits)
        if prohibited_hits else "无"
    )

    conversation_text = _build_conversation_text(conv)

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    prompt = QUALITY_USER.format(
        conversation_text=conversation_text,
        prohibited_hits=hits_text,
        response_stats=stats_text,
    )

    response = client.messages.create(
        model=settings.analysis_model,
        max_tokens=1500,
        system=QUALITY_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    raw_text = response.content[0].text
    data = _parse_llm_response(raw_text, conv.conversation_id)

    bd_data = data.get("score_breakdown", {})

    # Apply automatic deductions for prohibited word hits onto script_compliance
    script_base = float(bd_data.get("script_compliance", 15))
    script_deduction = min(len(prohibited_hits) * 3, script_base)
    script_score = max(0.0, script_base - script_deduction)

    score_breakdown = ScoreBreakdown(
        response_timeliness=float(bd_data.get("response_timeliness", 10)),
        issue_resolution=float(bd_data.get("issue_resolution", 15)),
        service_attitude=float(bd_data.get("service_attitude", 15)),
        script_compliance=script_score,
        professionalism=float(bd_data.get("professionalism", 7)),
        complaint_risk=float(bd_data.get("complaint_risk", 8)),
    )

    total = sum([
        score_breakdown.response_timeliness,
        score_breakdown.issue_resolution,
        score_breakdown.service_attitude,
        score_breakdown.script_compliance,
        score_breakdown.professionalism,
        score_breakdown.complaint_risk,
    ])

    risk_str = data.get("complaint_risk_level", "low")
    risk_map = {"high": AlertLevel.HIGH, "medium": AlertLevel.MEDIUM, "low": AlertLevel.LOW}

    return QualityResult(
        conversation_id=conv.conversation_id,
        agent_id=conv.agent_id,
        total_score=round(total, 2),
        grade=_grade(total),
        score_breakdown=score_breakdown,
        response_time_stats=response_stats,
        prohibited_word_hits=prohibited_hits,
        compliance_issues=data.get("compliance_issues", []),
        positive_highlights=data.get("positive_highlights", []),
        issue_resolved=data.get("issue_resolved"),
        customer_sentiment=data.get("customer_sentiment", "neutral"),
        complaint_risk_level=risk_map.get(risk_str, AlertLevel.LOW),
        improvement_suggestions=data.get("improvement_suggestions", []),
        summary=data.get("summary", ""),
        analyzed_at=datetime.utcnow(),
    )
