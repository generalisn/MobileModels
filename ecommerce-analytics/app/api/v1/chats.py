"""会话数据接入 API"""
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.chat import ChatSession, ChatMessage
from app.schemas.chat import (
    ChatSessionCreate, ChatSessionResponse, ChatSessionDetail, BulkImportRequest, BulkImportResponse,
)

router = APIRouter(prefix="/chats", tags=["会话管理"])
logger = logging.getLogger(__name__)


def _build_session(data: ChatSessionCreate) -> ChatSession:
    msgs = sorted(data.messages, key=lambda m: m.sent_at)
    duration = None
    if data.ended_at and data.started_at:
        duration = int((data.ended_at - data.started_at).total_seconds())

    session = ChatSession(
        id=data.id,
        platform=data.platform,
        shop_id=data.shop_id,
        customer_id=data.customer_id,
        agent_id=data.agent_id,
        agent_name=data.agent_name,
        started_at=data.started_at,
        ended_at=data.ended_at,
        duration_seconds=duration,
        status=data.status,
        category=data.category,
        order_id=data.order_id,
        product_ids=data.product_ids,
        is_analyzed=False,
    )
    for msg in msgs:
        session.messages.append(
            ChatMessage(
                role=msg.role,
                content=msg.content,
                content_type=msg.content_type,
                sent_at=msg.sent_at,
                response_seconds=msg.response_seconds,
            )
        )
    return session


@router.post("/import", response_model=BulkImportResponse, summary="批量导入会话")
def bulk_import(body: BulkImportRequest, db: Session = Depends(get_db)):
    """
    批量导入聊天记录（最多 500 条/次）。
    `auto_analyze=true` 时会异步触发分析任务。
    """
    imported = skipped = failed = 0
    errors: list[str] = []
    task_id: Optional[int] = None

    for data in body.sessions:
        try:
            existing = db.get(ChatSession, data.id)
            if existing:
                skipped += 1
                continue
            session = _build_session(data)
            db.add(session)
            db.flush()
            imported += 1
        except Exception as e:
            failed += 1
            errors.append(f"{data.id}: {str(e)[:120]}")
            db.rollback()
            continue

    db.commit()

    if body.auto_analyze and imported > 0:
        from app.models.analysis import AnalysisTask, TaskStatus
        task = AnalysisTask(
            task_type="both",
            status=TaskStatus.PENDING,
            total_sessions=imported,
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        task_id = task.id
        # 实际生产中此处应推送到消息队列；示例中直接同步处理
        _run_analysis_task(task.id, db)

    return BulkImportResponse(
        imported=imported, skipped=skipped, failed=failed, task_id=task_id, errors=errors,
    )


def _run_analysis_task(task_id: int, db: Session):
    from app.models.analysis import AnalysisTask, TaskStatus
    from app.services.opportunity_mining import analyze_session_opportunity
    from app.services.quality_inspection import inspect_session_quality

    task = db.get(AnalysisTask, task_id)
    if not task:
        return
    task.status = TaskStatus.RUNNING
    db.commit()

    sessions = db.query(ChatSession).filter(ChatSession.is_analyzed == False).all()  # noqa: E712
    task.total_sessions = len(sessions)
    db.commit()

    for sess in sessions:
        try:
            analyze_session_opportunity(sess, db)
            inspect_session_quality(sess, db)
            task.processed_sessions += 1
        except Exception as e:
            task.failed_sessions += 1
            logger.error("Task %s: failed session %s: %s", task_id, sess.id, e)
        db.commit()

    task.status = TaskStatus.DONE
    task.completed_at = datetime.utcnow()
    db.commit()


@router.get("", response_model=list[ChatSessionResponse], summary="查询会话列表")
def list_sessions(
    shop_id: Optional[str] = Query(None),
    agent_id: Optional[str] = Query(None),
    is_analyzed: Optional[bool] = Query(None),
    platform: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(ChatSession)
    if shop_id:
        q = q.filter(ChatSession.shop_id == shop_id)
    if agent_id:
        q = q.filter(ChatSession.agent_id == agent_id)
    if is_analyzed is not None:
        q = q.filter(ChatSession.is_analyzed == is_analyzed)
    if platform:
        q = q.filter(ChatSession.platform == platform)
    if date_from:
        q = q.filter(ChatSession.started_at >= date_from)
    if date_to:
        q = q.filter(ChatSession.started_at <= date_to)

    sessions = q.order_by(ChatSession.started_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    result = []
    for s in sessions:
        r = ChatSessionResponse.model_validate(s)
        r.message_count = len(s.messages)
        result.append(r)
    return result


@router.get("/{session_id}", response_model=ChatSessionDetail, summary="查询会话详情")
def get_session(session_id: str, db: Session = Depends(get_db)):
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    detail = ChatSessionDetail.model_validate(session)
    detail.message_count = len(session.messages)
    detail.messages = [
        {
            "id": m.id, "role": m.role, "content": m.content,
            "content_type": m.content_type, "sent_at": m.sent_at,
            "response_seconds": m.response_seconds, "sentiment": m.sentiment, "intent": m.intent,
        }
        for m in sorted(session.messages, key=lambda x: x.sent_at)
    ]
    return detail


@router.delete("/{session_id}", summary="删除会话")
def delete_session(session_id: str, db: Session = Depends(get_db)):
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    db.delete(session)
    db.commit()
    return {"detail": "已删除"}
