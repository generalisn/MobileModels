"""
Aggregated analytics & dashboard metrics.

Takes a collection of AnalysisReport objects and computes summary
statistics for the B-end dashboard: quality trends, opportunity funnel,
agent performance rankings, and alert generation.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from statistics import mean
from typing import Optional

from .models import (
    AgentPerformance,
    AlertLevel,
    AnalysisReport,
    IntentLevel,
    OpportunityFunnelItem,
    QualityGrade,
    SummaryStats,
)


# ── Summary stats ─────────────────────────────────────────────────────────────

def compute_summary(
    reports: list[AnalysisReport],
    period_start: datetime,
    period_end: datetime,
) -> SummaryStats:
    """Aggregate a list of analysis reports into dashboard metrics."""

    quality_scores: list[float] = []
    grade_counts: Counter = Counter()
    complaint_high_count = 0
    prohibited_hit_count = 0
    sla_results: list[bool] = []

    agent_scores: dict[str, list[float]] = defaultdict(list)
    agent_names: dict[str, str] = {}
    agent_first_resp: dict[str, list[float]] = defaultdict(list)
    agent_complaints: dict[str, int] = defaultdict(int)
    agent_convs: dict[str, int] = defaultdict(int)

    opportunity_scores: list[float] = []
    intent_counts: Counter = Counter()
    competitor_counts: Counter = Counter()

    for report in reports:
        q = report.quality
        if q:
            quality_scores.append(q.total_score)
            grade_counts[q.grade.value] += 1
            if q.complaint_risk_level == AlertLevel.HIGH:
                complaint_high_count += 1
            prohibited_hit_count += len(q.prohibited_word_hits)
            if q.response_time_stats.first_response_sla_met is not None:
                sla_results.append(q.response_time_stats.first_response_sla_met)

            if q.agent_id:
                aid = q.agent_id
                agent_scores[aid].append(q.total_score)
                agent_convs[aid] += 1
                if q.complaint_risk_level == AlertLevel.HIGH:
                    agent_complaints[aid] += 1
                if q.response_time_stats.first_response_seconds is not None:
                    agent_first_resp[aid].append(
                        q.response_time_stats.first_response_seconds
                    )

        opp = report.opportunity
        if opp:
            opportunity_scores.append(opp.opportunity_score)
            intent_counts[opp.intent_level.value] += 1
            for brand in opp.competitor_mentions:
                competitor_counts[brand] += 1

    # Opportunity funnel
    total_with_opp = sum(intent_counts.values())
    funnel = [
        OpportunityFunnelItem(
            intent_level=IntentLevel(level),
            count=cnt,
            percentage=round(cnt / total_with_opp * 100, 1) if total_with_opp else 0,
            avg_score=0.0,  # could be refined with per-level score tracking
        )
        for level, cnt in sorted(intent_counts.items())
    ]

    # Top competitor mentions
    top_competitors = [
        {"brand": brand, "count": count}
        for brand, count in competitor_counts.most_common(10)
    ]

    # Agent performance
    agent_perf_list: list[AgentPerformance] = []
    for aid in agent_convs:
        scores = agent_scores.get(aid, [])
        avg_q = round(mean(scores), 2) if scores else 0.0
        excellent = sum(1 for s in scores if s >= 90)
        fail = sum(1 for s in scores if s < 60)
        total_a = agent_convs[aid]
        fr = agent_first_resp.get(aid)

        agent_perf_list.append(AgentPerformance(
            agent_id=aid,
            agent_name=agent_names.get(aid),
            total_conversations=total_a,
            avg_quality_score=avg_q,
            avg_first_response_seconds=round(mean(fr), 2) if fr else None,
            complaint_count=agent_complaints.get(aid, 0),
            excellent_rate=round(excellent / total_a * 100, 1) if total_a else 0.0,
            fail_rate=round(fail / total_a * 100, 1) if total_a else 0.0,
        ))

    agent_perf_list.sort(key=lambda a: a.avg_quality_score, reverse=True)

    high_value_leads = intent_counts.get("A", 0) + intent_counts.get("B", 0)

    return SummaryStats(
        period_start=period_start,
        period_end=period_end,
        total_conversations=len(reports),
        avg_quality_score=round(mean(quality_scores), 2) if quality_scores else 0.0,
        grade_distribution=dict(grade_counts),
        complaint_risk_high_count=complaint_high_count,
        prohibited_word_hit_count=prohibited_hit_count,
        sla_compliance_rate=(
            round(sum(sla_results) / len(sla_results) * 100, 1) if sla_results else None
        ),
        opportunity_funnel=funnel,
        top_competitor_mentions=top_competitors,
        avg_opportunity_score=round(mean(opportunity_scores), 2) if opportunity_scores else 0.0,
        high_value_lead_count=high_value_leads,
        agent_performance=agent_perf_list,
    )


# ── Alert generation ──────────────────────────────────────────────────────────

def generate_alerts(reports: list[AnalysisReport]) -> list[dict]:
    """
    Produce actionable alerts from a batch of reports.

    Returns a list of alert dicts with keys:
      level, type, conversation_id, agent_id, message
    """
    alerts: list[dict] = []

    for report in reports:
        cid = report.conversation_id

        q = report.quality
        if q:
            if q.complaint_risk_level == AlertLevel.HIGH:
                alerts.append({
                    "level": "high",
                    "type": "complaint_risk",
                    "conversation_id": cid,
                    "agent_id": q.agent_id,
                    "message": f"高投诉风险会话 [{cid}]，客情: {q.customer_sentiment}，建议立即介入",
                })
            if q.prohibited_word_hits:
                words = ", ".join(set(h.word for h in q.prohibited_word_hits))
                alerts.append({
                    "level": "medium",
                    "type": "prohibited_word",
                    "conversation_id": cid,
                    "agent_id": q.agent_id,
                    "message": f"违禁词触发 [{cid}]：{words}",
                })
            if q.total_score < 60:
                alerts.append({
                    "level": "medium",
                    "type": "low_quality_score",
                    "conversation_id": cid,
                    "agent_id": q.agent_id,
                    "message": f"质检不合格 [{cid}]，综合得分 {q.total_score:.1f}，需跟进辅导",
                })

        opp = report.opportunity
        if opp:
            if opp.intent_level == IntentLevel.A and opp.follow_up_priority == "immediate":
                alerts.append({
                    "level": "high",
                    "type": "hot_lead",
                    "conversation_id": cid,
                    "agent_id": q.agent_id if q else None,
                    "message": f"A级热门商机 [{cid}]，评分 {opp.opportunity_score:.1f}，建议立即跟进",
                })

    alerts.sort(key=lambda a: {"high": 0, "medium": 1, "low": 2}[a["level"]])
    return alerts
