from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from services.analytics import AnalyticsService

router = APIRouter(prefix="/dashboard", tags=["数据看板"])


def _parse_date(s: str | None) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s)


@router.get("/overview", summary="运营总览")
async def overview(
    db: Annotated[AsyncSession, Depends(get_db)],
    start_date: str | None = Query(None, description="开始日期 ISO 格式，如 2024-01-01"),
    end_date: str | None = Query(None, description="结束日期 ISO 格式"),
):
    svc = AnalyticsService(db)
    sd = _parse_date(start_date)
    ed = _parse_date(end_date)

    opp_summary, qc_summary = (
        await svc.get_opportunity_summary(sd, ed),
        await svc.get_quality_summary(sd, ed),
    )

    return {
        "time_range": {"start": start_date, "end": end_date},
        "opportunity": opp_summary,
        "quality": qc_summary,
    }


@router.get("/opportunity", summary="商机分析看板")
async def opportunity_dashboard(
    db: Annotated[AsyncSession, Depends(get_db)],
    start_date: str | None = None,
    end_date: str | None = None,
):
    svc = AnalyticsService(db)
    return await svc.get_opportunity_summary(_parse_date(start_date), _parse_date(end_date))


@router.get("/quality", summary="质检分析看板")
async def quality_dashboard(
    db: Annotated[AsyncSession, Depends(get_db)],
    start_date: str | None = None,
    end_date: str | None = None,
):
    svc = AnalyticsService(db)
    return await svc.get_quality_summary(_parse_date(start_date), _parse_date(end_date))


@router.get("/agents", summary="客服绩效排行榜")
async def agent_leaderboard(
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = Query(10, ge=1, le=50, description="返回前N名"),
):
    svc = AnalyticsService(db)
    return {"leaderboard": await svc.get_agent_leaderboard(limit)}


@router.get("/trend", summary="质检评分趋势")
async def quality_trend(
    db: Annotated[AsyncSession, Depends(get_db)],
    days: int = Query(7, ge=1, le=90, description="查看最近N天"),
):
    svc = AnalyticsService(db)
    return {"days": days, "trend": await svc.get_trend(days)}
