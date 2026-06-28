from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.db import ChatSession, OpportunityResult, QualityResult, get_db
from models.analysis import OpportunityResponse, QualityResponse

router = APIRouter(prefix="/sessions", tags=["分析结果"])


def _build_opportunity_response(
    session_id: str, o: OpportunityResult
) -> OpportunityResponse:
    return OpportunityResponse(
        session_id=session_id,
        purchase_intent_score=o.purchase_intent_score or 0.0,
        intent_level=o.intent_level or "low",
        product_interests=o.product_interests or [],
        customer_tags=o.customer_tags or [],
        repurchase_probability=o.repurchase_probability or 0.0,
        upsell_opportunities=o.upsell_opportunities or [],
        cross_sell_opportunities=o.cross_sell_opportunities or [],
        pain_points=o.pain_points or [],
        decision_blockers=o.decision_blockers or [],
        recommended_actions=o.recommended_actions or [],
        summary=o.summary or "",
        analyzed_at=o.analyzed_at,
    )


def _build_quality_response(session_id: str, q: QualityResult) -> QualityResponse:
    score = q.total_score or 0.0
    grade = "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 70 else "D" if score >= 60 else "E"
    return QualityResponse(
        session_id=session_id,
        total_score=score,
        grade=grade,
        first_response_seconds=q.first_response_seconds or 0,
        first_response_score=q.first_response_score or 0.0,
        avg_response_seconds=q.avg_response_seconds or 0.0,
        resolution_status=q.resolution_status or "unresolved",
        resolution_score=q.resolution_score or 0.0,
        attitude_score=q.attitude_score or 0.0,
        compliance_score=q.compliance_score or 100.0,
        compliance_violations=q.compliance_violations or [],
        satisfaction_score=q.satisfaction_score or 0.0,
        sentiment_trend=q.sentiment_trend or [],
        highlights=q.highlights or [],
        improvement_suggestions=q.improvement_suggestions or [],
        risk_flags=q.risk_flags or [],
        summary=q.summary or "",
        analyzed_at=q.analyzed_at,
    )


@router.get("/{session_id}/opportunity", response_model=OpportunityResponse, summary="商机挖掘结果")
async def get_opportunity(session_id: str, db: AsyncSession = Depends(get_db)):
    """获取指定会话的商机挖掘分析结果。"""
    session = await db.scalar(select(ChatSession).where(ChatSession.id == session_id))
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    opp = await db.scalar(
        select(OpportunityResult).where(OpportunityResult.session_id == session_id)
    )
    if not opp:
        raise HTTPException(status_code=202, detail="分析尚未完成，请稍后重试")

    return _build_opportunity_response(session_id, opp)


@router.get("/{session_id}/quality", response_model=QualityResponse, summary="质检分析结果")
async def get_quality(session_id: str, db: AsyncSession = Depends(get_db)):
    """获取指定会话的质检分析结果。"""
    session = await db.scalar(select(ChatSession).where(ChatSession.id == session_id))
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    qa = await db.scalar(
        select(QualityResult).where(QualityResult.session_id == session_id)
    )
    if not qa:
        raise HTTPException(status_code=202, detail="分析尚未完成，请稍后重试")

    return _build_quality_response(session_id, qa)


@router.get("/{session_id}/report", summary="单会话综合报告")
async def get_session_report(session_id: str, db: AsyncSession = Depends(get_db)):
    """获取单条会话的商机 + 质检综合报告。"""
    session = await db.scalar(select(ChatSession).where(ChatSession.id == session_id))
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    opp = await db.scalar(
        select(OpportunityResult).where(OpportunityResult.session_id == session_id)
    )
    qa = await db.scalar(
        select(QualityResult).where(QualityResult.session_id == session_id)
    )

    return {
        "session_id": session_id,
        "shop_id": session.shop_id,
        "agent_id": session.agent_id,
        "agent_name": session.agent_name,
        "customer_id": session.customer_id,
        "platform": session.platform,
        "session_start": session.session_start,
        "session_end": session.session_end,
        "category": session.category,
        "opportunity": _build_opportunity_response(session_id, opp) if opp else None,
        "quality": _build_quality_response(session_id, qa) if qa else None,
    }
