"""质检数据模型"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional


class SentimentLabel(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


class ViolationType(str, Enum):
    FORBIDDEN_WORD = "forbidden_word"           # 违禁词
    MISSING_GREETING = "missing_greeting"       # 缺少开场白
    MISSING_CLOSING = "missing_closing"         # 缺少结束语
    RESPONSE_TIMEOUT = "response_timeout"       # 响应超时
    IMPOLITE_TONE = "impolite_tone"             # 语气不礼貌
    UNRESOLVED_ISSUE = "unresolved_issue"       # 问题未解决
    WRONG_INFORMATION = "wrong_information"     # 信息有误 (需人工标注)


@dataclass
class Violation:
    violation_type: ViolationType
    description: str
    evidence: str           # 原文证据
    message_id: str         # 出现在哪条消息
    severity: str           # "critical" | "major" | "minor"
    deduct_score: float     # 扣分


@dataclass
class SentimentPoint:
    """单条消息的情感分析结果"""
    message_id: str
    role: str
    score: float            # -1.0 (极度负面) ~ +1.0 (极度正面)
    label: SentimentLabel
    trigger_words: List[str] = field(default_factory=list)


@dataclass
class ResponseMetrics:
    first_response_seconds: Optional[float]     # 首次响应时长
    avg_response_seconds: Optional[float]       # 平均响应时长
    max_response_seconds: Optional[float]       # 最长单次响应时长
    timeout_count: int                          # 超时次数 (>SLA)
    first_response_pass: bool                   # 首响达标
    avg_response_pass: bool                     # 均响达标


@dataclass
class QualityScore:
    compliance_score: float     # 合规得分 (满30)
    script_score: float         # 话术得分 (满25)
    response_score: float       # 响应时效得分 (满20)
    sentiment_score: float      # 客户情感得分 (满15)
    resolution_score: float     # 解决率得分 (满10)
    total_score: float          # 总分 (满100)

    @property
    def grade(self) -> str:
        if self.total_score >= 90:
            return "A"
        elif self.total_score >= 75:
            return "B"
        elif self.total_score >= 60:
            return "C"
        else:
            return "D"


@dataclass
class QualityReport:
    report_id: str
    session_id: str
    shop_id: str
    agent_id: Optional[str]
    inspected_at: datetime

    score: QualityScore
    violations: List[Violation] = field(default_factory=list)
    sentiment_points: List[SentimentPoint] = field(default_factory=list)
    response_metrics: Optional[ResponseMetrics] = None

    # 摘要
    customer_sentiment_avg: float = 0.0     # 客户情感均值
    agent_sentiment_avg: float = 0.0        # 坐席情感均值
    is_resolved: bool = False               # 问题是否解决
    resolution_type: Optional[str] = None   # 解决方式

    # 改进建议
    improvement_suggestions: List[str] = field(default_factory=list)

    @property
    def has_critical_violation(self) -> bool:
        return any(v.severity == "critical" for v in self.violations)
