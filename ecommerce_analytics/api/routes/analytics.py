"""分析报表路由：店铺概览、坐席绩效、趋势分析"""

from __future__ import annotations
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Query

router = APIRouter(prefix="/analytics", tags=["分析报表"])

# 内存存储（生产环境接入数据库）
_reports_store: list = []
_opportunities_store: list = []


def register_results(reports: list, opportunities: list) -> None:
    """由其他路由调用，写入本次分析结果供聚合使用"""
    _reports_store.extend(reports)
    _opportunities_store.extend(opportunities)


@router.get("/shop-overview", summary="店铺概览报表")
def shop_overview(
    shop_id: str = Query(..., description="店铺ID"),
    period_days: int = Query(7, description="统计周期（天）"),
):
    """
    返回指定店铺近 N 天的质检均分、违规分布、商机漏斗、解决率等概览数据。
    """
    from ...analytics.aggregator import aggregate_shop_overview

    cutoff = datetime.now() - timedelta(days=period_days)
    reports = [r for r in _reports_store
               if r.shop_id == shop_id and r.inspected_at >= cutoff]
    opps = [o for o in _opportunities_store
            if o.shop_id == shop_id and o.detected_at >= cutoff]

    return aggregate_shop_overview(reports, opps, period_days)


@router.get("/agent-performance", summary="坐席绩效排行")
def agent_performance(shop_id: str = Query(..., description="店铺ID")):
    """
    返回该店铺所有坐席的质检均分、违规数、解决率、客户情感均值及排名。
    """
    from ...analytics.aggregator import aggregate_agent_performance

    reports = [r for r in _reports_store if r.shop_id == shop_id]
    return {"agents": aggregate_agent_performance(reports)}


@router.get("/trend", summary="趋势分析")
def trend_report(
    shop_id: str = Query(..., description="店铺ID"),
    period_days: int = Query(30, description="统计周期（天）"),
    granularity: str = Query("day", description="day | week"),
):
    """
    返回指定周期内按天/周的质检均分趋势和商机数量趋势。
    """
    from ...analytics.aggregator import build_trend_report

    cutoff = datetime.now() - timedelta(days=period_days)
    reports = [r for r in _reports_store
               if r.shop_id == shop_id and r.inspected_at >= cutoff]
    opps = [o for o in _opportunities_store
            if o.shop_id == shop_id and o.detected_at >= cutoff]

    return build_trend_report(reports, opps, granularity)


@router.get("/hot-keywords", summary="买家热词分析")
def hot_keywords(
    shop_id: str = Query(..., description="店铺ID"),
    top_n: int = Query(20, description="返回前N个热词"),
):
    """
    统计近期买家侧高频词，帮助运营了解客户关注点和商品热度。
    此接口需要原始会话数据，当前返回从商机中提取的热词汇总。
    """
    from collections import Counter

    cutoff = datetime.now() - timedelta(days=30)
    opps = [o for o in _opportunities_store
            if o.shop_id == shop_id and o.detected_at >= cutoff]

    counter: Counter = Counter()
    for o in opps:
        counter.update(o.hot_keywords)

    return {
        "shop_id": shop_id,
        "top_keywords": [
            {"keyword": word, "count": count}
            for word, count in counter.most_common(top_n)
        ],
    }
