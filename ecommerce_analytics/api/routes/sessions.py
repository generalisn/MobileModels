"""会话管理路由：导入、查询"""

from fastapi import APIRouter
from typing import List

from ..schemas import BatchSessionIn, SessionIn, SuccessResponse
from ..converters import session_in_to_model
from ...opportunity.pipeline import OpportunityPipeline
from ...quality.pipeline import QualityPipeline
from ...analytics.alert_engine import AlertEngine

router = APIRouter(prefix="/sessions", tags=["会话管理"])

_opportunity_pipeline = OpportunityPipeline()
_quality_pipeline = QualityPipeline()
_alert_engine = AlertEngine()


@router.post("/analyze", summary="单会话分析（商机+质检）")
def analyze_session(payload: SessionIn):
    """
    导入单条会话，同步返回商机分析和质检报告。
    """
    from ..schemas import OpportunityOut, QualityReportOut
    from ..converters import opportunity_to_out, quality_report_to_out, alert_to_out

    session = session_in_to_model(payload)

    opportunity = _opportunity_pipeline.analyze(session)
    report = _quality_pipeline.inspect(session)

    opp_alerts = _alert_engine.evaluate_opportunity(opportunity)
    qc_alerts = _alert_engine.evaluate_quality(report)
    all_alerts = [alert_to_out(a) for a in opp_alerts + qc_alerts]

    return {
        "session_id": session.session_id,
        "opportunity": opportunity_to_out(opportunity),
        "quality_report": quality_report_to_out(report),
        "alerts": all_alerts,
    }


@router.post("/batch-analyze", summary="批量会话分析")
def batch_analyze_sessions(payload: BatchSessionIn):
    """
    批量导入会话，返回全部商机和质检结果汇总。
    适用于离线导入和定时同步场景。
    """
    from ..schemas import BatchOpportunityOut, BatchQualityOut
    from ..converters import opportunity_to_out, quality_report_to_out

    sessions = [session_in_to_model(s) for s in payload.sessions]
    opportunities = _opportunity_pipeline.batch_analyze(sessions)
    reports = _quality_pipeline.batch_inspect(sessions)

    return {
        "total_sessions": len(sessions),
        "opportunities": {
            "total": len(opportunities),
            "items": [opportunity_to_out(o) for o in opportunities],
        },
        "quality_reports": {
            "total": len(reports),
            "items": [quality_report_to_out(r) for r in reports],
        },
    }
