from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database.db import ChatSession, get_db
from models.session import SessionCreate, SessionBatchCreate, SessionResponse
from services import opportunity_mining, quality_inspection

router = APIRouter(prefix="/sessions", tags=["会话管理"])


def _to_db_record(data: SessionCreate) -> ChatSession:
    return ChatSession(
        id=data.session_id,
        shop_id=data.shop_id,
        agent_id=data.agent_id,
        agent_name=data.agent_name,
        customer_id=data.customer_id,
        platform=data.platform.value if data.platform else None,
        session_start=data.session_start,
        session_end=data.session_end,
        messages=[
            {
                "role": m.role.value,
                "content": m.content,
                "timestamp": m.timestamp.isoformat(),
            }
            for m in data.messages
        ],
        category=data.category.value if data.category else None,
        order_id=data.order_id,
    )


async def _trigger_analysis(session: ChatSession, db: AsyncSession):
    """后台同步执行商机挖掘 + 质检分析。"""
    try:
        await opportunity_mining.analyze_opportunity(session, db)
    except Exception as e:
        import logging
        logging.getLogger(__name__).error("商机分析失败 session=%s: %s", session.id, e)
    try:
        await quality_inspection.analyze_quality(session, db)
    except Exception as e:
        import logging
        logging.getLogger(__name__).error("质检分析失败 session=%s: %s", session.id, e)


@router.post("", response_model=SessionResponse, status_code=201, summary="提交单条会话")
async def create_session(
    body: SessionCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """提交一条客服会话记录，系统将异步触发商机挖掘与质检分析。"""
    existing = await db.scalar(
        select(ChatSession).where(ChatSession.id == body.session_id)
    )
    if existing:
        raise HTTPException(status_code=409, detail=f"会话 {body.session_id} 已存在")

    record = _to_db_record(body)
    db.add(record)
    await db.commit()
    await db.refresh(record)

    background_tasks.add_task(_trigger_analysis, record, db)

    return SessionResponse(
        session_id=record.id,
        shop_id=record.shop_id,
        agent_id=record.agent_id,
        agent_name=record.agent_name,
        customer_id=record.customer_id,
        platform=record.platform or "",
        session_start=record.session_start,
        session_end=record.session_end,
        category=record.category,
        order_id=record.order_id,
        message_count=len(record.messages or []),
        created_at=record.created_at,
    )


@router.post("/batch", summary="批量提交会话（最多100条）")
async def batch_create_sessions(
    body: SessionBatchCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """批量提交会话，跳过已存在的，返回导入统计。"""
    existing_ids = set(
        (
            await db.scalars(
                select(ChatSession.id).where(
                    ChatSession.id.in_([s.session_id for s in body.sessions])
                )
            )
        ).all()
    )

    created = []
    skipped = []
    for s in body.sessions:
        if s.session_id in existing_ids:
            skipped.append(s.session_id)
            continue
        record = _to_db_record(s)
        db.add(record)
        created.append(record)

    await db.commit()

    for record in created:
        await db.refresh(record)
        background_tasks.add_task(_trigger_analysis, record, db)

    return {
        "created": len(created),
        "skipped": len(skipped),
        "skipped_ids": skipped,
    }


@router.post("/{session_id}/analyze", summary="手动触发分析")
async def trigger_analysis(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """对已提交的会话手动触发（或重新触发）AI 分析，同步返回结果。"""
    record = await db.scalar(
        select(ChatSession).where(ChatSession.id == session_id)
    )
    if not record:
        raise HTTPException(status_code=404, detail="会话不存在")

    opp = await opportunity_mining.analyze_opportunity(record, db)
    qa = await quality_inspection.analyze_quality(record, db)

    return {
        "session_id": session_id,
        "opportunity_analyzed": opp is not None,
        "quality_analyzed": qa is not None,
    }
