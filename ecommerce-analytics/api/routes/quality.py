from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from models.database import get_db, QualityInspection, Conversation, QCResult
from schemas.analysis import QualityOut

router = APIRouter(prefix="/quality", tags=["质检分析"])


@router.get("", response_model=list[QualityOut])
async def list_inspections(
    result: QCResult | None = Query(None, description="质检结果筛选"),
    agent_id: str | None = Query(None, description="客服工号筛选"),
    max_score: float = Query(100.0, description="最高分（用于筛选低分会话）"),
    min_score: float = Query(0.0, description="最低分"),
    shop_id: str | None = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    """
    质检结果列表。
    - 可按结果（通过/不通过/待复核）、客服、分数区间筛选
    - 默认按分数正序（最差优先）
    """
    q = (
        select(QualityInspection)
        .join(Conversation, Conversation.id == QualityInspection.conversation_id)
        .where(QualityInspection.total_score >= min_score)
        .where(QualityInspection.total_score <= max_score)
        .order_by(QualityInspection.total_score.asc())
    )
    if result:
        q = q.where(QualityInspection.result == result)
    if agent_id:
        q = q.where(Conversation.agent_id == agent_id)
    if shop_id:
        q = q.where(Conversation.shop_id == shop_id)

    q = q.offset(offset).limit(limit)
    rows = (await db.execute(q)).scalars().all()
    return rows


@router.get("/{conversation_id}", response_model=QualityOut)
async def get_inspection(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取指定会话的质检详情。"""
    q = select(QualityInspection).where(
        QualityInspection.conversation_id == conversation_id
    )
    row = (await db.execute(q)).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="质检结果不存在")
    return row
