from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from schemas.analysis import DashboardStats, AgentLeaderboard
from services.analytics import get_dashboard, get_agent_leaderboard

router = APIRouter(prefix="/reports", tags=["报表看板"])


@router.get("/dashboard", response_model=DashboardStats)
async def dashboard(
    days: int = Query(7, ge=1, le=90, description="统计天数"),
    db: AsyncSession = Depends(get_db),
):
    """
    综合运营看板。
    - 会话总量、分析完成率
    - 商机漏斗（高/中/低意向分布）、平均成单概率
    - 热门商品、竞品提及排行
    - 质检通过率、平均分、平均响应时长
    - 每日趋势折线数据
    """
    return await get_dashboard(db, days=days)


@router.get("/agents", response_model=list[AgentLeaderboard])
async def agent_leaderboard(
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
):
    """
    客服绩效排行榜。
    - 按质检平均分排序
    - 含通过率、响应时长、高意向商机比例
    """
    return await get_agent_leaderboard(db, days=days)
