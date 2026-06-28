"""
数据看板 & 报表接口
"""
import json
from fastapi import APIRouter, Depends
from aiosqlite import Connection
from database import get_db

router = APIRouter(prefix="/reports", tags=["数据报表"])


@router.get("/dashboard", summary="运营看板（核心 KPI）")
async def dashboard(db: Connection = Depends(get_db)):
    # 总会话数
    async with db.execute("SELECT COUNT(*) FROM conversations") as cur:
        total_conv = (await cur.fetchone())[0]

    # 平均质检分
    async with db.execute("SELECT AVG(total_score) FROM quality_results") as cur:
        avg_score = round((await cur.fetchone())[0] or 0, 1)

    # 高商机会话数
    async with db.execute(
        "SELECT COUNT(DISTINCT conversation_id) FROM opportunity_results WHERE priority='high'"
    ) as cur:
        high_opp = (await cur.fetchone())[0]

    # 活跃告警数
    async with db.execute(
        "SELECT COUNT(*) FROM alert_events WHERE resolved=0"
    ) as cur:
        active_alerts = (await cur.fetchone())[0]

    # 商机类型分布 TOP 5
    async with db.execute(
        """SELECT opportunity_type, COUNT(*) AS cnt
           FROM opportunity_results GROUP BY opportunity_type ORDER BY cnt DESC LIMIT 5"""
    ) as cur:
        top_opp = [{"type": r[0], "count": r[1]} for r in await cur.fetchall()]

    # 质检等级分布
    async with db.execute(
        "SELECT grade, COUNT(*) FROM quality_results GROUP BY grade"
    ) as cur:
        grade_dist = {r[0]: r[1] for r in await cur.fetchall()}

    # 客服排行榜（按平均质检分）
    async with db.execute(
        """SELECT c.agent_id, c.agent_name,
                  ROUND(AVG(q.total_score),1) AS avg_score,
                  COUNT(*) AS conv_count
           FROM quality_results q
           JOIN conversations c ON q.conversation_id=c.id
           WHERE c.agent_id IS NOT NULL
           GROUP BY c.agent_id ORDER BY avg_score DESC LIMIT 10"""
    ) as cur:
        leaderboard = [
            {"agent_id": r[0], "agent_name": r[1], "avg_score": r[2], "conv_count": r[3]}
            for r in await cur.fetchall()
        ]

    # 近 7 天每日会话趋势
    async with db.execute(
        """SELECT DATE(started_at) AS day, COUNT(*) AS cnt
           FROM conversations
           WHERE started_at >= DATE('now','-7 days')
           GROUP BY day ORDER BY day"""
    ) as cur:
        daily = [{"date": r[0], "count": r[1]} for r in await cur.fetchall()]

    return {
        "total_conversations": total_conv,
        "avg_quality_score": avg_score,
        "high_opportunity_count": high_opp,
        "active_alerts": active_alerts,
        "top_opportunity_types": top_opp,
        "quality_distribution": grade_dist,
        "agent_leaderboard": leaderboard,
        "daily_trend": daily,
    }


@router.get("/opportunities/summary", summary="商机挖掘汇总报表")
async def opportunity_summary(db: Connection = Depends(get_db)):
    async with db.execute(
        """SELECT opportunity_type, priority,
                  COUNT(*) AS cnt,
                  ROUND(AVG(confidence),3) AS avg_conf
           FROM opportunity_results
           GROUP BY opportunity_type, priority
           ORDER BY cnt DESC"""
    ) as cur:
        rows = [dict(r) for r in await cur.fetchall()]

    async with db.execute(
        """SELECT DATE(o.processed_at) AS day, COUNT(*) AS cnt
           FROM opportunity_results o
           GROUP BY day ORDER BY day DESC LIMIT 30"""
    ) as cur:
        trend = [dict(r) for r in await cur.fetchall()]

    return {"by_type_priority": rows, "daily_trend": trend}


@router.get("/quality/summary", summary="质检分析汇总报表")
async def quality_summary(db: Connection = Depends(get_db)):
    async with db.execute(
        """SELECT grade, COUNT(*) AS cnt,
                  ROUND(AVG(total_score),1) AS avg_score,
                  ROUND(AVG(first_response_s),1) AS avg_first_resp
           FROM quality_results
           GROUP BY grade ORDER BY avg_score DESC"""
    ) as cur:
        by_grade = [dict(r) for r in await cur.fetchall()]

    # 最常见违规项
    async with db.execute("SELECT violations FROM quality_results") as cur:
        all_violations: list[str] = []
        for row in await cur.fetchall():
            v = json.loads(row[0] or "[]")
            all_violations.extend(v)

    from collections import Counter
    violation_counts = [
        {"violation": k, "count": v}
        for k, v in Counter(all_violations).most_common(10)
    ]

    # 最常见亮点
    async with db.execute("SELECT highlights FROM quality_results") as cur:
        all_highlights: list[str] = []
        for row in await cur.fetchall():
            h = json.loads(row[0] or "[]")
            all_highlights.extend(h)

    highlight_counts = [
        {"highlight": k, "count": v}
        for k, v in Counter(all_highlights).most_common(10)
    ]

    return {
        "by_grade": by_grade,
        "top_violations": violation_counts,
        "top_highlights": highlight_counts,
    }


@router.get("/agents/{agent_id}", summary="单个客服的绩效报表")
async def agent_report(agent_id: str, db: Connection = Depends(get_db)):
    async with db.execute(
        """SELECT q.*, c.started_at, c.channel
           FROM quality_results q
           JOIN conversations c ON q.conversation_id=c.id
           WHERE c.agent_id=?
           ORDER BY q.processed_at DESC""",
        (agent_id,),
    ) as cur:
        rows = await cur.fetchall()

    if not rows:
        return {"agent_id": agent_id, "message": "暂无数据"}

    scores = [r["total_score"] for r in rows]
    return {
        "agent_id": agent_id,
        "conv_count": len(rows),
        "avg_score": round(sum(scores) / len(scores), 1),
        "max_score": max(scores),
        "min_score": min(scores),
        "grade_dist": {
            g: sum(1 for r in rows if r["grade"] == g)
            for g in ["A", "B", "C", "D"]
        },
        "recent": [
            {
                "conversation_id": r["conversation_id"],
                "total_score": r["total_score"],
                "grade": r["grade"],
                "started_at": r["started_at"],
                "violations": json.loads(r["violations"] or "[]"),
            }
            for r in rows[:10]
        ],
    }
