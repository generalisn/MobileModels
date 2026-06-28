"""质检分析服务"""
import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.chat import ChatSession
from app.models.analysis import QualityInspection
from app.core.llm_client import llm_client, rule_based_quality
from app.config import settings

logger = logging.getLogger(__name__)


def _calc_response_stats(messages) -> tuple[float | None, float | None, float | None]:
    times = [
        m.response_seconds
        for m in sorted(messages, key=lambda x: x.sent_at)
        if m.role == "agent" and m.response_seconds is not None
    ]
    if not times:
        return None, None, None
    return times[0], sum(times) / len(times), max(times)


def _score_timeliness(first: float | None, avg: float | None) -> float:
    """将响应时长映射为 0~100 分"""
    if first is None:
        return 70.0
    # 30 秒内满分，超过 5 分钟扣光
    if first <= 30:
        score = 100.0
    elif first <= 60:
        score = 90.0
    elif first <= 120:
        score = 80.0
    elif first <= 300:
        score = 65.0
    else:
        score = 40.0
    # avg 再微调
    if avg and avg > 120:
        score = max(score - 10, 30)
    return round(score, 1)


def inspect_session_quality(session: ChatSession, db: Session) -> QualityInspection:
    """对单个会话执行质检分析并持久化结果"""
    if session.quality:
        db.delete(session.quality)
        db.flush()

    messages_sorted = sorted(session.messages, key=lambda x: x.sent_at)
    messages_data = [
        {"role": m.role, "content": m.content, "sent_at": m.sent_at.isoformat()}
        for m in messages_sorted
    ]
    session_meta = {
        "platform": session.platform,
        "category": session.category,
        "agent_name": session.agent_name,
    }

    first_resp, avg_resp, max_resp = _calc_response_stats(messages_sorted)
    score_timeliness = _score_timeliness(first_resp, avg_resp)

    try:
        if llm_client._client is not None:
            result = llm_client.analyze_quality(messages_data, session_meta)
        else:
            result = rule_based_quality(messages_data, session_meta)
    except Exception as e:
        logger.error("Quality inspection error for session %s: %s", session.id, e)
        result = rule_based_quality(messages_data, session_meta)

    # 将 AI 的 total_score 与时效分合并加权
    ai_total = float(result.get("total_score", 70.0))
    # 时效分占 score_timeliness 权重 = 原始加权中的 20%；AI 给出的 total 已含其他四项
    # 重新计算：其他四项 80% + 时效 20%
    final_total = round(ai_total * 0.80 + score_timeliness * 0.20, 1)
    is_passed = final_total >= settings.QI_SCORE_PASS_THRESHOLD
    grade = "A" if final_total >= 90 else "B" if final_total >= 75 else "C" if final_total >= 60 else "D"

    inspection = QualityInspection(
        session_id=session.id,
        total_score=final_total,
        is_passed=is_passed,
        grade=grade,
        score_attitude=float(result.get("score_attitude", 0.0)),
        score_timeliness=score_timeliness,
        score_professionalism=float(result.get("score_professionalism", 0.0)),
        score_compliance=float(result.get("score_compliance", 0.0)),
        score_resolution=float(result.get("score_resolution", 0.0)),
        first_response_seconds=first_resp,
        avg_response_seconds=avg_resp,
        max_response_seconds=max_resp,
        has_sensitive_words=result.get("has_sensitive_words", False),
        sensitive_words_found=result.get("sensitive_words_found", []),
        has_forbidden_content=result.get("has_forbidden_content", False),
        missing_greeting=result.get("missing_greeting", False),
        missing_closing=result.get("missing_closing", False),
        missing_solution=result.get("missing_solution", False),
        issue_resolved=result.get("issue_resolved"),
        escalated=False,
        customer_satisfaction=result.get("customer_satisfaction"),
        highlights=result.get("highlights", []),
        deductions=result.get("deductions", []),
        improvement_suggestions=result.get("improvement_suggestions", []),
        raw_analysis=result,
        inspected_at=datetime.utcnow(),
    )

    db.add(inspection)
    session.is_analyzed = True
    db.commit()
    db.refresh(inspection)
    return inspection
