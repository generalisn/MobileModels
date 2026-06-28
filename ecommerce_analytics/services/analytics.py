"""
聚合统计服务
为运营看板提供数据汇总：总览、商机漏斗、质检汇总、客服绩效排名。
"""
from collections import Counter
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.db import ChatSession, OpportunityResult, QualityResult
from models.analysis import (
    AgentPerformance, DashboardOverview, OpportunityFunnel, QualitySummary,
)


def _period_range(period: str) -> tuple[datetime, datetime]:
    now = datetime.utcnow()
    if period == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "week":
        start = now - timedelta(days=7)
    elif period == "month":
        start = now - timedelta(days=30)
    else:
        start = now - timedelta(days=7)
    return start, now


async def get_overview(period: str, shop_id: str, db: AsyncSession) -> DashboardOverview:
    start, end = _period_range(period)

    sessions_q = select(ChatSession).where(
        ChatSession.shop_id == shop_id,
        ChatSession.session_start >= start,
        ChatSession.session_start <= end,
    )
    sessions = (await db.scalars(sessions_q)).all()
    session_ids = [s.id for s in sessions]
    total = len(sessions)

    opportunities = []
    qualities = []
    if session_ids:
        opp_q = select(OpportunityResult).where(
            OpportunityResult.session_id.in_(session_ids)
        )
        opportunities = (await db.scalars(opp_q)).all()

        qa_q = select(QualityResult).where(
            QualityResult.session_id.in_(session_ids)
        )
        qualities = (await db.scalars(qa_q)).all()

    analyzed = len(qualities)
    avg_qa = round(sum(q.total_score for q in qualities) / analyzed, 1) if analyzed else 0.0
    high_intent = sum(1 for o in opportunities if o.intent_level == "high")
    medium_intent = sum(1 for o in opportunities if o.intent_level == "medium")
    risk_count = sum(1 for q in qualities if q.risk_flags)
    avg_first_resp = (
        sum(q.first_response_seconds for q in qualities) / analyzed if analyzed else 0.0
    )
    resolved = sum(1 for q in qualities if q.resolution_status == "resolved")
    resolution_rate = round(resolved / analyzed, 3) if analyzed else 0.0

    platform_counter: Counter = Counter(s.platform for s in sessions if s.platform)
    top_platform = platform_counter.most_common(1)[0][0] if platform_counter else "未知"

    return DashboardOverview(
        period=period,
        total_sessions=total,
        analyzed_sessions=analyzed,
        avg_quality_score=avg_qa,
        high_intent_count=high_intent,
        medium_intent_count=medium_intent,
        risk_session_count=risk_count,
        avg_first_response_seconds=round(avg_first_resp, 1),
        resolution_rate=resolution_rate,
        top_platform=top_platform,
    )


async def get_opportunity_funnel(
    period: str, shop_id: str, db: AsyncSession
) -> OpportunityFunnel:
    start, end = _period_range(period)
    sessions = (
        await db.scalars(
            select(ChatSession).where(
                ChatSession.shop_id == shop_id,
                ChatSession.session_start >= start,
            )
        )
    ).all()
    session_ids = [s.id for s in sessions]
    total = len(session_ids)

    opportunities = []
    if session_ids:
        opportunities = (
            await db.scalars(
                select(OpportunityResult).where(
                    OpportunityResult.session_id.in_(session_ids)
                )
            )
        ).all()

    has_intent = sum(1 for o in opportunities if o.purchase_intent_score > 0.1)
    high = sum(1 for o in opportunities if o.intent_level == "high")
    medium = sum(1 for o in opportunities if o.intent_level == "medium")
    low = sum(1 for o in opportunities if o.intent_level == "low")
    with_upsell = sum(1 for o in opportunities if o.upsell_opportunities)
    with_cross = sum(1 for o in opportunities if o.cross_sell_opportunities)

    tag_counter: Counter = Counter()
    pain_counter: Counter = Counter()
    for o in opportunities:
        for tag in (o.customer_tags or []):
            tag_counter[tag] += 1
        for pain in (o.pain_points or []):
            pain_counter[pain] += 1

    top_tags = [{"tag": k, "count": v} for k, v in tag_counter.most_common(10)]
    top_pains = [{"pain_point": k, "count": v} for k, v in pain_counter.most_common(10)]

    return OpportunityFunnel(
        period=period,
        total_sessions=total,
        has_purchase_intent=has_intent,
        high_intent=high,
        medium_intent=medium,
        low_intent=low,
        with_upsell=with_upsell,
        with_cross_sell=with_cross,
        top_customer_tags=top_tags,
        top_pain_points=top_pains,
    )


async def get_quality_summary(
    period: str, shop_id: str, db: AsyncSession
) -> QualitySummary:
    start, end = _period_range(period)
    sessions = (
        await db.scalars(
            select(ChatSession).where(
                ChatSession.shop_id == shop_id,
                ChatSession.session_start >= start,
            )
        )
    ).all()
    session_ids = [s.id for s in sessions]

    qualities = []
    if session_ids:
        qualities = (
            await db.scalars(
                select(QualityResult).where(
                    QualityResult.session_id.in_(session_ids)
                )
            )
        ).all()

    n = len(qualities)
    avg_score = round(sum(q.total_score for q in qualities) / n, 1) if n else 0.0

    dist = {"A": 0, "B": 0, "C": 0, "D": 0, "E": 0}
    for q in qualities:
        s = q.total_score
        grade = "A" if s >= 90 else "B" if s >= 80 else "C" if s >= 70 else "D" if s >= 60 else "E"
        dist[grade] += 1

    avg_first = sum(q.first_response_seconds for q in qualities) / n if n else 0.0
    resolved = sum(1 for q in qualities if q.resolution_status == "resolved")
    resolution_rate = round(resolved / n, 3) if n else 0.0

    violation_counter: Counter = Counter()
    risk_counter: Counter = Counter()
    for q in qualities:
        for v in (q.compliance_violations or []):
            violation_counter[v.get("type", "未知")] += 1
        for r in (q.risk_flags or []):
            risk_counter[r] += 1

    return QualitySummary(
        period=period,
        total_analyzed=n,
        avg_score=avg_score,
        score_distribution=dist,
        avg_first_response_seconds=round(avg_first, 1),
        resolution_rate=resolution_rate,
        top_violations=[{"type": k, "count": v} for k, v in violation_counter.most_common(10)],
        top_risks=[{"risk": k, "count": v} for k, v in risk_counter.most_common(10)],
    )


async def get_agent_performance(
    period: str, shop_id: str, db: AsyncSession
) -> list[AgentPerformance]:
    start, _ = _period_range(period)
    sessions = (
        await db.scalars(
            select(ChatSession).where(
                ChatSession.shop_id == shop_id,
                ChatSession.session_start >= start,
            )
        )
    ).all()

    # 按客服分组
    agent_sessions: dict[str, list[ChatSession]] = {}
    for s in sessions:
        agent_sessions.setdefault(s.agent_id, []).append(s)

    results = []
    for agent_id, agent_sess in agent_sessions.items():
        sess_ids = [s.id for s in agent_sess]
        agent_name = agent_sess[0].agent_name if agent_sess else None

        qualities = (
            await db.scalars(
                select(QualityResult).where(
                    QualityResult.session_id.in_(sess_ids)
                )
            )
        ).all()

        opportunities = (
            await db.scalars(
                select(OpportunityResult).where(
                    OpportunityResult.session_id.in_(sess_ids)
                )
            )
        ).all()

        n_qa = len(qualities)
        avg_qa = sum(q.total_score for q in qualities) / n_qa if n_qa else 0.0
        avg_first = sum(q.first_response_seconds for q in qualities) / n_qa if n_qa else 0.0
        resolved = sum(1 for q in qualities if q.resolution_status == "resolved")
        resolution_rate = resolved / n_qa if n_qa else 0.0
        violation_count = sum(len(q.compliance_violations or []) for q in qualities)

        n_opp = len(opportunities)
        high_opp = sum(1 for o in opportunities if o.intent_level == "high")
        conv_rate = high_opp / n_opp if n_opp else 0.0

        results.append(
            AgentPerformance(
                agent_id=agent_id,
                agent_name=agent_name,
                period=period,
                session_count=len(agent_sess),
                avg_quality_score=round(avg_qa, 1),
                avg_first_response_seconds=round(avg_first, 1),
                resolution_rate=round(resolution_rate, 3),
                opportunity_conversion_rate=round(conv_rate, 3),
                violation_count=violation_count,
                rank=0,
            )
        )

    # 按质检评分降序排名
    results.sort(key=lambda x: x.avg_quality_score, reverse=True)
    for i, r in enumerate(results, 1):
        r.rank = i

    return results
