"""商机挖掘 API"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.chat import ChatSession
from app.models.analysis import OpportunityAnalysis
from app.schemas.analysis import OpportunityResponse, AnalysisTaskCreate, AnalysisTaskResponse
from app.services.opportunity_mining import analyze_session_opportunity

router = APIRouter(prefix="/opportunities", tags=["商机挖掘"])


@router.post("/analyze/{session_id}", response_model=OpportunityResponse, summary="对单个会话执行商机分析")
def analyze_one(session_id: str, db: Session = Depends(get_db)):
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    if not session.messages:
        raise HTTPException(status_code=422, detail="会话无消息内容")
    result = analyze_session_opportunity(session, db)
    return OpportunityResponse.model_validate(result)


@router.post("/batch-analyze", response_model=AnalysisTaskResponse, summary="批量商机分析任务")
def batch_analyze(body: AnalysisTaskCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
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
        task_type="opportunity",
        status=TaskStatus.PENDING,
        shop_id=body.shop_id,
        date_from=body.date_from,
        date_to=body.date_to,
        total_sessions=count,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    background_tasks.add_task(_run_batch, task.id, [s.id for s in q.all()])
    return AnalysisTaskResponse.model_validate(task)


def _run_batch(task_id: int, session_ids: list[str]):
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
                analyze_session_opportunity(sess, db)
                task.processed_sessions += 1
            except Exception:
                task.failed_sessions += 1
            db.commit()
        task.status = TaskStatus.DONE
        task.completed_at = datetime.utcnow()
        db.commit()
    finally:
        db.close()


@router.get("", response_model=list[OpportunityResponse], summary="查询商机列表")
def list_opportunities(
    shop_id: Optional[str] = Query(None),
    lead_level: Optional[str] = Query(None, description="hot/warm/cold"),
    has_opportunity: Optional[bool] = Query(None),
    follow_up_priority: Optional[str] = Query(None, description="P0/P1/P2"),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(OpportunityAnalysis).join(ChatSession)
    if shop_id:
        q = q.filter(ChatSession.shop_id == shop_id)
    if lead_level:
        q = q.filter(OpportunityAnalysis.lead_level == lead_level)
    if has_opportunity is not None:
        q = q.filter(OpportunityAnalysis.has_opportunity == has_opportunity)
    if follow_up_priority:
        q = q.filter(OpportunityAnalysis.follow_up_priority == follow_up_priority)
    if date_from:
        q = q.filter(ChatSession.started_at >= date_from)
    if date_to:
        q = q.filter(ChatSession.started_at <= date_to)

    items = q.order_by(OpportunityAnalysis.analyzed_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return [OpportunityResponse.model_validate(o) for o in items]


@router.get("/{session_id}", response_model=OpportunityResponse, summary="查询单个会话的商机分析结果")
def get_opportunity(session_id: str, db: Session = Depends(get_db)):
    opp = db.query(OpportunityAnalysis).filter(OpportunityAnalysis.session_id == session_id).first()
    if not opp:
        raise HTTPException(status_code=404, detail="该会话尚未进行商机分析")
    return OpportunityResponse.model_validate(opp)
