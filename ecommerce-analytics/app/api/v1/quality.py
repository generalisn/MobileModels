"""质检分析 API"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.chat import ChatSession
from app.models.analysis import QualityInspection
from app.schemas.analysis import QualityInspectionResponse, AnalysisTaskCreate, AnalysisTaskResponse
from app.services.quality_inspection import inspect_session_quality

router = APIRouter(prefix="/quality", tags=["质检分析"])


@router.post("/inspect/{session_id}", response_model=QualityInspectionResponse, summary="对单个会话执行质检")
def inspect_one(session_id: str, db: Session = Depends(get_db)):
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    if not session.messages:
        raise HTTPException(status_code=422, detail="会话无消息内容")
    result = inspect_session_quality(session, db)
    return QualityInspectionResponse.model_validate(result)


@router.post("/batch-inspect", response_model=AnalysisTaskResponse, summary="批量质检任务")
def batch_inspect(body: AnalysisTaskCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    from app.models.analysis import AnalysisTask, TaskStatus

    q = db.query(ChatSession)
    if body.shop_id:
        q = q.filter(ChatSession.shop_id == body.shop_id)
    if body.date_from:
        q = q.filter(ChatSession.started_at >= body.date_from)
    if body.date_to:
        q = q.filter(ChatSession.started_at <= body.date_to)
    if body.session_ids:
        q = q.filter(ChatSession.id.in_(body.session_ids))

    count = q.count()
    task = AnalysisTask(
        task_type="quality",
        status=TaskStatus.PENDING,
        shop_id=body.shop_id,
        date_from=body.date_from,
        date_to=body.date_to,
        total_sessions=count,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    background_tasks.add_task(_run_batch_inspect, task.id, [s.id for s in q.all()])
    return AnalysisTaskResponse.model_validate(task)


def _run_batch_inspect(task_id: int, session_ids: list[str]):
    from app.database import SessionLocal
    from app.models.analysis import AnalysisTask, TaskStatus

    db = SessionLocal()
    try:
        task = db.get(AnalysisTask, task_id)
        task.status = TaskStatus.RUNNING
        db.commit()
        for sid in session_ids:
            sess = db.get(ChatSession, sid)
            if not sess:
                task.failed_sessions += 1
                continue
            try:
                inspect_session_quality(sess, db)
                task.processed_sessions += 1
            except Exception:
                task.failed_sessions += 1
            db.commit()
        task.status = TaskStatus.DONE
        task.completed_at = datetime.utcnow()
        db.commit()
    finally:
        db.close()


@router.get("", response_model=list[QualityInspectionResponse], summary="质检结果列表")
def list_quality(
    shop_id: Optional[str] = Query(None),
    agent_id: Optional[str] = Query(None),
    is_passed: Optional[bool] = Query(None),
    grade: Optional[str] = Query(None, description="A/B/C/D"),
    has_sensitive_words: Optional[bool] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(QualityInspection).join(ChatSession)
    if shop_id:
        q = q.filter(ChatSession.shop_id == shop_id)
    if agent_id:
        q = q.filter(ChatSession.agent_id == agent_id)
    if is_passed is not None:
        q = q.filter(QualityInspection.is_passed == is_passed)
    if grade:
        q = q.filter(QualityInspection.grade == grade)
    if has_sensitive_words is not None:
        q = q.filter(QualityInspection.has_sensitive_words == has_sensitive_words)
    if date_from:
        q = q.filter(ChatSession.started_at >= date_from)
    if date_to:
        q = q.filter(ChatSession.started_at <= date_to)

    items = q.order_by(QualityInspection.inspected_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return [QualityInspectionResponse.model_validate(qi) for qi in items]


@router.get("/{session_id}", response_model=QualityInspectionResponse, summary="查询单个会话的质检结果")
def get_quality(session_id: str, db: Session = Depends(get_db)):
    qi = db.query(QualityInspection).filter(QualityInspection.session_id == session_id).first()
    if not qi:
        raise HTTPException(status_code=404, detail="该会话尚未进行质检")
    return QualityInspectionResponse.model_validate(qi)
