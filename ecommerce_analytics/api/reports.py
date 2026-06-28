from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from database.db import get_db
from models.analysis import (
    AgentPerformance, DashboardOverview, OpportunityFunnel, QualitySummary,
)
from services.analytics import (
    get_agent_performance, get_opportunity_funnel, get_overview, get_quality_summary,
)

router = APIRouter(prefix="/dashboard", tags=["运营看板"])

PeriodType = Literal["today", "week", "month"]


@router.get("/overview", response_model=DashboardOverview, summary="运营总览")
async def dashboard_overview(
    shop_id: str = Query(..., description="店铺ID"),
    period: PeriodType = Query("week", description="统计周期：today/week/month"),
    db: AsyncSession = Depends(get_db),
):
    """运营总览：会话量、质检均分、商机数、风险会话、解决率等核心指标。"""
    return await get_overview(period, shop_id, db)


@router.get("/opportunities", response_model=OpportunityFunnel, summary="商机漏斗")
async def opportunity_funnel(
    shop_id: str = Query(..., description="店铺ID"),
    period: PeriodType = Query("week", description="统计周期"),
    db: AsyncSession = Depends(get_db),
):
    """商机漏斗：意向分层、标签分布、核心痛点 Top10、向上/交叉销售机会数量。"""
    return await get_opportunity_funnel(period, shop_id, db)


@router.get("/quality", response_model=QualitySummary, summary="质检汇总")
async def quality_summary(
    shop_id: str = Query(..., description="店铺ID"),
    period: PeriodType = Query("week", description="统计周期"),
    db: AsyncSession = Depends(get_db),
):
    """质检汇总：评分分布、首响达标率、解决率、Top违规类型、高频风险标记。"""
    return await get_quality_summary(period, shop_id, db)


@router.get("/agents", response_model=list[AgentPerformance], summary="客服绩效排名")
async def agent_leaderboard(
    shop_id: str = Query(..., description="店铺ID"),
    period: PeriodType = Query("week", description="统计周期"),
    db: AsyncSession = Depends(get_db),
):
    """客服绩效排名：按质检均分从高到低排列，包含解决率、商机转化率、违规次数。"""
    return await get_agent_performance(period, shop_id, db)
