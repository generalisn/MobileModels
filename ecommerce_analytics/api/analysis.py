from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.analysis import OpportunityAnalysis, QualityInspection
from services.opportunity_mining import OpportunityMiningService
from services.quality_inspection import QualityInspectionService

router = APIRouter(prefix="/analysis", tags=["智能分析"])


@router.post(
    "/opportunity/{conversation_id}",
    summary="触发商机挖掘分析",
    description="对指定会话进行商机识别，返回商机类型、评分、跟进建议等。",
)
async def analyze_opportunity(
    conversation_id: str, db: Annotated[AsyncSession, Depends(get_db)]
):
    try:
        svc = OpportunityMiningService(db)
        opp = await svc.analyze(conversation_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"分析失败: {e}")

    return {
        "conversation_id": opp.conversation_id,
        "opportunity_type": opp.opportunity_type,
        "opportunity_score": opp.opportunity_score,
        "urgency_level": opp.urgency_level,
        "product_interests": opp.get_product_interests(),
        "budget_range": opp.budget_range,
        "key_signals": opp.get_key_signals(),
        "recommended_actions": opp.get_recommended_actions(),
        "follow_up_required": opp.follow_up_required,
        "follow_up_deadline": opp.follow_up_deadline,
        "summary": opp.summary,
        "analyzed_at": opp.analyzed_at,
    }


@router.post(
    "/quality/{conversation_id}",
    summary="触发质检分析",
    description="对指定会话进行多维度质检评分，识别违规行为并给出改进建议。",
)
async def inspect_quality(
    conversation_id: str, db: Annotated[AsyncSession, Depends(get_db)]
):
    try:
        svc = QualityInspectionService(db)
        qc = await svc.inspect(conversation_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"质检失败: {e}")

    return {
        "conversation_id": qc.conversation_id,
        "agent_id": qc.agent_id,
        "scores": {
            "response_time": qc.score_response_time,
            "attitude": qc.score_attitude,
            "professionalism": qc.score_professionalism,
            "compliance": qc.score_compliance,
            "resolution": qc.score_resolution,
        },
        "total_score": qc.total_score,
        "grade": qc.grade,
        "violations": qc.get_violations(),
        "forbidden_words_found": qc.get_forbidden_words_found(),
        "highlights": qc.get_highlights(),
        "improvement_suggestions": qc.get_improvement_suggestions(),
        "avg_response_time_seconds": qc.avg_response_time_seconds,
        "customer_sentiment": qc.customer_sentiment,
        "is_resolved": qc.is_resolved,
        "review_summary": qc.review_summary,
        "inspected_at": qc.inspected_at,
    }


@router.post(
    "/batch",
    summary="批量分析（商机 + 质检）",
    description="同时对一个会话执行商机挖掘和质检分析。",
)
async def batch_analyze(
    conversation_id: str, db: Annotated[AsyncSession, Depends(get_db)]
):
    opp_result = {}
    qc_result = {}
    errors = []

    try:
        opp = await OpportunityMiningService(db).analyze(conversation_id)
        opp_result = {
            "opportunity_type": opp.opportunity_type,
            "opportunity_score": opp.opportunity_score,
            "urgency_level": opp.urgency_level,
            "follow_up_required": opp.follow_up_required,
            "summary": opp.summary,
        }
    except Exception as e:
        errors.append(f"商机分析失败: {e}")

    try:
        qc = await QualityInspectionService(db).inspect(conversation_id)
        qc_result = {
            "total_score": qc.total_score,
            "grade": qc.grade,
            "is_resolved": qc.is_resolved,
            "customer_sentiment": qc.customer_sentiment,
            "violations_count": len(qc.get_violations()),
        }
    except Exception as e:
        errors.append(f"质检失败: {e}")

    return {
        "conversation_id": conversation_id,
        "opportunity": opp_result,
        "quality": qc_result,
        "errors": errors,
    }


@router.get("/opportunity/{conversation_id}", summary="获取商机分析结果")
async def get_opportunity(
    conversation_id: str, db: Annotated[AsyncSession, Depends(get_db)]
):
    result = await db.execute(
        select(OpportunityAnalysis).where(
            OpportunityAnalysis.conversation_id == conversation_id
        )
    )
    opp = result.scalar_one_or_none()
    if not opp:
        raise HTTPException(status_code=404, detail="未找到分析结果，请先触发分析")

    return {
        "conversation_id": opp.conversation_id,
        "opportunity_type": opp.opportunity_type,
        "opportunity_score": opp.opportunity_score,
        "urgency_level": opp.urgency_level,
        "product_interests": opp.get_product_interests(),
        "budget_range": opp.budget_range,
        "key_signals": opp.get_key_signals(),
        "recommended_actions": opp.get_recommended_actions(),
        "follow_up_required": opp.follow_up_required,
        "follow_up_deadline": opp.follow_up_deadline,
        "summary": opp.summary,
        "analyzed_at": opp.analyzed_at,
    }


@router.get("/quality/{conversation_id}", summary="获取质检分析结果")
async def get_quality(
    conversation_id: str, db: Annotated[AsyncSession, Depends(get_db)]
):
    result = await db.execute(
        select(QualityInspection).where(
            QualityInspection.conversation_id == conversation_id
        )
    )
    qc = result.scalar_one_or_none()
    if not qc:
        raise HTTPException(status_code=404, detail="未找到质检结果，请先触发质检")

    return {
        "conversation_id": qc.conversation_id,
        "agent_id": qc.agent_id,
        "scores": {
            "response_time": qc.score_response_time,
            "attitude": qc.score_attitude,
            "professionalism": qc.score_professionalism,
            "compliance": qc.score_compliance,
            "resolution": qc.score_resolution,
        },
        "total_score": qc.total_score,
        "grade": qc.grade,
        "violations": qc.get_violations(),
        "forbidden_words_found": qc.get_forbidden_words_found(),
        "highlights": qc.get_highlights(),
        "improvement_suggestions": qc.get_improvement_suggestions(),
        "avg_response_time_seconds": qc.avg_response_time_seconds,
        "customer_sentiment": qc.customer_sentiment,
        "is_resolved": qc.is_resolved,
        "review_summary": qc.review_summary,
        "inspected_at": qc.inspected_at,
    }
