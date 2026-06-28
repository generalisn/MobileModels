"""
FastAPI application — REST API for the e-commerce customer service analytics platform.

Endpoints
─────────
POST   /api/v1/conversations/analyze          单条会话分析（商机+质检）
POST   /api/v1/conversations/batch            批量分析
GET    /api/v1/conversations/{id}/opportunity 查询商机结果
GET    /api/v1/conversations/{id}/quality     查询质检结果
GET    /api/v1/analytics/summary              汇总统计（需传入报告集合）
GET    /api/v1/analytics/alerts               告警列表
GET    /api/v1/health                         健康检查
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .analytics import compute_summary, generate_alerts
from .config import settings
from .models import (
    AnalysisReport,
    BatchAnalysisRequest,
    BatchAnalysisResult,
    Conversation,
    OpportunityResult,
    QualityResult,
    SummaryStats,
)
from .opportunity import analyze_opportunity
from .quality import analyze_quality

logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description=(
        "电商客服智能分析平台 — 提供商机挖掘、质检评分、BI看板、实时告警等能力。\n\n"
        "**核心能力**\n"
        "- 🔍 **商机挖掘**：意向等级(A/B/C/D)、购买阶段、商机评分、跟进策略\n"
        "- ✅ **质检分析**：6维评分、违禁词检测、响应时长、投诉风险预警\n"
        "- 📊 **BI看板**：商机漏斗、客服绩效排名、质检趋势、竞品分析\n"
        "- 🚨 **实时告警**：高投诉风险、A级热门商机、违禁词命中\n"
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── In-memory store (replace with DB in production) ───────────────────────────

_opportunity_store: dict[str, OpportunityResult] = {}
_quality_store: dict[str, QualityResult] = {}
_report_store: dict[str, AnalysisReport] = {}


# ── Request/Response helpers ──────────────────────────────────────────────────

class SingleAnalysisRequest(BaseModel):
    conversation: Conversation
    run_opportunity: bool = True
    run_quality: bool = True


class SummaryRequest(BaseModel):
    conversation_ids: list[str]
    period_start: datetime
    period_end: datetime


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/api/v1/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "version": settings.app_version,
        "model": settings.analysis_model,
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.post(
    "/api/v1/conversations/analyze",
    response_model=AnalysisReport,
    tags=["Analysis"],
    summary="单条会话分析",
    description="对单条会话同时执行商机挖掘和质检分析，结果存入内存并返回。",
)
def analyze_single(request: SingleAnalysisRequest) -> AnalysisReport:
    conv = request.conversation
    t0 = time.perf_counter()

    opp_result: Optional[OpportunityResult] = None
    qual_result: Optional[QualityResult] = None
    errors: list[str] = []

    if request.run_opportunity:
        try:
            opp_result = analyze_opportunity(conv)
            _opportunity_store[conv.conversation_id] = opp_result
        except Exception as exc:
            logger.exception("Opportunity analysis failed for %s", conv.conversation_id)
            errors.append(f"opportunity: {exc}")

    if request.run_quality:
        try:
            qual_result = analyze_quality(conv)
            _quality_store[conv.conversation_id] = qual_result
        except Exception as exc:
            logger.exception("Quality analysis failed for %s", conv.conversation_id)
            errors.append(f"quality: {exc}")

    if errors and not opp_result and not qual_result:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"errors": errors},
        )

    report = AnalysisReport(
        conversation_id=conv.conversation_id,
        opportunity=opp_result,
        quality=qual_result,
        processing_time_ms=round((time.perf_counter() - t0) * 1000, 2),
    )
    _report_store[conv.conversation_id] = report
    return report


@app.post(
    "/api/v1/conversations/batch",
    response_model=BatchAnalysisResult,
    tags=["Analysis"],
    summary="批量会话分析",
    description="批量提交多条会话，并发执行商机+质检分析。",
)
async def analyze_batch(request: BatchAnalysisRequest) -> BatchAnalysisResult:
    async def _run_one(conv: Conversation) -> tuple[AnalysisReport | None, dict | None]:
        single_req = SingleAnalysisRequest(
            conversation=conv,
            run_opportunity=request.run_opportunity,
            run_quality=request.run_quality,
        )
        try:
            loop = asyncio.get_event_loop()
            report = await loop.run_in_executor(None, analyze_single, single_req)
            return report, None
        except Exception as exc:
            logger.exception("Batch item failed: %s", conv.conversation_id)
            return None, {"conversation_id": conv.conversation_id, "error": str(exc)}

    tasks = [_run_one(conv) for conv in request.conversations]
    results = await asyncio.gather(*tasks)

    reports: list[AnalysisReport] = []
    errors: list[dict] = []
    for report, err in results:
        if report:
            reports.append(report)
        if err:
            errors.append(err)

    return BatchAnalysisResult(
        total=len(request.conversations),
        succeeded=len(reports),
        failed=len(errors),
        reports=reports,
        errors=errors,
    )


@app.get(
    "/api/v1/conversations/{conversation_id}/opportunity",
    response_model=OpportunityResult,
    tags=["Results"],
    summary="查询商机分析结果",
)
def get_opportunity(conversation_id: str) -> OpportunityResult:
    result = _opportunity_store.get(conversation_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Opportunity result not found for conversation: {conversation_id}",
        )
    return result


@app.get(
    "/api/v1/conversations/{conversation_id}/quality",
    response_model=QualityResult,
    tags=["Results"],
    summary="查询质检分析结果",
)
def get_quality(conversation_id: str) -> QualityResult:
    result = _quality_store.get(conversation_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quality result not found for conversation: {conversation_id}",
        )
    return result


@app.post(
    "/api/v1/analytics/summary",
    response_model=SummaryStats,
    tags=["Analytics"],
    summary="汇总统计 / BI看板数据",
    description=(
        "传入 conversation_ids 列表和时间范围，返回商机漏斗、"
        "质检分布、客服绩效排名等汇总指标。"
    ),
)
def get_summary(request: SummaryRequest) -> SummaryStats:
    reports = [
        _report_store[cid]
        for cid in request.conversation_ids
        if cid in _report_store
    ]
    if not reports:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No analyzed reports found for the provided conversation IDs.",
        )
    return compute_summary(reports, request.period_start, request.period_end)


@app.post(
    "/api/v1/analytics/alerts",
    response_model=list[dict],
    tags=["Analytics"],
    summary="获取告警列表",
    description="根据已分析的会话 ID 列表，生成高投诉风险、A级商机、违禁词等告警。",
)
def get_alerts(
    conversation_ids: list[str],
    level: Optional[str] = Query(None, description="过滤告警级别: high / medium / low"),
) -> list[dict]:
    reports = [_report_store[cid] for cid in conversation_ids if cid in _report_store]
    alerts = generate_alerts(reports)
    if level:
        alerts = [a for a in alerts if a["level"] == level]
    return alerts
