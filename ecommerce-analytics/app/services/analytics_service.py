"""数据看板聚合服务"""
from datetime import datetime
from collections import Counter, defaultdict
from typing import Optional

from sqlalchemy import func, and_
from sqlalchemy.orm import Session

from app.models.chat import ChatSession
from app.models.analysis import OpportunityAnalysis, QualityInspection
from app.schemas.analysis import (
    AnalyticsDashboard, OpportunityStats, QualityStats, AgentRanking,
)


def get_dashboard(
    db: Session,
    shop_id: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> AnalyticsDashboard:
    # ── 基础过滤条件 ──────────────────────────────────────────────────────────
    filters = []
    if shop_id:
        filters.append(ChatSession.shop_id == shop_id)
    if date_from:
        filters.append(ChatSession.started_at >= date_from)
    if date_to:
        filters.append(ChatSession.started_at <= date_to)

    sessions_q = db.query(ChatSession).filter(and_(*filters)) if filters else db.query(ChatSession)
    total_sessions = sessions_q.count()
    analyzed_sessions = sessions_q.filter(ChatSession.is_analyzed == True).count()  # noqa: E712

    # ── 商机统计 ──────────────────────────────────────────────────────────────
    opp_q = (
        db.query(OpportunityAnalysis)
        .join(ChatSession)
        .filter(and_(*filters))
    )
    opps = opp_q.all()

    opportunity_stats = None
    if opps:
        total_opp = len(opps)
        has_opp = [o for o in opps if o.has_opportunity]
        level_counter = Counter(o.lead_level for o in has_opp if o.lead_level)
        type_counter: Counter = Counter()
        product_counter: Counter = Counter()
        for o in opps:
            type_counter.update(o.opportunity_types or [])
            product_counter.update(o.interested_products or [])

        opportunity_stats = OpportunityStats(
            total_opportunities=len(has_opp),
            hot_leads=level_counter.get("hot", 0),
            warm_leads=level_counter.get("warm", 0),
            cold_leads=level_counter.get("cold", 0),
            upsell_count=type_counter.get("upsell", 0),
            cross_sell_count=type_counter.get("cross_sell", 0),
            win_back_count=type_counter.get("win_back", 0),
            avg_confidence=round(sum(o.confidence_score for o in opps) / total_opp, 3),
            top_interested_products=[
                {"product": p, "count": c}
                for p, c in product_counter.most_common(10)
            ],
            opportunity_rate=round(len(has_opp) / total_opp, 3) if total_opp else 0.0,
        )

    # ── 质检统计 ──────────────────────────────────────────────────────────────
    qi_q = (
        db.query(QualityInspection)
        .join(ChatSession)
        .filter(and_(*filters))
    )
    qis = qi_q.all()

    quality_stats = None
    if qis:
        total_qi = len(qis)
        passed = [q for q in qis if q.is_passed]
        grade_counter = Counter(q.grade for q in qis if q.grade)
        deduction_counter: Counter = Counter()
        for q in qis:
            for d in (q.deductions or []):
                if isinstance(d, dict):
                    deduction_counter[d.get("reason", "未知")] += 1
        resp_times = [q.first_response_seconds for q in qis if q.first_response_seconds is not None]

        quality_stats = QualityStats(
            total_inspected=total_qi,
            pass_count=len(passed),
            pass_rate=round(len(passed) / total_qi, 3) if total_qi else 0.0,
            avg_score=round(sum(q.total_score for q in qis) / total_qi, 1),
            grade_distribution=dict(grade_counter),
            avg_score_attitude=round(sum(q.score_attitude for q in qis) / total_qi, 1),
            avg_score_timeliness=round(sum(q.score_timeliness for q in qis) / total_qi, 1),
            avg_score_professionalism=round(sum(q.score_professionalism for q in qis) / total_qi, 1),
            avg_score_compliance=round(sum(q.score_compliance for q in qis) / total_qi, 1),
            avg_score_resolution=round(sum(q.score_resolution for q in qis) / total_qi, 1),
            avg_first_response_seconds=round(sum(resp_times) / len(resp_times), 1) if resp_times else 0.0,
            sensitive_word_sessions=sum(1 for q in qis if q.has_sensitive_words),
            top_deduction_reasons=[
                {"reason": r, "count": c}
                for r, c in deduction_counter.most_common(10)
            ],
        )

    # ── 客服排行 ──────────────────────────────────────────────────────────────
    agent_data: dict[str, dict] = defaultdict(lambda: {
        "session_count": 0, "scores": [], "pass_count": 0,
        "resp_times": [], "opp_count": 0, "name": None,
    })

    for q in qis:
        sess = db.get(ChatSession, q.session_id)
        if not sess or not sess.agent_id:
            continue
        aid = sess.agent_id
        agent_data[aid]["name"] = sess.agent_name
        agent_data[aid]["session_count"] += 1
        agent_data[aid]["scores"].append(q.total_score)
        if q.is_passed:
            agent_data[aid]["pass_count"] += 1
        if q.first_response_seconds:
            agent_data[aid]["resp_times"].append(q.first_response_seconds)

    for o in opps:
        sess = db.get(ChatSession, o.session_id)
        if sess and sess.agent_id and o.has_opportunity:
            agent_data[sess.agent_id]["opp_count"] += 1

    agent_rankings = []
    for aid, d in agent_data.items():
        sc = d["session_count"]
        if sc == 0:
            continue
        avg_score = round(sum(d["scores"]) / len(d["scores"]), 1) if d["scores"] else 0.0
        agent_rankings.append(AgentRanking(
            agent_id=aid,
            agent_name=d["name"],
            session_count=sc,
            avg_score=avg_score,
            pass_rate=round(d["pass_count"] / sc, 3),
            avg_response_seconds=round(sum(d["resp_times"]) / len(d["resp_times"]), 1) if d["resp_times"] else 0.0,
            opportunity_rate=round(d["opp_count"] / sc, 3),
        ))
    agent_rankings.sort(key=lambda x: x.avg_score, reverse=True)

    # ── 每日趋势 ──────────────────────────────────────────────────────────────
    daily_map: dict[str, dict] = defaultdict(lambda: {
        "session_count": 0, "scores": [], "opportunity_count": 0,
    })
    for sess in sessions_q.all():
        day = sess.started_at.strftime("%Y-%m-%d")
        daily_map[day]["session_count"] += 1

    for q in qis:
        sess = db.get(ChatSession, q.session_id)
        if sess:
            day = sess.started_at.strftime("%Y-%m-%d")
            daily_map[day]["scores"].append(q.total_score)

    for o in opps:
        if o.has_opportunity:
            sess = db.get(ChatSession, o.session_id)
            if sess:
                day = sess.started_at.strftime("%Y-%m-%d")
                daily_map[day]["opportunity_count"] += 1

    daily_trend = [
        {
            "date": day,
            "session_count": v["session_count"],
            "avg_score": round(sum(v["scores"]) / len(v["scores"]), 1) if v["scores"] else None,
            "opportunity_count": v["opportunity_count"],
        }
        for day, v in sorted(daily_map.items())
    ]

    return AnalyticsDashboard(
        shop_id=shop_id,
        date_from=date_from,
        date_to=date_to,
        total_sessions=total_sessions,
        analyzed_sessions=analyzed_sessions,
        opportunity_stats=opportunity_stats,
        quality_stats=quality_stats,
        agent_rankings=agent_rankings,
        daily_trend=daily_trend,
    )
