"""响应时效分析：首响、均响、超时检测"""

from __future__ import annotations
from datetime import datetime
from typing import List, Optional, Tuple

from ..config import QualityConfig
from ..models.chat import ChatSession, Message, MessageRole
from ..models.quality import ResponseMetrics, Violation, ViolationType


def analyze_response_time(
    session: ChatSession, config: QualityConfig
) -> Tuple[ResponseMetrics, List[Violation]]:
    """
    计算响应时效指标，返回 (ResponseMetrics, 超时违规列表)。
    策略：每条买家消息之后找最近的坐席回复，计算间隔。
    """
    pairs = _build_pairs(session)
    violations: List[Violation] = []

    if not pairs:
        metrics = ResponseMetrics(
            first_response_seconds=None,
            avg_response_seconds=None,
            max_response_seconds=None,
            timeout_count=0,
            first_response_pass=True,
            avg_response_pass=True,
        )
        return metrics, violations

    intervals = [delta for _, _, delta in pairs]
    first_delta = intervals[0]
    avg_delta = sum(intervals) / len(intervals)
    max_delta = max(intervals)

    # 超时违规
    timeout_count = 0
    for customer_msg, agent_msg, delta in pairs:
        if delta > config.avg_response_sla:
            timeout_count += 1
            violations.append(Violation(
                violation_type=ViolationType.RESPONSE_TIMEOUT,
                description=f"响应超时 {delta:.0f}s（SLA {config.avg_response_sla}s）",
                evidence=f"客户消息: {customer_msg.content[:30]}...",
                message_id=agent_msg.message_id if agent_msg else customer_msg.message_id,
                severity="major",
                deduct_score=_timeout_deduct(delta, config.avg_response_sla),
            ))

    metrics = ResponseMetrics(
        first_response_seconds=round(first_delta, 1),
        avg_response_seconds=round(avg_delta, 1),
        max_response_seconds=round(max_delta, 1),
        timeout_count=timeout_count,
        first_response_pass=first_delta <= config.first_response_sla,
        avg_response_pass=avg_delta <= config.avg_response_sla,
    )
    return metrics, violations


def compute_response_score(metrics: ResponseMetrics, config: QualityConfig) -> float:
    """
    响应时效项满分 20 分。
    首响达标 +10，均响达标 +10，每次超时 -2（最多扣满）。
    """
    score = 0.0
    if metrics.first_response_seconds is None:
        return 10.0  # 无法计算时给基础分

    if metrics.first_response_pass:
        score += 10.0
    else:
        # 按超时比例扣分
        ratio = config.first_response_sla / max(metrics.first_response_seconds, 1)
        score += min(10.0 * ratio, 10.0)

    if metrics.avg_response_pass:
        score += 10.0
    else:
        ratio = config.avg_response_sla / max(metrics.avg_response_seconds, 1)
        score += min(10.0 * ratio, 10.0)

    score -= metrics.timeout_count * 2.0
    return max(round(score, 2), 0.0)


def _build_pairs(
    session: ChatSession,
) -> List[Tuple[Message, Optional[Message], float]]:
    """配对：(买家消息, 首条坐席回复, 间隔秒数)"""
    pairs = []
    messages = session.messages
    for i, msg in enumerate(messages):
        if msg.role != MessageRole.CUSTOMER:
            continue
        # 找该条客户消息之后第一条坐席回复
        agent_reply = None
        for j in range(i + 1, len(messages)):
            if messages[j].role in (MessageRole.AGENT, MessageRole.BOT):
                agent_reply = messages[j]
                break
        if agent_reply:
            delta = (agent_reply.timestamp - msg.timestamp).total_seconds()
            if delta >= 0:
                pairs.append((msg, agent_reply, delta))
    return pairs


def _timeout_deduct(actual: float, sla: float) -> float:
    """超时越严重扣分越多，最多 10 分"""
    ratio = actual / sla
    if ratio < 1.5:
        return 3.0
    if ratio < 3.0:
        return 6.0
    return 10.0
