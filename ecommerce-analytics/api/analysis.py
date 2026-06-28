import asyncio
from concurrent.futures import ThreadPoolExecutor
from fastapi import APIRouter, HTTPException, BackgroundTasks
from models.session import SessionStatus
from models.analysis import (
    OpportunityAnalysis, QualityAnalysis,
    FullAnalysisResult, BatchAnalysisResult,
)
from services.opportunity import analyze_opportunity
from services.quality import analyze_quality
from api.sessions import get_session_store

router = APIRouter(prefix="/analysis", tags=["分析任务"])

# In-memory result stores
_opportunity_results: dict[str, OpportunityAnalysis] = {}
_quality_results: dict[str, QualityAnalysis] = {}

_executor = ThreadPoolExecutor(max_workers=5)


def _run_opportunity(session_id: str) -> None:
    sessions = get_session_store()
    session = sessions.get(session_id)
    if not session:
        return
    session.status = SessionStatus.analyzing
    try:
        result = analyze_opportunity(session)
        _opportunity_results[session_id] = result
        session.status = SessionStatus.completed
    except Exception as exc:
        session.status = SessionStatus.failed
        raise exc


def _run_quality(session_id: str) -> None:
    sessions = get_session_store()
    session = sessions.get(session_id)
    if not session:
        return
    session.status = SessionStatus.analyzing
    try:
        result = analyze_quality(session)
        _quality_results[session_id] = result
        session.status = SessionStatus.completed
    except Exception as exc:
        session.status = SessionStatus.failed
        raise exc


# ─── Opportunity endpoints ───────────────────────────────────────────────────

@router.post("/opportunity/{session_id}", response_model=OpportunityAnalysis)
def trigger_opportunity(session_id: str, background_tasks: BackgroundTasks) -> dict:
    """触发商机挖掘分析（异步后台执行）。"""
    sessions = get_session_store()
    if session_id not in sessions:
        raise HTTPException(404, f"会话 {session_id} 不存在")
    background_tasks.add_task(_run_opportunity, session_id)
    return {"message": f"商机分析已启动，请稍后查询结果", "session_id": session_id}


@router.post("/opportunity/{session_id}/sync", response_model=OpportunityAnalysis)
def trigger_opportunity_sync(session_id: str) -> OpportunityAnalysis:
    """触发商机挖掘分析（同步等待结果）。"""
    sessions = get_session_store()
    session = sessions.get(session_id)
    if not session:
        raise HTTPException(404, f"会话 {session_id} 不存在")
    try:
        result = analyze_opportunity(session)
        _opportunity_results[session_id] = result
        session.status = SessionStatus.completed
        return result
    except Exception as exc:
        session.status = SessionStatus.failed
        raise HTTPException(500, f"分析失败：{exc}")


@router.get("/opportunity/{session_id}", response_model=OpportunityAnalysis)
def get_opportunity_result(session_id: str) -> OpportunityAnalysis:
    """获取商机分析结果。"""
    result = _opportunity_results.get(session_id)
    if not result:
        raise HTTPException(404, "暂无分析结果，请先触发分析")
    return result


# ─── Quality endpoints ───────────────────────────────────────────────────────

@router.post("/quality/{session_id}", response_model=QualityAnalysis)
def trigger_quality(session_id: str, background_tasks: BackgroundTasks) -> dict:
    """触发质检分析（异步后台执行）。"""
    sessions = get_session_store()
    if session_id not in sessions:
        raise HTTPException(404, f"会话 {session_id} 不存在")
    background_tasks.add_task(_run_quality, session_id)
    return {"message": f"质检分析已启动，请稍后查询结果", "session_id": session_id}


@router.post("/quality/{session_id}/sync", response_model=QualityAnalysis)
def trigger_quality_sync(session_id: str) -> QualityAnalysis:
    """触发质检分析（同步等待结果）。"""
    sessions = get_session_store()
    session = sessions.get(session_id)
    if not session:
        raise HTTPException(404, f"会话 {session_id} 不存在")
    try:
        result = analyze_quality(session)
        _quality_results[session_id] = result
        session.status = SessionStatus.completed
        return result
    except Exception as exc:
        session.status = SessionStatus.failed
        raise HTTPException(500, f"分析失败：{exc}")


@router.get("/quality/{session_id}", response_model=QualityAnalysis)
def get_quality_result(session_id: str) -> QualityAnalysis:
    """获取质检分析结果。"""
    result = _quality_results.get(session_id)
    if not result:
        raise HTTPException(404, "暂无分析结果，请先触发分析")
    return result


# ─── Full analysis (both) ────────────────────────────────────────────────────

@router.post("/full/{session_id}/sync", response_model=FullAnalysisResult)
def trigger_full_sync(session_id: str) -> FullAnalysisResult:
    """同时触发商机挖掘 + 质检分析（同步，串行执行）。"""
    sessions = get_session_store()
    session = sessions.get(session_id)
    if not session:
        raise HTTPException(404, f"会话 {session_id} 不存在")

    opp_result, qa_result, opp_err, qa_err = None, None, None, None
    try:
        opp_result = analyze_opportunity(session)
        _opportunity_results[session_id] = opp_result
    except Exception as exc:
        opp_err = str(exc)

    try:
        qa_result = analyze_quality(session)
        _quality_results[session_id] = qa_result
    except Exception as exc:
        qa_err = str(exc)

    if opp_err and qa_err:
        raise HTTPException(500, f"两项分析均失败：商机={opp_err} 质检={qa_err}")

    session.status = SessionStatus.completed
    return FullAnalysisResult(
        session_id=session_id,
        opportunity=opp_result,
        quality=qa_result,
    )


# ─── Batch analysis ──────────────────────────────────────────────────────────

@router.post("/batch/sync", response_model=BatchAnalysisResult)
def trigger_batch_sync(
    session_ids: list[str],
    include_opportunity: bool = True,
    include_quality: bool = True,
) -> BatchAnalysisResult:
    """批量分析（同步，最多20条）。"""
    if len(session_ids) > 20:
        raise HTTPException(400, "批量同步分析最多支持20条会话")

    sessions = get_session_store()
    results: list[FullAnalysisResult] = []
    failed: list[dict] = []

    for sid in session_ids:
        session = sessions.get(sid)
        if not session:
            failed.append({"session_id": sid, "error": "会话不存在"})
            continue

        opp, qa = None, None
        err_msgs = []
        if include_opportunity:
            try:
                opp = analyze_opportunity(session)
                _opportunity_results[sid] = opp
            except Exception as exc:
                err_msgs.append(f"商机分析失败: {exc}")

        if include_quality:
            try:
                qa = analyze_quality(session)
                _quality_results[sid] = qa
            except Exception as exc:
                err_msgs.append(f"质检分析失败: {exc}")

        if err_msgs and not opp and not qa:
            session.status = SessionStatus.failed
            failed.append({"session_id": sid, "error": "; ".join(err_msgs)})
        else:
            session.status = SessionStatus.completed
            results.append(FullAnalysisResult(session_id=sid, opportunity=opp, quality=qa))

    return BatchAnalysisResult(
        total=len(session_ids),
        succeeded=len(results),
        failed=len(failed),
        results=results,
        failed_sessions=failed,
    )


def get_opportunity_store() -> dict[str, OpportunityAnalysis]:
    return _opportunity_results


def get_quality_store() -> dict[str, QualityAnalysis]:
    return _quality_results
