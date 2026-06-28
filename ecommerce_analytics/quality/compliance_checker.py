"""合规检查器：违禁词、敏感行为检测"""

from __future__ import annotations
import re
from typing import List

from ..config import QualityConfig
from ..models.chat import ChatSession, Message, MessageRole
from ..models.quality import Violation, ViolationType


_IMPOLITE_PATTERNS = re.compile(
    r"(爱咋咋地|随便你|不管了|不关我事|你自己|凭什么|懒得理|不想说|说了没用)"
)


def check_compliance(session: ChatSession, config: QualityConfig) -> List[Violation]:
    """
    对会话做完整合规检查，返回所有违规项。
    检查范围：坐席消息 + 机器人消息。
    """
    violations: List[Violation] = []
    agent_msgs = session.agent_messages

    if not agent_msgs:
        return violations

    # 1. 违禁词检查
    for msg in agent_msgs:
        for word in config.forbidden_words:
            if word in msg.content:
                violations.append(Violation(
                    violation_type=ViolationType.FORBIDDEN_WORD,
                    description=f"使用违禁词「{word}」",
                    evidence=_excerpt(msg.content, word),
                    message_id=msg.message_id,
                    severity="critical",
                    deduct_score=10.0,
                ))

    # 2. 开场白缺失检查
    first_agent_msg = agent_msgs[0] if agent_msgs else None
    if first_agent_msg:
        has_greeting = any(g in first_agent_msg.content for g in config.required_greetings)
        if not has_greeting:
            violations.append(Violation(
                violation_type=ViolationType.MISSING_GREETING,
                description="首条回复缺少标准开场问候语",
                evidence=first_agent_msg.content[:50],
                message_id=first_agent_msg.message_id,
                severity="major",
                deduct_score=5.0,
            ))

    # 3. 结束语缺失检查
    last_agent_msg = agent_msgs[-1] if agent_msgs else None
    if last_agent_msg and session.ended_at:
        has_closing = any(c in last_agent_msg.content for c in config.required_closings)
        if not has_closing:
            violations.append(Violation(
                violation_type=ViolationType.MISSING_CLOSING,
                description="会话结束缺少标准结束语",
                evidence=last_agent_msg.content[:50],
                message_id=last_agent_msg.message_id,
                severity="minor",
                deduct_score=3.0,
            ))

    # 4. 不礼貌语气检查
    for msg in agent_msgs:
        match = _IMPOLITE_PATTERNS.search(msg.content)
        if match:
            violations.append(Violation(
                violation_type=ViolationType.IMPOLITE_TONE,
                description=f"语气不礼貌，包含「{match.group()}」",
                evidence=_excerpt(msg.content, match.group()),
                message_id=msg.message_id,
                severity="major",
                deduct_score=8.0,
            ))

    return violations


def _excerpt(text: str, keyword: str, window: int = 30) -> str:
    idx = text.find(keyword)
    if idx == -1:
        return text[:60]
    start = max(0, idx - window)
    end = min(len(text), idx + len(keyword) + window)
    return f"...{text[start:end]}..."
