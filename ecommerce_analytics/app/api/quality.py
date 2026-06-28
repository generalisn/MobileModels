"""质检分析接口"""
from __future__ import annotations
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException

from app.api.conversations import get_store
from app.services.quality_inspection import QualityInspectionEngine

router = APIRouter(prefix="/quality", tags=["质检分析"])

_engine = QualityInspectionEngine(response_timeout_seconds=60)
_report_store: Dict[str, Any] = {}


def _report_to_dict(report: Any) -> Dict:
    return {
        "report_id": report.report_id,
        "conversation_id": report.conversation_id,
        "agent_id": report.agent_id,
        "agent_name": report.agent_name,
        "inspected_at": report.inspected_at.isoformat(),
        "total_score": report.total_score,
        "dimension_scores": report.dimension_scores,
        "resolution_achieved": report.resolution_achieved,
        "customer_satisfaction_inferred": report.customer_satisfaction_inferred,
        "violations": [
            {
                "violation_id": v.violation_id,
                "type": v.type.value,
                "severity": v.severity,
                "message_id": v.message_id,
                "evidence_text": v.evidence_text,
                "description": v.description,
                "deduction_points": v.deduction_points,
            }
            for v in report.violations
        ],
        "script_adherence": {
            "greeting_correct": report.script_adherence.greeting_correct,
            "identity_disclosed": report.script_adherence.identity_disclosed,
            "closing_correct": report.script_adherence.closing_correct,
            "empathy_expressed": report.script_adherence.empathy_expressed,
            "solution_offered": report.script_adherence.solution_offered,
            "adherence_score": report.script_adherence.adherence_score,
        },
        "response_time_stats": {
            "first_reply_seconds": report.response_time_stats.first_reply_seconds,
            "avg_reply_seconds": report.response_time_stats.avg_reply_seconds,
            "max_reply_seconds": report.response_time_stats.max_reply_seconds,
            "timeout_count": report.response_time_stats.timeout_count,
            "timeout_threshold_seconds": report.response_time_stats.timeout_threshold_seconds,
        },
        "sentiment_timeline": {
            "customer_overall": report.sentiment_timeline.customer_overall.value,
            "agent_overall": report.sentiment_timeline.agent_overall.value,
            "escalation_detected": report.sentiment_timeline.escalation_detected,
        },
    }


@router.post("/inspect/{conversation_id}", summary="对单条会话执行质检")
def inspect_conversation(conversation_id: str):
    store = get_store()
    conv = store.get(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")
    report = _engine.inspect(conv)
    _report_store[report.report_id] = report
    return _report_to_dict(report)


@router.post("/inspect/batch", summary="批量质检（按 conversation_id 列表）")
def inspect_batch(conversation_ids: List[str]):
    store = get_store()
    results = []
    missing = []
    for cid in conversation_ids:
        conv = store.get(cid)
        if not conv:
            missing.append(cid)
            continue
        report = _engine.inspect(conv)
        _report_store[report.report_id] = report
        results.append(_report_to_dict(report))
    return {"inspected": len(results), "missing": missing, "reports": results}


@router.get("/reports/{report_id}", summary="获取质检报告")
def get_report(report_id: str):
    report = _report_store.get(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="报告不存在")
    return _report_to_dict(report)


@router.get("/reports", summary="质检报告列表")
def list_reports(agent_id: str | None = None, min_score: float = 0, max_score: float = 100):
    items = list(_report_store.values())
    if agent_id:
        items = [r for r in items if r.agent_id == agent_id]
    items = [r for r in items if min_score <= r.total_score <= max_score]
    items.sort(key=lambda r: r.total_score)
    return {
        "total": len(items),
        "items": [
            {
                "report_id": r.report_id,
                "conversation_id": r.conversation_id,
                "agent_name": r.agent_name,
                "total_score": r.total_score,
                "violation_count": len(r.violations),
                "resolution_achieved": r.resolution_achieved,
                "customer_satisfaction_inferred": r.customer_satisfaction_inferred,
            }
            for r in items
        ],
    }


def get_report_store() -> Dict[str, Any]:
    return _report_store
