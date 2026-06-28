import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from database import get_db
from models.conversation import Conversation, Message, SenderType

router = APIRouter(prefix="/conversations", tags=["会话管理"])


class MessageIn(BaseModel):
    sender_type: str = Field(..., description="发送者类型: customer/agent/bot")
    sender_id: str | None = None
    content: str
    message_type: str = "text"
    timestamp: datetime | None = None


class ConversationIn(BaseModel):
    conversation_id: str | None = Field(None, description="留空则自动生成")
    platform: str = "other"
    customer_id: str
    customer_name: str | None = None
    agent_id: str | None = None
    agent_name: str | None = None
    product_category: str | None = None
    order_id: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    messages: list[MessageIn] = []


class ConversationOut(BaseModel):
    conversation_id: str
    platform: str
    customer_id: str
    customer_name: str | None
    agent_id: str | None
    agent_name: str | None
    product_category: str | None
    status: str
    start_time: datetime
    end_time: datetime | None
    message_count: int
    duration_minutes: float | None

    model_config = {"from_attributes": True}


@router.post("/", response_model=ConversationOut, summary="导入会话记录")
async def create_conversation(
    data: ConversationIn, db: Annotated[AsyncSession, Depends(get_db)]
):
    cid = data.conversation_id or str(uuid.uuid4())

    existing = await db.execute(
        select(Conversation).where(Conversation.conversation_id == cid)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"会话 {cid} 已存在")

    now = datetime.utcnow()
    conv = Conversation(
        conversation_id=cid,
        platform=data.platform,
        customer_id=data.customer_id,
        customer_name=data.customer_name,
        agent_id=data.agent_id,
        agent_name=data.agent_name,
        product_category=data.product_category,
        order_id=data.order_id,
        start_time=data.start_time or now,
        end_time=data.end_time,
        status="closed" if data.end_time else "active",
    )
    db.add(conv)

    prev_ts: dict[str, datetime] = {}
    for i, m in enumerate(data.messages):
        msg_ts = m.timestamp or now
        rt = None
        if m.sender_type in (SenderType.AGENT, SenderType.BOT):
            last_cust = prev_ts.get("customer")
            if last_cust:
                rt = (msg_ts - last_cust).total_seconds()
        if m.sender_type == SenderType.CUSTOMER:
            prev_ts["customer"] = msg_ts

        msg = Message(
            message_id=str(uuid.uuid4()),
            conversation_id=cid,
            sender_type=m.sender_type,
            sender_id=m.sender_id,
            content=m.content,
            message_type=m.message_type,
            timestamp=msg_ts,
            response_time_seconds=rt,
        )
        db.add(msg)

    await db.commit()
    await db.refresh(conv)

    return ConversationOut(
        conversation_id=conv.conversation_id,
        platform=conv.platform,
        customer_id=conv.customer_id,
        customer_name=conv.customer_name,
        agent_id=conv.agent_id,
        agent_name=conv.agent_name,
        product_category=conv.product_category,
        status=conv.status,
        start_time=conv.start_time,
        end_time=conv.end_time,
        message_count=len(data.messages),
        duration_minutes=conv.duration_minutes,
    )


@router.get("/", summary="查询会话列表")
async def list_conversations(
    db: Annotated[AsyncSession, Depends(get_db)],
    platform: str | None = None,
    agent_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    query = select(Conversation)
    if platform:
        query = query.where(Conversation.platform == platform)
    if agent_id:
        query = query.where(Conversation.agent_id == agent_id)

    count_result = await db.execute(
        select(func.count()).select_from(query.subquery())
    )
    total = count_result.scalar()

    query = query.order_by(Conversation.start_time.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    convs = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "conversation_id": c.conversation_id,
                "platform": c.platform,
                "customer_id": c.customer_id,
                "agent_id": c.agent_id,
                "product_category": c.product_category,
                "status": c.status,
                "start_time": c.start_time,
                "end_time": c.end_time,
            }
            for c in convs
        ],
    }


@router.get("/{conversation_id}", summary="获取会话详情")
async def get_conversation(
    conversation_id: str, db: Annotated[AsyncSession, Depends(get_db)]
):
    result = await db.execute(
        select(Conversation).where(Conversation.conversation_id == conversation_id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")

    return {
        "conversation_id": conv.conversation_id,
        "platform": conv.platform,
        "customer_id": conv.customer_id,
        "customer_name": conv.customer_name,
        "agent_id": conv.agent_id,
        "agent_name": conv.agent_name,
        "product_category": conv.product_category,
        "order_id": conv.order_id,
        "status": conv.status,
        "start_time": conv.start_time,
        "end_time": conv.end_time,
        "duration_minutes": conv.duration_minutes,
        "messages": [
            {
                "sender_type": m.sender_type,
                "sender_id": m.sender_id,
                "content": m.content,
                "timestamp": m.timestamp,
                "response_time_seconds": m.response_time_seconds,
            }
            for m in conv.messages
        ],
    }
