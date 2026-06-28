"""数据看板 & 报表 API"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.analysis import AnalyticsDashboard, AnalysisTaskResponse
from app.services.analytics_service import get_dashboard

router = APIRouter(prefix="/analytics", tags=["数据看板"])


@router.get("/dashboard", response_model=AnalyticsDashboard, summary="获取综合数据看板")
def dashboard(
    shop_id: Optional[str] = Query(None, description="店铺ID，不传则汇总全部"),
    date_from: Optional[datetime] = Query(None, description="开始时间"),
    date_to: Optional[datetime] = Query(None, description="结束时间"),
    db: Session = Depends(get_db),
):
    """
    综合数据看板，包含：
    - 商机汇总（热/温/冷线索数量、商机类型分布、高关注商品）
    - 质检汇总（通过率、各维度均分、响应时效）
    - 客服排行榜
    - 每日趋势
    """
    return get_dashboard(db, shop_id=shop_id, date_from=date_from, date_to=date_to)


@router.get("/tasks", response_model=list[AnalysisTaskResponse], summary="查询分析任务列表")
def list_tasks(
    status: Optional[str] = Query(None, description="pending/running/done/failed"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    from app.models.analysis import AnalysisTask
    q = db.query(AnalysisTask)
    if status:
        q = q.filter(AnalysisTask.status == status)
    tasks = q.order_by(AnalysisTask.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return [AnalysisTaskResponse.model_validate(t) for t in tasks]


@router.get("/tasks/{task_id}", response_model=AnalysisTaskResponse, summary="查询任务状态")
def get_task(task_id: int, db: Session = Depends(get_db)):
    from fastapi import HTTPException
    from app.models.analysis import AnalysisTask
    task = db.get(AnalysisTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return AnalysisTaskResponse.model_validate(task)
