"""报表与统计看板服务"""
import statistics
from collections import Counter
from datetime import datetime, timedelta, date

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import (
    Conversation, OpportunityAnalysis, QualityInspection,
    ConversationStatus, IntentLevel, QCResult
)
from schemas.analysis import DashboardStats, AgentLeaderboard


async def get_dashboard(db: AsyncSession, days: int = 7) -> DashboardStats:
    since = datetime.utcnow() - timedelta(days=days)

    # 基础会话数
    total_q = await db.execute(
        select(func.count()).select_from(Conversation)
        .where(Conversation.created_at >= since)
    )
    total = total_q.scalar_one()

    analyzed_q = await db.execute(
        select(func.count()).select_from(Conversation)
        .where(and_(
            Conversation.created_at >= since,
            Conversation.status == ConversationStatus.done
        ))
    )
    analyzed = analyzed_q.scalar_one()

    # 商机统计
    opp_rows = (await db.execute(
        select(OpportunityAnalysis)
        .join(Conversation)
        .where(Conversation.created_at >= since)
    )).scalars().all()

    intent_counter = Counter(o.intent_level for o in opp_rows)
    conv_probs = [o.conversion_prob for o in opp_rows]
    avg_prob = round(statistics.mean(conv_probs), 3) if conv_probs else 0.0

    # 热门商品统计
    product_counter: Counter = Counter()
    competitor_counter: Counter = Counter()
    for o in opp_rows:
        for p in (o.interested_products or []):
            name = p.get("name") or p.get("model", "")
            if name:
                product_counter[name] += 1
        for c in (o.competitor_mentions or []):
            competitor_counter[c] += 1

    top_products = [{"name": k, "count": v} for k, v in product_counter.most_common(10)]
    top_competitors = [{"brand": k, "count": v} for k, v in competitor_counter.most_common(5)]

    # 质检统计
    qc_rows = (await db.execute(
        select(QualityInspection)
        .join(Conversation)
        .where(Conversation.created_at >= since)
    )).scalars().all()

    qc_result_counter = Counter(q.result for q in qc_rows)
    quality_scores = [q.total_score for q in qc_rows]
    avg_quality = round(statistics.mean(quality_scores), 1) if quality_scores else 0.0

    rt_values = [q.avg_response_seconds for q in qc_rows if q.avg_response_seconds is not None]
    avg_rt = round(statistics.mean(rt_values), 1) if rt_values else 0.0

    # 按日统计趋势
    daily: dict[date, dict] = {}
    for d in range(days):
        day = (datetime.utcnow() - timedelta(days=d)).date()
        daily[day] = {
            "date": day.isoformat(),
            "conversations": 0,
            "high_intent": 0,
            "avg_score": None,
            "_scores": [],
        }

    conv_rows = (await db.execute(
        select(Conversation).where(Conversation.created_at >= since)
    )).scalars().all()

    opp_map = {o.conversation_id: o for o in opp_rows}
    qc_map = {q.conversation_id: q for q in qc_rows}

    for conv in conv_rows:
        day = conv.created_at.date()
        if day in daily:
            daily[day]["conversations"] += 1
            opp = opp_map.get(conv.id)
            if opp and opp.intent_level == IntentLevel.high:
                daily[day]["high_intent"] += 1
            qc = qc_map.get(conv.id)
            if qc:
                daily[day]["_scores"].append(qc.total_score)

    daily_stats = []
    for day_data in sorted(daily.values(), key=lambda x: x["date"]):
        scores = day_data.pop("_scores")
        day_data["avg_score"] = round(statistics.mean(scores), 1) if scores else None
        daily_stats.append(day_data)

    return DashboardStats(
        period=f"近{days}天",
        total_conversations=total,
        analyzed_conversations=analyzed,
        high_intent_count=intent_counter.get(IntentLevel.high, 0),
        medium_intent_count=intent_counter.get(IntentLevel.medium, 0),
        low_intent_count=intent_counter.get(IntentLevel.low, 0) + intent_counter.get(IntentLevel.none, 0),
        avg_conversion_prob=avg_prob,
        top_interested_products=top_products,
        top_competitor_mentions=top_competitors,
        qc_pass_count=qc_result_counter.get(QCResult.pass_, 0),
        qc_fail_count=qc_result_counter.get(QCResult.fail, 0),
        qc_review_count=qc_result_counter.get(QCResult.review, 0),
        avg_quality_score=avg_quality,
        avg_response_seconds=avg_rt,
        daily_stats=daily_stats,
    )


async def get_agent_leaderboard(db: AsyncSession, days: int = 7) -> list[AgentLeaderboard]:
    since = datetime.utcnow() - timedelta(days=days)

    conv_rows = (await db.execute(
        select(Conversation).where(and_(
            Conversation.created_at >= since,
            Conversation.agent_id.isnot(None),
            Conversation.status == ConversationStatus.done,
        ))
    )).scalars().all()

    qc_map = {
        q.conversation_id: q
        for q in (await db.execute(
            select(QualityInspection)
            .join(Conversation)
            .where(Conversation.created_at >= since)
        )).scalars().all()
    }
    opp_map = {
        o.conversation_id: o
        for o in (await db.execute(
            select(OpportunityAnalysis)
            .join(Conversation)
            .where(Conversation.created_at >= since)
        )).scalars().all()
    }

    # 聚合每个客服
    agents: dict[str, dict] = {}
    for conv in conv_rows:
        key = conv.agent_id
        if key not in agents:
            agents[key] = {
                "agent_id": key,
                "agent_name": conv.agent_name,
                "scores": [],
                "pass_count": 0,
                "rt_values": [],
                "high_intent_count": 0,
                "total": 0,
            }
        agents[key]["total"] += 1
        qc = qc_map.get(conv.id)
        if qc:
            agents[key]["scores"].append(qc.total_score)
            if qc.result == QCResult.pass_:
                agents[key]["pass_count"] += 1
            if qc.avg_response_seconds is not None:
                agents[key]["rt_values"].append(qc.avg_response_seconds)
        opp = opp_map.get(conv.id)
        if opp and opp.intent_level == IntentLevel.high:
            agents[key]["high_intent_count"] += 1

    result = []
    for a in agents.values():
        n = a["total"]
        result.append(AgentLeaderboard(
            agent_id=a["agent_id"],
            agent_name=a["agent_name"],
            conversation_count=n,
            avg_quality_score=round(statistics.mean(a["scores"]), 1) if a["scores"] else 0.0,
            pass_rate=round(a["pass_count"] / n, 3) if n else 0.0,
            avg_response_seconds=round(statistics.mean(a["rt_values"]), 1) if a["rt_values"] else 0.0,
            high_intent_rate=round(a["high_intent_count"] / n, 3) if n else 0.0,
        ))

    result.sort(key=lambda x: x.avg_quality_score, reverse=True)
    return result
