from datetime import datetime, timedelta
from collections import defaultdict

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from models.conversation import Conversation
from models.analysis import OpportunityAnalysis, QualityInspection, QCGrade


class AnalyticsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_opportunity_summary(
        self, start_date: datetime | None = None, end_date: datetime | None = None
    ) -> dict:
        """商机汇总统计。"""
        query = select(OpportunityAnalysis).join(
            Conversation, Conversation.conversation_id == OpportunityAnalysis.conversation_id
        )
        if start_date:
            query = query.where(Conversation.start_time >= start_date)
        if end_date:
            query = query.where(Conversation.start_time <= end_date)

        result = await self.db.execute(query)
        opps = result.scalars().all()

        if not opps:
            return {
                "total": 0,
                "by_type": {},
                "by_urgency": {},
                "avg_score": 0,
                "follow_up_required": 0,
                "high_value_count": 0,
            }

        by_type: dict[str, int] = defaultdict(int)
        by_urgency: dict[str, int] = defaultdict(int)
        follow_up_count = 0
        high_value_count = 0

        for opp in opps:
            by_type[opp.opportunity_type] += 1
            by_urgency[opp.urgency_level] += 1
            if opp.follow_up_required:
                follow_up_count += 1
            if opp.opportunity_score >= 70:
                high_value_count += 1

        return {
            "total": len(opps),
            "by_type": dict(by_type),
            "by_urgency": dict(by_urgency),
            "avg_score": round(sum(o.opportunity_score for o in opps) / len(opps), 2),
            "follow_up_required": follow_up_count,
            "high_value_count": high_value_count,
        }

    async def get_quality_summary(
        self, start_date: datetime | None = None, end_date: datetime | None = None
    ) -> dict:
        """质检汇总统计。"""
        query = select(QualityInspection).join(
            Conversation, Conversation.conversation_id == QualityInspection.conversation_id
        )
        if start_date:
            query = query.where(Conversation.start_time >= start_date)
        if end_date:
            query = query.where(Conversation.start_time <= end_date)

        result = await self.db.execute(query)
        qcs = result.scalars().all()

        if not qcs:
            return {
                "total_inspected": 0,
                "avg_total_score": 0,
                "grade_distribution": {},
                "avg_scores": {},
                "resolution_rate": 0,
                "negative_sentiment_rate": 0,
                "total_violations": 0,
            }

        grade_dist: dict[str, int] = defaultdict(int)
        for qc in qcs:
            grade_dist[qc.grade] += 1

        def avg(field: str) -> float:
            return round(sum(getattr(q, field) for q in qcs) / len(qcs), 2)

        resolution_count = sum(1 for q in qcs if q.is_resolved)
        negative_count = sum(1 for q in qcs if q.customer_sentiment == "negative")
        total_violations = sum(len(q.get_violations()) for q in qcs)

        return {
            "total_inspected": len(qcs),
            "avg_total_score": avg("total_score"),
            "grade_distribution": dict(grade_dist),
            "avg_scores": {
                "response_time": avg("score_response_time"),
                "attitude": avg("score_attitude"),
                "professionalism": avg("score_professionalism"),
                "compliance": avg("score_compliance"),
                "resolution": avg("score_resolution"),
            },
            "resolution_rate": round(resolution_count / len(qcs) * 100, 2),
            "negative_sentiment_rate": round(negative_count / len(qcs) * 100, 2),
            "total_violations": total_violations,
        }

    async def get_agent_leaderboard(self, limit: int = 10) -> list[dict]:
        """客服绩效排行榜。"""
        result = await self.db.execute(
            select(
                QualityInspection.agent_id,
                func.count(QualityInspection.id).label("inspection_count"),
                func.avg(QualityInspection.total_score).label("avg_score"),
                func.avg(QualityInspection.score_attitude).label("avg_attitude"),
                func.avg(QualityInspection.score_resolution).label("avg_resolution"),
                func.sum(
                    func.case((QualityInspection.is_resolved == True, 1), else_=0)
                ).label("resolved_count"),
            )
            .where(QualityInspection.agent_id.is_not(None))
            .group_by(QualityInspection.agent_id)
            .order_by(func.avg(QualityInspection.total_score).desc())
            .limit(limit)
        )
        rows = result.all()
        return [
            {
                "agent_id": row.agent_id,
                "inspection_count": row.inspection_count,
                "avg_score": round(float(row.avg_score or 0), 2),
                "avg_attitude": round(float(row.avg_attitude or 0), 2),
                "avg_resolution": round(float(row.avg_resolution or 0), 2),
                "resolution_rate": round(
                    float(row.resolved_count or 0) / row.inspection_count * 100, 2
                ),
            }
            for row in rows
        ]

    async def get_trend(self, days: int = 7) -> list[dict]:
        """最近 N 天的质检趋势。"""
        end = datetime.utcnow()
        start = end - timedelta(days=days)

        result = await self.db.execute(
            select(QualityInspection, Conversation.start_time)
            .join(Conversation, Conversation.conversation_id == QualityInspection.conversation_id)
            .where(Conversation.start_time >= start)
        )
        rows = result.all()

        daily: dict[str, list[float]] = defaultdict(list)
        for qc, start_time in rows:
            day = start_time.strftime("%Y-%m-%d")
            daily[day].append(qc.total_score)

        trend = []
        for i in range(days):
            day = (start + timedelta(days=i)).strftime("%Y-%m-%d")
            scores = daily.get(day, [])
            trend.append({
                "date": day,
                "count": len(scores),
                "avg_score": round(sum(scores) / len(scores), 2) if scores else None,
            })
        return trend
