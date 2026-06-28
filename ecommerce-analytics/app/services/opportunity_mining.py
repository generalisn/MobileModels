"""商机挖掘服务"""
import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.chat import ChatSession
from app.models.analysis import OpportunityAnalysis
from app.core.llm_client import llm_client, rule_based_opportunity

logger = logging.getLogger(__name__)


def _compute_response_times(messages) -> tuple[float | None, float | None, float | None]:
    """从消息列表中统计响应时间"""
    times = [m.response_seconds for m in messages if m.role == "agent" and m.response_seconds is not None]
    if not times:
        return None, None, None
    return times[0], sum(times) / len(times), max(times)


def analyze_session_opportunity(session: ChatSession, db: Session) -> OpportunityAnalysis:
    """对单个会话执行商机挖掘并持久化结果"""
    if session.opportunity:
        db.delete(session.opportunity)
        db.flush()

    messages_data = [
        {"role": m.role, "content": m.content, "sent_at": m.sent_at.isoformat()}
        for m in sorted(session.messages, key=lambda x: x.sent_at)
    ]
    session_meta = {
        "platform": session.platform,
        "category": session.category,
        "product_ids": session.product_ids or [],
        "agent_name": session.agent_name,
    }

    try:
        if llm_client._client is not None:
            result = llm_client.analyze_opportunity(messages_data, session_meta)
        else:
            result = rule_based_opportunity(messages_data, session_meta)
    except Exception as e:
        logger.error("Opportunity analysis error for session %s: %s", session.id, e)
        result = rule_based_opportunity(messages_data, session_meta)

    analysis = OpportunityAnalysis(
        session_id=session.id,
        has_opportunity=result.get("has_opportunity", False),
        opportunity_types=result.get("opportunity_types", []),
        lead_level=result.get("lead_level"),
        confidence_score=float(result.get("confidence_score", 0.0)),
        customer_intent=result.get("customer_intent"),
        interested_products=result.get("interested_products", []),
        price_sensitivity=result.get("price_sensitivity"),
        purchase_urgency=result.get("purchase_urgency"),
        sentiment_overall=result.get("sentiment_overall"),
        churn_risk=result.get("churn_risk"),
        complaint_detected=result.get("complaint_detected", False),
        follow_up_action=result.get("follow_up_action"),
        follow_up_priority=result.get("follow_up_priority"),
        recommended_products=result.get("recommended_products", []),
        suggested_discount=result.get("suggested_discount"),
        raw_analysis=result,
        analyzed_at=datetime.utcnow(),
    )

    db.add(analysis)
    session.is_analyzed = True
    db.commit()
    db.refresh(analysis)
    return analysis
