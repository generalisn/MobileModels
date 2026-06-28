from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from datetime import datetime

from models.database import (
    get_db, Conversation, Message, OpportunityAnalysis,
    QualityInspection, ConversationStatus
)
from schemas.conversation import ConversationIn, ConversationOut, ConversationListItem
from services.opportunity_mining import mine_opportunity
from services.quality_inspection import inspect_quality

router = APIRouter(prefix="/conversations", tags=["会话管理"])


async def _run_analysis(conversation_id: str):
    """后台异步执行商机+质检双分析"""
    from models.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        conv = await db.get(Conversation, conversation_id)
        if not conv:
            return
        try:
            conv.status = ConversationStatus.analyzing
            await db.commit()

            msgs = (await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.sequence)
            )).scalars().all()

            opp = await mine_opportunity(conversation_id, msgs)
            qc = await inspect_quality(conversation_id, msgs)

            db.add(opp)
            db.add(qc)
            conv.status = ConversationStatus.done
            await db.commit()
        except Exception:
            conv.status = ConversationStatus.failed
            await db.commit()
            raise


@router.post("", response_model=ConversationOut, status_code=201)
async def create_conversation(
    body: ConversationIn,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """上传一条客服会话记录，自动触发商机挖掘和质检分析。"""
    conv = Conversation(
        external_id=body.external_id,
        shop_id=body.shop_id,
        agent_id=body.agent_id,
        agent_name=body.agent_name,
        customer_id=body.customer_id,
        customer_name=body.customer_name,
        platform=body.platform,
        channel=body.channel,
        started_at=body.started_at,
        ended_at=body.ended_at,
    )
    db.add(conv)
    await db.flush()   # 获取 ID

    prev_time: datetime | None = None
    for i, msg_in in enumerate(body.messages):
        sent_at = msg_in.sent_at
        response_seconds = None
        if sent_at and prev_time and msg_in.role == "agent":
            response_seconds = (sent_at - prev_time).total_seconds()
        msg = Message(
            conversation_id=conv.id,
            sequence=i,
            role=msg_in.role,
            content=msg_in.content,
            sent_at=sent_at,
            response_seconds=response_seconds,
        )
        db.add(msg)
        if sent_at:
            prev_time = sent_at

    await db.commit()

    background_tasks.add_task(_run_analysis, conv.id)

    result = await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.id == conv.id)
    )
    return result.scalar_one()


@router.get("", response_model=list[ConversationListItem])
async def list_conversations(
    shop_id: str | None = Query(None),
    agent_id: str | None = Query(None),
    status: ConversationStatus | None = Query(None),
    platform: str | None = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    """查询会话列表，支持多条件筛选。"""
    q = select(Conversation).order_by(Conversation.created_at.desc())
    if shop_id:
        q = q.where(Conversation.shop_id == shop_id)
    if agent_id:
        q = q.where(Conversation.agent_id == agent_id)
    if status:
        q = q.where(Conversation.status == status)
    if platform:
        q = q.where(Conversation.platform == platform)
    q = q.offset(offset).limit(limit)
    rows = (await db.execute(q)).scalars().all()
    return rows


@router.get("/{conversation_id}", response_model=ConversationOut)
async def get_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取单条会话详情（含消息列表）。"""
    q = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.id == conversation_id)
    )
    row = (await db.execute(q)).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="会话不存在")
    return row


@router.post("/{conversation_id}/analyze", status_code=202)
async def reanalyze_conversation(
    conversation_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """手动重新触发分析（会覆盖已有分析结果）。"""
    conv = await db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")

    # 删除旧结果
    old_opp = await db.get(OpportunityAnalysis, conversation_id)
    if old_opp:
        await db.delete(old_opp)
    old_qc = await db.get(QualityInspection, conversation_id)
    if old_qc:
        await db.delete(old_qc)
    await db.commit()

    background_tasks.add_task(_run_analysis, conversation_id)
    return {"message": "分析任务已重新提交", "conversation_id": conversation_id}
