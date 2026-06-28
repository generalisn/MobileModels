"""
告警规则配置 & 告警事件管理
"""
import json
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from aiosqlite import Connection

from database import get_db
from models import AlertRuleIn, AlertRuleOut

router = APIRouter(prefix="/alerts", tags=["告警管理"])


@router.post("/rules", response_model=AlertRuleOut, summary="创建告警规则")
async def create_rule(body: AlertRuleIn, db: Connection = Depends(get_db)):
    rid = str(uuid.uuid4())
    await db.execute(
        """INSERT INTO alert_rules (id, name, rule_type, condition, threshold, enabled)
           VALUES (?,?,?,?,?,?)""",
        (rid, body.name, body.rule_type, body.condition,
         body.threshold, 1 if body.enabled else 0),
    )
    await db.commit()
    return await _get_rule(rid, db)


@router.get("/rules", summary="查询告警规则列表")
async def list_rules(db: Connection = Depends(get_db)):
    async with db.execute("SELECT * FROM alert_rules ORDER BY created_at DESC") as cur:
        return [_rule_from_row(r) for r in await cur.fetchall()]


@router.patch("/rules/{rule_id}", summary="启用/停用告警规则")
async def toggle_rule(rule_id: str, enabled: bool, db: Connection = Depends(get_db)):
    await db.execute(
        "UPDATE alert_rules SET enabled=? WHERE id=?", (1 if enabled else 0, rule_id)
    )
    await db.commit()
    return await _get_rule(rule_id, db)


@router.delete("/rules/{rule_id}", summary="删除告警规则")
async def delete_rule(rule_id: str, db: Connection = Depends(get_db)):
    await db.execute("DELETE FROM alert_rules WHERE id=?", (rule_id,))
    await db.commit()
    return {"deleted": rule_id}


@router.get("/events", summary="查询告警事件")
async def list_events(
    resolved: Optional[bool] = None,
    severity: Optional[str] = None,
    limit: int = Query(20, le=100),
    db: Connection = Depends(get_db),
):
    conds, params = [], []
    if resolved is not None:
        conds.append("resolved=?"); params.append(1 if resolved else 0)
    if severity:
        conds.append("severity=?"); params.append(severity)
    where = ("WHERE " + " AND ".join(conds)) if conds else ""
    async with db.execute(
        f"SELECT * FROM alert_events {where} ORDER BY fired_at DESC LIMIT ?",
        params + [limit],
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.post("/events/evaluate", summary="对所有会话重新评估告警规则")
async def evaluate_alerts(db: Connection = Depends(get_db)):
    """根据已有质检和商机结果，触发符合条件的告警事件。"""
    async with db.execute("SELECT * FROM alert_rules WHERE enabled=1") as cur:
        rules = [dict(r) for r in await cur.fetchall()]

    fired = 0
    for rule in rules:
        if rule["rule_type"] == "quality_score_below":
            threshold = rule["threshold"] or 60
            async with db.execute(
                "SELECT id, conversation_id FROM quality_results WHERE total_score < ? AND conversation_id NOT IN (SELECT conv_id FROM alert_events WHERE rule_id=?)",
                (threshold, rule["id"]),
            ) as cur:
                hits = await cur.fetchall()
            for hit in hits:
                await db.execute(
                    "INSERT INTO alert_events (id, rule_id, conv_id, description, severity) VALUES (?,?,?,?,?)",
                    (
                        str(uuid.uuid4()), rule["id"], hit["conversation_id"],
                        f"质检分 {threshold} 以下", "warning",
                    ),
                )
                fired += 1

        elif rule["rule_type"] == "high_opportunity":
            async with db.execute(
                """SELECT DISTINCT conversation_id FROM opportunity_results
                   WHERE priority='high' AND confidence >= ?
                   AND conversation_id NOT IN (SELECT conv_id FROM alert_events WHERE rule_id=?)""",
                (rule["threshold"] or 0.75, rule["id"]),
            ) as cur:
                hits = await cur.fetchall()
            for hit in hits:
                await db.execute(
                    "INSERT INTO alert_events (id, rule_id, conv_id, description, severity) VALUES (?,?,?,?,?)",
                    (
                        str(uuid.uuid4()), rule["id"], hit["conversation_id"],
                        "检测到高优先级商机", "info",
                    ),
                )
                fired += 1

        elif rule["rule_type"] == "churn_risk":
            async with db.execute(
                """SELECT DISTINCT conversation_id FROM opportunity_results
                   WHERE opportunity_type='churn_risk' AND confidence >= ?
                   AND conversation_id NOT IN (SELECT conv_id FROM alert_events WHERE rule_id=?)""",
                (rule["threshold"] or 0.6, rule["id"]),
            ) as cur:
                hits = await cur.fetchall()
            for hit in hits:
                await db.execute(
                    "INSERT INTO alert_events (id, rule_id, conv_id, description, severity) VALUES (?,?,?,?,?)",
                    (
                        str(uuid.uuid4()), rule["id"], hit["conversation_id"],
                        "客户流失风险告警", "critical",
                    ),
                )
                fired += 1

    await db.commit()
    return {"rules_evaluated": len(rules), "events_fired": fired}


@router.post("/events/{event_id}/resolve", summary="标记告警事件为已处理")
async def resolve_event(event_id: str, db: Connection = Depends(get_db)):
    await db.execute("UPDATE alert_events SET resolved=1 WHERE id=?", (event_id,))
    await db.commit()
    return {"resolved": event_id}


# ── helpers ───────────────────────────────────────────────────────────────────

async def _get_rule(rule_id: str, db) -> AlertRuleOut:
    async with db.execute("SELECT * FROM alert_rules WHERE id=?", (rule_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "规则不存在")
    return _rule_from_row(row)


def _rule_from_row(row) -> AlertRuleOut:
    d = dict(row)
    return AlertRuleOut(
        id=d["id"],
        name=d["name"],
        rule_type=d["rule_type"],
        condition=d["condition"],
        threshold=d.get("threshold"),
        enabled=bool(d.get("enabled", 1)),
        created_at=d.get("created_at", ""),
    )
