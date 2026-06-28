from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from models.database import get_db, OpportunityAnalysis, Conversation, IntentLevel
from schemas.analysis import OpportunityOut

router = APIRouter(prefix="/opportunities", tags=["商机挖掘"])


@router.get("", response_model=list[OpportunityOut])
async def list_opportunities(
    intent_level: IntentLevel | None = Query(None, description="意向等级筛选"),
    min_priority: int = Query(1, ge=1, le=5, description="最低跟进优先级"),
    min_prob: float = Query(0.0, ge=0.0, le=1.0, description="最低成单概率"),
    shop_id: str | None = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    """
    查询商机列表。
    - 可按意向等级、跟进优先级、成单概率、店铺筛选
    - 默认按成单概率倒序排列
    """
    q = (
        select(OpportunityAnalysis)
        .join(Conversation, Conversation.id == OpportunityAnalysis.conversation_id)
        .where(OpportunityAnalysis.conversion_prob >= min_prob)
        .where(OpportunityAnalysis.follow_up_priority >= min_priority)
        .order_by(OpportunityAnalysis.conversion_prob.desc())
    )
    if intent_level:
        q = q.where(OpportunityAnalysis.intent_level == intent_level)
    if shop_id:
        q = q.where(Conversation.shop_id == shop_id)

    q = q.offset(offset).limit(limit)
    rows = (await db.execute(q)).scalars().all()
    return rows


@router.get("/{conversation_id}", response_model=OpportunityOut)
async def get_opportunity(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取指定会话的商机分析结果。"""
    q = select(OpportunityAnalysis).where(
        OpportunityAnalysis.conversation_id == conversation_id
    )
    row = (await db.execute(q)).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="商机分析结果不存在")
    return row
