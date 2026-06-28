"""
/analysis/opportunities  商机挖掘
/analysis/quality        质检评分
/analysis/batch          批量分析
"""
import json
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from aiosqlite import Connection

from database import get_db
from models import OpportunityResult, QualityResult, BatchAnalysisResult
from services.opportunity_miner import mine_opportunities, priority_from_score
from services.quality_inspector import inspect_quality

router = APIRouter(prefix="/analysis", tags=["智能分析"])


# ── 商机挖掘 ──────────────────────────────────────────────────────────────────

@router.post("/opportunities/{conv_id}", response_model=list[OpportunityResult],
             summary="对单条会话做商机挖掘")
async def analyze_opportunity(conv_id: str, db: Connection = Depends(get_db)):
    messages = await _load_messages(conv_id, db)
    signals = mine_opportunities(messages)

    results = []
    # 先清旧结果
    await db.execute("DELETE FROM opportunity_results WHERE conversation_id=?", (conv_id,))
    for sig in signals:
        oid = str(uuid.uuid4())
        await db.execute(
            """INSERT INTO opportunity_results
               (id, conversation_id, opportunity_type, confidence, signals, product_hints, priority)
               VALUES (?,?,?,?,?,?,?)""",
            (
                oid, conv_id, sig.opportunity_type, sig.raw_score,
                json.dumps(sig.matched_keywords, ensure_ascii=False),
                json.dumps(sig.product_hints, ensure_ascii=False),
                priority_from_score(sig.raw_score),
            ),
        )
        results.append(OpportunityResult(
            id=oid,
            conversation_id=conv_id,
            opportunity_type=sig.opportunity_type,
            confidence=sig.raw_score,
            signals=sig.matched_keywords,
            product_hints=sig.product_hints,
            priority=priority_from_score(sig.raw_score),
            processed_at="",
        ))
    await db.commit()

    async with db.execute(
        "SELECT * FROM opportunity_results WHERE conversation_id=? ORDER BY confidence DESC",
        (conv_id,),
    ) as cur:
        rows = await cur.fetchall()

    return [_opp_from_row(r) for r in rows]


@router.get("/opportunities", summary="查询商机结果列表")
async def list_opportunities(
    priority: Optional[str] = None,
    opportunity_type: Optional[str] = None,
    limit: int = Query(20, le=100),
    offset: int = 0,
    db: Connection = Depends(get_db),
):
    conds, params = [], []
    if priority:
        conds.append("priority=?"); params.append(priority)
    if opportunity_type:
        conds.append("opportunity_type=?"); params.append(opportunity_type)
    where = ("WHERE " + " AND ".join(conds)) if conds else ""

    async with db.execute(
        f"SELECT * FROM opportunity_results {where} ORDER BY confidence DESC LIMIT ? OFFSET ?",
        params + [limit, offset],
    ) as cur:
        rows = await cur.fetchall()

    async with db.execute(
        f"SELECT COUNT(*) FROM opportunity_results {where}", params
    ) as cur:
        total = (await cur.fetchone())[0]

    return {"total": total, "data": [_opp_from_row(r) for r in rows]}


# ── 质检分析 ──────────────────────────────────────────────────────────────────

@router.post("/quality/{conv_id}", response_model=QualityResult,
             summary="对单条会话做质检评分")
async def analyze_quality(conv_id: str, db: Connection = Depends(get_db)):
    messages = await _load_messages(conv_id, db)
    qs = inspect_quality(messages)

    qid = str(uuid.uuid4())
    await db.execute("DELETE FROM quality_results WHERE conversation_id=?", (conv_id,))
    await db.execute(
        """INSERT INTO quality_results
           (id, conversation_id, total_score,
            response_time_score, resolution_score, attitude_score,
            compliance_score, empathy_score,
            first_response_s, avg_response_s, message_count,
            violations, highlights, grade)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            qid, conv_id, qs.total_score,
            qs.response_time_score + qs.first_response_score,
            qs.resolution_score, qs.attitude_score,
            qs.compliance_score, qs.empathy_score,
            qs.first_response_s, qs.avg_response_s, qs.message_count,
            json.dumps(qs.violations, ensure_ascii=False),
            json.dumps(qs.highlights, ensure_ascii=False),
            qs.grade,
        ),
    )
    await db.commit()

    async with db.execute(
        "SELECT * FROM quality_results WHERE id=?", (qid,)
    ) as cur:
        row = await cur.fetchone()
    return _quality_from_row(row)


@router.get("/quality", summary="查询质检结果列表")
async def list_quality(
    grade: Optional[str] = None,
    agent_id: Optional[str] = None,
    limit: int = Query(20, le=100),
    offset: int = 0,
    db: Connection = Depends(get_db),
):
    conds, params = [], []
    if grade:
        conds.append("q.grade=?"); params.append(grade)
    if agent_id:
        conds.append("c.agent_id=?"); params.append(agent_id)

    join = "LEFT JOIN conversations c ON q.conversation_id=c.id"
    where = ("WHERE " + " AND ".join(conds)) if conds else ""

    async with db.execute(
        f"SELECT q.* FROM quality_results q {join} {where} ORDER BY q.total_score ASC LIMIT ? OFFSET ?",
        params + [limit, offset],
    ) as cur:
        rows = await cur.fetchall()

    async with db.execute(
        f"SELECT COUNT(*) FROM quality_results q {join} {where}", params
    ) as cur:
        total = (await cur.fetchone())[0]

    return {"total": total, "data": [_quality_from_row(r) for r in rows]}


# ── 批量分析 ──────────────────────────────────────────────────────────────────

@router.post("/batch", response_model=BatchAnalysisResult,
             summary="对所有未分析会话批量执行商机+质检")
async def batch_analyze(db: Connection = Depends(get_db)):
    async with db.execute(
        """SELECT DISTINCT c.id FROM conversations c
           WHERE c.id NOT IN (SELECT conversation_id FROM quality_results)"""
    ) as cur:
        conv_ids = [r[0] for r in await cur.fetchall()]

    processed = 0
    opp_found = 0
    quality_issues = 0
    errors = []

    for conv_id in conv_ids:
        try:
            messages = await _load_messages(conv_id, db)
            # 商机
            signals = mine_opportunities(messages)
            await db.execute(
                "DELETE FROM opportunity_results WHERE conversation_id=?", (conv_id,)
            )
            for sig in signals:
                await db.execute(
                    """INSERT INTO opportunity_results
                       (id, conversation_id, opportunity_type, confidence, signals, product_hints, priority)
                       VALUES (?,?,?,?,?,?,?)""",
                    (
                        str(uuid.uuid4()), conv_id, sig.opportunity_type, sig.raw_score,
                        json.dumps(sig.matched_keywords, ensure_ascii=False),
                        json.dumps(sig.product_hints, ensure_ascii=False),
                        priority_from_score(sig.raw_score),
                    ),
                )
            if signals:
                opp_found += 1

            # 质检
            qs = inspect_quality(messages)
            await db.execute("DELETE FROM quality_results WHERE conversation_id=?", (conv_id,))
            await db.execute(
                """INSERT INTO quality_results
                   (id, conversation_id, total_score,
                    response_time_score, resolution_score, attitude_score,
                    compliance_score, empathy_score,
                    first_response_s, avg_response_s, message_count,
                    violations, highlights, grade)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    str(uuid.uuid4()), conv_id, qs.total_score,
                    qs.response_time_score + qs.first_response_score,
                    qs.resolution_score, qs.attitude_score,
                    qs.compliance_score, qs.empathy_score,
                    qs.first_response_s, qs.avg_response_s, qs.message_count,
                    json.dumps(qs.violations, ensure_ascii=False),
                    json.dumps(qs.highlights, ensure_ascii=False),
                    qs.grade,
                ),
            )
            if qs.violations:
                quality_issues += 1

            processed += 1
        except Exception as e:
            errors.append(f"{conv_id}: {str(e)}")

    await db.commit()
    return BatchAnalysisResult(
        processed=processed,
        opportunities_found=opp_found,
        quality_issues=quality_issues,
        errors=errors,
    )


# ── helpers ───────────────────────────────────────────────────────────────────

async def _load_messages(conv_id: str, db) -> list:
    async with db.execute(
        "SELECT * FROM conversations WHERE id=?", (conv_id,)
    ) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, "会话不存在")

    async with db.execute(
        "SELECT role, content, sent_at, response_time_s FROM messages WHERE conversation_id=? ORDER BY sent_at",
        (conv_id,),
    ) as cur:
        return [dict(r) for r in await cur.fetchall()]


def _opp_from_row(row) -> OpportunityResult:
    d = dict(row)
    return OpportunityResult(
        id=d["id"],
        conversation_id=d["conversation_id"],
        opportunity_type=d["opportunity_type"],
        confidence=d["confidence"],
        signals=json.loads(d.get("signals") or "[]"),
        product_hints=json.loads(d.get("product_hints") or "[]"),
        priority=d["priority"],
        processed_at=d.get("processed_at", ""),
    )


def _quality_from_row(row) -> QualityResult:
    d = dict(row)
    return QualityResult(
        id=d["id"],
        conversation_id=d["conversation_id"],
        total_score=d["total_score"],
        response_time_score=d.get("response_time_score", 0),
        resolution_score=d.get("resolution_score", 0),
        attitude_score=d.get("attitude_score", 0),
        compliance_score=d.get("compliance_score", 0),
        empathy_score=d.get("empathy_score", 0),
        first_response_s=d.get("first_response_s"),
        avg_response_s=d.get("avg_response_s"),
        message_count=d.get("message_count", 0),
        violations=json.loads(d.get("violations") or "[]"),
        highlights=json.loads(d.get("highlights") or "[]"),
        grade=d.get("grade", "D"),
        processed_at=d.get("processed_at", ""),
    )
