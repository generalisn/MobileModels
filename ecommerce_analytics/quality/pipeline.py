"""质检流水线：整合合规、话术、响应时效、情感、解决率"""

from __future__ import annotations
import uuid
from datetime import datetime
from typing import List, Optional

from ..config import QualityConfig, DEFAULT_CONFIG
from ..models.chat import ChatSession, MessageRole
from ..models.quality import QualityReport, QualityScore, Violation
from .compliance_checker import check_compliance
from .response_timer import analyze_response_time, compute_response_score
from .script_checker import check_scripts
from .sentiment_analyzer import (
    analyze_session_sentiment,
    avg_sentiment,
)


class QualityPipeline:
    """
    质检分析流水线。

    用法:
        pipeline = QualityPipeline()
        report = pipeline.inspect(session)
    """

    def __init__(self, config: Optional[QualityConfig] = None) -> None:
        self.config = config or DEFAULT_CONFIG.quality

    def inspect(self, session: ChatSession) -> QualityReport:
        """对单条会话做完整质检，返回质检报告"""
        violations: List[Violation] = []

        # Step 1: 合规检查
        compliance_violations = check_compliance(session, self.config)
        violations.extend(compliance_violations)

        # Step 2: 响应时效分析
        response_metrics, timeout_violations = analyze_response_time(session, self.config)
        violations.extend(timeout_violations)

        # Step 3: 话术检查
        script_result = check_scripts(session, self.config)

        # Step 4: 情感分析
        sentiment_points = analyze_session_sentiment(session)
        customer_sentiment = avg_sentiment(sentiment_points, MessageRole.CUSTOMER.value)
        agent_sentiment = avg_sentiment(sentiment_points, MessageRole.AGENT.value)

        # Step 5: 问题解决率判断
        is_resolved, resolution_type = _detect_resolution(session)
        if not is_resolved:
            violations.append(Violation(
                violation_type=Violation.__class__,  # type: ignore[arg-type]
                description="会话结束时问题可能未解决",
                evidence="",
                message_id="",
                severity="minor",
                deduct_score=3.0,
            ))
            # 修正为正确类型
            violations[-1].__class__ = Violation
            from ..models.quality import ViolationType
            violations[-1].violation_type = ViolationType.UNRESOLVED_ISSUE

        # Step 6: 各项评分
        compliance_score = _calc_compliance_score(compliance_violations, self.config)
        script_score = script_result["script_score"]
        response_score = compute_response_score(response_metrics, self.config)
        sentiment_score = _calc_sentiment_score(customer_sentiment, self.config)
        resolution_score = 10.0 if is_resolved else 5.0

        total = round(
            compliance_score + script_score + response_score + sentiment_score + resolution_score,
            2,
        )

        quality_score = QualityScore(
            compliance_score=round(compliance_score, 2),
            script_score=round(script_score, 2),
            response_score=round(response_score, 2),
            sentiment_score=round(sentiment_score, 2),
            resolution_score=round(resolution_score, 2),
            total_score=round(min(total, 100.0), 2),
        )

        # 改进建议
        suggestions = _build_suggestions(
            violations, script_result, response_metrics, customer_sentiment, self.config
        )

        return QualityReport(
            report_id=str(uuid.uuid4()),
            session_id=session.session_id,
            shop_id=session.shop_id,
            agent_id=session.agent_id,
            inspected_at=datetime.now(),
            score=quality_score,
            violations=violations,
            sentiment_points=sentiment_points,
            response_metrics=response_metrics,
            customer_sentiment_avg=customer_sentiment,
            agent_sentiment_avg=agent_sentiment,
            is_resolved=is_resolved,
            resolution_type=resolution_type,
            improvement_suggestions=suggestions,
        )

    def batch_inspect(self, sessions: List[ChatSession]) -> List[QualityReport]:
        """批量质检"""
        return [self.inspect(s) for s in sessions]


# -------- 辅助计算 --------

def _calc_compliance_score(violations: List[Violation], config: QualityConfig) -> float:
    """合规满分30分，按违规扣分"""
    deduct = sum(v.deduct_score for v in violations
                 if v.violation_type.value in ("forbidden_word", "impolite_tone",
                                                "missing_greeting", "missing_closing"))
    return max(30.0 - deduct, 0.0)


def _calc_sentiment_score(customer_sentiment: float, config: QualityConfig) -> float:
    """
    情感项满分15分。
    客户情感均值 > 0.5 → 15分，0~0.5 → 10~15分，负面 → 按比例扣减。
    """
    if customer_sentiment >= 0.5:
        return 15.0
    if customer_sentiment >= 0:
        return 10.0 + 10.0 * customer_sentiment
    # 负面情感
    return max(15.0 + 15.0 * customer_sentiment, 0.0)


def _detect_resolution(session: ChatSession):
    """启发式判断问题是否解决"""
    _RESOLVED_SIGNALS = [
        "解决了", "好的", "谢谢", "满意", "好的好的", "明白了",
        "知道了", "好的谢谢", "收到", "好的收到", "OK", "ok",
    ]
    _UNRESOLVED_SIGNALS = [
        "没解决", "还是不行", "依然", "还是有问题", "没有解决",
        "还没", "为什么还", "仍然",
    ]

    customer_msgs = session.customer_messages
    if not customer_msgs:
        return True, "no_customer_message"

    last_customer_text = customer_msgs[-1].content
    for signal in _RESOLVED_SIGNALS:
        if signal in last_customer_text:
            return True, "customer_confirmed"
    for signal in _UNRESOLVED_SIGNALS:
        if signal in last_customer_text:
            return False, "customer_unresolved"

    # 会话有正常结束且坐席最后发言 → 推断已解决
    if session.ended_at and session.agent_messages:
        last_msg = session.messages[-1]
        if last_msg.role.value in ("agent", "bot"):
            return True, "agent_closed"

    return False, "unknown"


def _build_suggestions(
    violations: List[Violation],
    script_result: dict,
    response_metrics,
    customer_sentiment: float,
    config: QualityConfig,
) -> List[str]:
    suggestions = []
    from ..models.quality import ViolationType
    types = {v.violation_type for v in violations}

    if ViolationType.FORBIDDEN_WORD in types:
        suggestions.append("存在违禁词使用，建议坐席加强合规培训，严格遵守用语规范。")
    if ViolationType.MISSING_GREETING in types:
        suggestions.append("首条回复缺少问候语，建议设置标准化开场白话术模板。")
    if ViolationType.RESPONSE_TIMEOUT in types:
        suggestions.append(
            f"存在响应超时，建议优化坐席排班，确保首响 ≤{config.first_response_sla}s。"
        )
    if script_result.get("overall_hit_rate", 1.0) < 0.6:
        suggestions.append("场景话术命中率偏低，建议结合话术库进行专项培训。")
    if customer_sentiment < config.negative_sentiment_threshold:
        suggestions.append("客户情感负向明显，建议坐席主动表达关怀，使用安抚话术缓解情绪。")
    if ViolationType.IMPOLITE_TONE in types:
        suggestions.append("坐席用语语气不当，建议及时提醒并做针对性辅导。")
    return suggestions
