"""
汇总报表生成器 —— 将多条会话的分析结果聚合为团队/客服人员绩效视图。
"""
from __future__ import annotations
from datetime import datetime
from typing import Any, Dict, List

from app.models.analysis import (
    AgentPerformanceSummary,
    OpportunityRecord,
    OpportunityPriority,
    QAReport,
    TeamDashboard,
    ViolationType,
)


class ReportGenerator:

    def agent_summary(
        self,
        agent_id: str,
        agent_name: str,
        qa_reports: List[QAReport],
        opportunities: List[OpportunityRecord],
        period_start: datetime,
        period_end: datetime,
    ) -> AgentPerformanceSummary:
        total = len(qa_reports)
        avg_score = (
            sum(r.total_score for r in qa_reports) / total if total else 0.0
        )
        avg_first_reply = (
            sum(
                r.response_time_stats.first_reply_seconds or 0
                for r in qa_reports
                if r.response_time_stats.first_reply_seconds is not None
            )
            / max(sum(1 for r in qa_reports if r.response_time_stats.first_reply_seconds), 1)
        )
        resolution_rate = (
            sum(1 for r in qa_reports if r.resolution_achieved) / total if total else 0.0
        )
        violation_count = sum(len(r.violations) for r in qa_reports)
        high_opps = sum(
            1 for o in opportunities if o.priority == OpportunityPriority.HIGH
        )
        conversion_rate = high_opps / max(len(opportunities), 1)

        return AgentPerformanceSummary(
            agent_id=agent_id,
            agent_name=agent_name,
            period_start=period_start,
            period_end=period_end,
            total_conversations=total,
            avg_qa_score=round(avg_score, 1),
            avg_first_reply_seconds=round(avg_first_reply, 1),
            resolution_rate=round(resolution_rate, 3),
            violation_count=violation_count,
            opportunity_conversion_rate=round(conversion_rate, 3),
        )

    def team_dashboard(
        self,
        qa_reports: List[QAReport],
        opportunities: List[OpportunityRecord],
        period_start: datetime,
        period_end: datetime,
    ) -> TeamDashboard:
        total = len(qa_reports)
        avg_score = (
            sum(r.total_score for r in qa_reports) / total if total else 0.0
        )

        # 违规类型统计
        violation_counter: Dict[str, int] = {}
        for r in qa_reports:
            for v in r.violations:
                key = v.type.value
                violation_counter[key] = violation_counter.get(key, 0) + 1
        top_violations = sorted(
            [{"type": k, "count": c} for k, c in violation_counter.items()],
            key=lambda x: x["count"],
            reverse=True,
        )[:5]

        # 按 agent 分组
        agent_groups: Dict[str, List[QAReport]] = {}
        for r in qa_reports:
            agent_groups.setdefault(r.agent_id, []).append(r)

        agent_opp_groups: Dict[str, List[OpportunityRecord]] = {}
        for o in opportunities:
            # 通过 conversation_id 反查 agent
            matched = next(
                (r for r in qa_reports if r.conversation_id == o.conversation_id),
                None,
            )
            if matched:
                agent_opp_groups.setdefault(matched.agent_id, []).append(o)

        agent_rankings = [
            self.agent_summary(
                agent_id=aid,
                agent_name=reports[0].agent_name,
                qa_reports=reports,
                opportunities=agent_opp_groups.get(aid, []),
                period_start=period_start,
                period_end=period_end,
            )
            for aid, reports in agent_groups.items()
        ]
        agent_rankings.sort(key=lambda a: a.avg_qa_score, reverse=True)

        high_priority = sum(
            1 for o in opportunities if o.priority == OpportunityPriority.HIGH
        )

        return TeamDashboard(
            period_start=period_start,
            period_end=period_end,
            total_conversations=total,
            avg_team_qa_score=round(avg_score, 1),
            total_opportunities=len(opportunities),
            high_priority_opportunities=high_priority,
            top_violation_types=top_violations,
            agent_rankings=agent_rankings,
        )
