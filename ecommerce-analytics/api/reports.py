from fastapi import APIRouter, HTTPException
from models.analysis import OpportunitySummary, QualitySummary, FullAnalysisResult
from services.analytics import summarize_opportunities, summarize_quality
from api.analysis import get_opportunity_store, get_quality_store

router = APIRouter(prefix="/reports", tags=["报表与统计"])


@router.get("/opportunity/summary", response_model=OpportunitySummary)
def opportunity_summary(shop_id: str | None = None) -> OpportunitySummary:
    """获取商机挖掘汇总数据（可按店铺过滤）。"""
    store = get_opportunity_store()
    results = list(store.values())
    return summarize_opportunities(results)


@router.get("/quality/summary", response_model=QualitySummary)
def quality_summary(shop_id: str | None = None) -> QualitySummary:
    """获取质检汇总数据（可按店铺过滤）。"""
    store = get_quality_store()
    results = list(store.values())
    return summarize_quality(results)


@router.get("/sessions/{session_id}", response_model=FullAnalysisResult)
def session_full_report(session_id: str) -> FullAnalysisResult:
    """获取单个会话的完整分析报告（商机 + 质检）。"""
    opp = get_opportunity_store().get(session_id)
    qa = get_quality_store().get(session_id)
    if not opp and not qa:
        raise HTTPException(404, f"会话 {session_id} 暂无任何分析结果")
    return FullAnalysisResult(session_id=session_id, opportunity=opp, quality=qa)


@router.get("/agents/{agent_id}/quality", response_model=QualitySummary)
def agent_quality_report(agent_id: str) -> QualitySummary:
    """按客服工号查看质检汇总（需结合session store联查）。"""
    from api.sessions import get_session_store
    sessions = get_session_store()
    qa_store = get_quality_store()

    agent_session_ids = {
        sid for sid, s in sessions.items() if s.agent_id == agent_id
    }
    results = [r for sid, r in qa_store.items() if sid in agent_session_ids]
    if not results:
        raise HTTPException(404, f"客服 {agent_id} 暂无质检数据")
    return summarize_quality(results)
