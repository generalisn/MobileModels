"""团队绩效看板接口"""
from __future__ import annotations
from datetime import datetime
from typing import Any, Dict

from fastapi import APIRouter, Query

from app.api.analytics import get_opp_store
from app.api.quality import get_report_store
from app.services.report_generator import ReportGenerator

router = APIRouter(prefix="/dashboard", tags=["绩效看板"])

_generator = ReportGenerator()


def _parse_dt(s: str | None, default: datetime) -> datetime:
    return datetime.fromisoformat(s) if s else default


@router.get("/team", summary="团队整体绩效看板")
def team_dashboard(
    period_start: str | None = Query(None, description="开始时间 ISO8601"),
    period_end: str | None = Query(None, description="结束时间 ISO8601"),
):
    now = datetime.utcnow()
    start = _parse_dt(period_start, datetime(now.year, now.month, 1))
    end = _parse_dt(period_end, now)

    reports = [r for r in get_report_store().values()
               if start <= r.inspected_at <= end]
    opps = [o for o in get_opp_store().values()
            if start <= o.created_at <= end]

    dashboard = _generator.team_dashboard(reports, opps, start, end)

    return {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "total_conversations": dashboard.total_conversations,
        "avg_team_qa_score": dashboard.avg_team_qa_score,
        "total_opportunities": dashboard.total_opportunities,
        "high_priority_opportunities": dashboard.high_priority_opportunities,
        "top_violation_types": dashboard.top_violation_types,
        "agent_rankings": [
            {
                "agent_id": a.agent_id,
                "agent_name": a.agent_name,
                "total_conversations": a.total_conversations,
                "avg_qa_score": a.avg_qa_score,
                "avg_first_reply_seconds": a.avg_first_reply_seconds,
                "resolution_rate": a.resolution_rate,
                "violation_count": a.violation_count,
                "opportunity_conversion_rate": a.opportunity_conversion_rate,
            }
            for a in dashboard.agent_rankings
        ],
    }


@router.get("/agent/{agent_id}", summary="单个客服人员绩效")
def agent_dashboard(
    agent_id: str,
    period_start: str | None = Query(None),
    period_end: str | None = Query(None),
):
    now = datetime.utcnow()
    start = _parse_dt(period_start, datetime(now.year, now.month, 1))
    end = _parse_dt(period_end, now)

    reports = [r for r in get_report_store().values()
               if r.agent_id == agent_id and start <= r.inspected_at <= end]
    opps = []
    for o in get_opp_store().values():
        matched = next(
            (r for r in get_report_store().values()
             if r.conversation_id == o.conversation_id and r.agent_id == agent_id),
            None,
        )
        if matched and start <= o.created_at <= end:
            opps.append(o)

    if not reports:
        return {"agent_id": agent_id, "message": "该时间段内暂无质检数据"}

    summary = _generator.agent_summary(
        agent_id=agent_id,
        agent_name=reports[0].agent_name,
        qa_reports=reports,
        opportunities=opps,
        period_start=start,
        period_end=end,
    )

    # 违规明细
    all_violations: Dict[str, int] = {}
    for r in reports:
        for v in r.violations:
            key = v.type.value
            all_violations[key] = all_violations.get(key, 0) + 1

    return {
        "agent_id": summary.agent_id,
        "agent_name": summary.agent_name,
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "total_conversations": summary.total_conversations,
        "avg_qa_score": summary.avg_qa_score,
        "avg_first_reply_seconds": summary.avg_first_reply_seconds,
        "resolution_rate": summary.resolution_rate,
        "violation_count": summary.violation_count,
        "violation_breakdown": all_violations,
        "opportunity_conversion_rate": summary.opportunity_conversion_rate,
    }
