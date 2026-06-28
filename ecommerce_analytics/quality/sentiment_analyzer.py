"""情感分析器：基于词典的轻量情感打分，无外部依赖"""

from __future__ import annotations
import re
from typing import List, Tuple

from ..models.chat import ChatSession, Message, MessageRole
from ..models.quality import SentimentLabel, SentimentPoint


# 正面情感词
_POSITIVE_WORDS: List[Tuple[str, float]] = [
    ("非常满意", 0.9), ("很满意", 0.8), ("满意", 0.6), ("太棒了", 0.8),
    ("很好", 0.6), ("不错", 0.5), ("赞", 0.5), ("好评", 0.7), ("完美", 0.8),
    ("喜欢", 0.6), ("感谢", 0.5), ("谢谢", 0.4), ("太好了", 0.7),
    ("真的好", 0.7), ("超级好", 0.8), ("很开心", 0.7), ("愉快", 0.6),
    ("专业", 0.5), ("贴心", 0.6), ("耐心", 0.6), ("热情", 0.5),
    ("解决了", 0.6), ("帮到我了", 0.7), ("解决问题", 0.5),
]

# 负面情感词
_NEGATIVE_WORDS: List[Tuple[str, float]] = [
    ("非常不满", -0.9), ("很不满意", -0.8), ("不满意", -0.6),
    ("太差了", -0.8), ("很差", -0.6), ("差评", -0.7), ("垃圾", -0.7),
    ("骗人", -0.9), ("假货", -0.9), ("投诉", -0.8), ("维权", -0.7),
    ("退款", -0.5), ("退货", -0.5), ("坏了", -0.6), ("质量差", -0.7),
    ("不专业", -0.6), ("态度差", -0.7), ("爱理不理", -0.7),
    ("等了很久", -0.5), ("没有回复", -0.6), ("不解决", -0.6),
    ("不耐烦", -0.6), ("失望", -0.7), ("气死了", -0.8), ("傻", -0.8),
    ("废物", -0.9), ("烂", -0.6), ("坑", -0.7), ("黑心", -0.9),
]

# 程度副词
_INTENSIFIERS = {
    "非常": 1.5, "超级": 1.5, "太": 1.3, "很": 1.2,
    "有点": 0.6, "稍微": 0.5, "还算": 0.7,
}

# 否定词
_NEGATIONS = {"不", "没", "没有", "不是", "并不", "并没有"}


def analyze_message_sentiment(message: Message) -> SentimentPoint:
    """分析单条消息的情感分值"""
    text = message.content
    score, trigger_words = _compute_sentiment(text)
    label = _score_to_label(score)
    return SentimentPoint(
        message_id=message.message_id,
        role=message.role.value,
        score=round(score, 3),
        label=label,
        trigger_words=trigger_words,
    )


def analyze_session_sentiment(session: ChatSession) -> List[SentimentPoint]:
    """分析整条会话每条消息的情感"""
    points = []
    for msg in session.messages:
        if msg.is_recalled:
            continue
        points.append(analyze_message_sentiment(msg))
    return points


def avg_sentiment(points: List[SentimentPoint], role: str) -> float:
    """计算指定角色的情感均值"""
    role_points = [p.score for p in points if p.role == role]
    if not role_points:
        return 0.0
    return round(sum(role_points) / len(role_points), 3)


def _compute_sentiment(text: str) -> Tuple[float, List[str]]:
    score = 0.0
    triggers: List[str] = []
    negated = False

    # 检测否定词
    for neg in _NEGATIONS:
        if neg in text:
            negated = True
            break

    # 正面词
    for word, base_score in _POSITIVE_WORDS:
        if word in text:
            adjusted = _apply_intensifier(text, word, base_score)
            score += -adjusted if negated else adjusted
            triggers.append(word)

    # 负面词
    for word, base_score in _NEGATIVE_WORDS:
        if word in text:
            adjusted = _apply_intensifier(text, word, base_score)
            score += -adjusted if negated else adjusted
            triggers.append(word)

    # 截断到 [-1, 1]
    score = max(-1.0, min(1.0, score))
    return score, list(set(triggers))


def _apply_intensifier(text: str, word: str, base_score: float) -> float:
    idx = text.find(word)
    # 检查词前2字是否有程度副词
    prefix = text[max(0, idx - 4): idx]
    for adv, multiplier in _INTENSIFIERS.items():
        if adv in prefix:
            return base_score * multiplier
    return base_score


def _score_to_label(score: float) -> SentimentLabel:
    if score > 0.2:
        return SentimentLabel.POSITIVE
    if score < -0.2:
        return SentimentLabel.NEGATIVE
    return SentimentLabel.NEUTRAL
