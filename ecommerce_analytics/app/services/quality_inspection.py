"""
质检分析引擎

对会话进行多维度打分，检测违规，分析情感走势，
输出标准化 QA 报告。
"""
from __future__ import annotations
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Tuple

from app.models.analysis import (
    QAReport,
    QAViolation,
    ResponseTimeStats,
    ScriptAdherence,
    SentimentLabel,
    SentimentTimeline,
    ViolationType,
)
from app.models.conversation import Conversation, Message, SenderRole


# ── 违禁词库 ─────────────────────────────────────────────────────────────────

_FORBIDDEN_WORDS: List[Tuple[str, str, float]] = [
    # (pattern, description, deduction)
    (r"傻[逼屄]|sb|脑残|白痴|智障", "侮辱性语言", 20.0),
    (r"你懂不懂|这都不知道|这么简单", "蔑视客户表达", 10.0),
    (r"不管|不关我事|我没办法|爱找谁找谁", "推诿塞责", 15.0),
    (r"(?:绝对|保证|100%|一定)(?:不会|没问题|没有问题)", "夸大承诺", 12.0),
    (r"举报|投诉我|随便你|你去告吧", "激化矛盾", 18.0),
    (r"(?:赔|退).{0,5}(?:不了|不可能|没有)", "拒绝正当诉求", 15.0),
]

_PRIVACY_PATTERNS = [
    r"\d{11}",                          # 手机号
    r"\d{6}[\-\s]?\d{2,}[\-\s]?\d+",  # 身份证片段
    r"密码.{0,5}\d{4,}",               # 密码相关
]

_PROMISE_PATTERNS = [
    r"保证.{0,10}(到货|发货|退款|赔偿)",
    r"肯定.{0,10}(解决|处理|给你)",
    r"(\d+)[天日].{0,5}(必到|必达|到账)",
]

# ── 话术模板 ─────────────────────────────────────────────────────────────────

_GREETING_PATTERNS = [r"您好|亲|你好|欢迎|感谢.*光临|在的.*请问"]
_CLOSING_PATTERNS = [r"祝.*愉快|感谢.*惠顾|如有.*随时|满意.*点亮|五星好评|期待.*再次"]
_IDENTITY_PATTERNS = [r"我是.*客服|您好.*号客服|号为.*为您服务"]
_EMPATHY_PATTERNS = [r"非常抱歉|很遗憾|理解您|给您带来.*不便|感同身受|您说得对"]
_SOLUTION_PATTERNS = [r"为您.{0,8}(处理|安排|解决|申请|操作)|已经.{0,8}(处理|解决|为您)"]

# ── 情感词典（简化） ─────────────────────────────────────────────────────────

_POSITIVE_WORDS = [
    "满意", "感谢", "太好了", "完美", "nice", "赞", "好的", "谢谢", "棒", "很快",
    "顺利", "喜欢", "放心", "期待", "愉快",
]
_NEGATIVE_WORDS = [
    "差评", "投诉", "不满", "退款", "骗子", "假货", "太差", "失望", "不行", "问题",
    "坑", "垃圾", "欺骗", "气死", "烦", "难受", "哭", "怒", "愤怒", "太慢",
]
_VERY_NEGATIVE_WORDS = [
    "恶意", "诈骗", "报警", "曝光", "起诉", "律师", "黑心", "滚", "操", "他妈",
]


def _match_any(text: str, patterns: List[str]) -> bool:
    return any(re.search(p, text) for p in patterns)


def _sentiment(text: str) -> SentimentLabel:
    if any(w in text for w in _VERY_NEGATIVE_WORDS):
        return SentimentLabel.VERY_NEGATIVE
    neg_hits = sum(1 for w in _NEGATIVE_WORDS if w in text)
    pos_hits = sum(1 for w in _POSITIVE_WORDS if w in text)
    if neg_hits > pos_hits + 1:
        return SentimentLabel.NEGATIVE
    if pos_hits > neg_hits:
        return SentimentLabel.POSITIVE
    return SentimentLabel.NEUTRAL


# ── QA 评分维度权重 ──────────────────────────────────────────────────────────

_DIMENSION_WEIGHTS: Dict[str, float] = {
    "response_timeliness": 0.20,    # 响应及时性
    "script_adherence":    0.20,    # 话术规范性
    "problem_resolution":  0.25,    # 问题解决能力
    "service_attitude":    0.20,    # 服务态度（情感）
    "compliance":          0.15,    # 合规性（违规扣分）
}


# ── 核心引擎 ─────────────────────────────────────────────────────────────────

class QualityInspectionEngine:

    def __init__(self, response_timeout_seconds: int = 60):
        self.response_timeout = response_timeout_seconds

    def inspect(self, conversation: Conversation) -> QAReport:
        violations = self._detect_violations(conversation)
        script = self._check_script_adherence(conversation)
        rt_stats = self._calc_response_time(conversation)
        sentiment = self._analyze_sentiment(conversation)
        resolution = self._check_resolution(conversation)

        dim_scores = self._compute_dimension_scores(
            violations, script, rt_stats, sentiment, resolution
        )
        total = round(
            sum(dim_scores[k] * _DIMENSION_WEIGHTS[k] for k in _DIMENSION_WEIGHTS), 1
        )

        satisfaction = None
        if total >= 85:
            satisfaction = "high"
        elif total >= 65:
            satisfaction = "medium"
        else:
            satisfaction = "low"

        return QAReport(
            report_id=str(uuid.uuid4()),
            conversation_id=conversation.conversation_id,
            agent_id=conversation.agent_id,
            agent_name=conversation.agent_name,
            inspected_at=datetime.utcnow(),
            total_score=total,
            dimension_scores=dim_scores,
            violations=violations,
            script_adherence=script,
            response_time_stats=rt_stats,
            sentiment_timeline=sentiment,
            resolution_achieved=resolution,
            customer_satisfaction_inferred=satisfaction,
        )

    # ── 违规检测 ─────────────────────────────────────────────────────────────

    def _detect_violations(self, conversation: Conversation) -> List[QAViolation]:
        violations: List[QAViolation] = []

        for msg in conversation.messages:
            text = msg.content

            # 违禁词
            for pattern, desc, deduction in _FORBIDDEN_WORDS:
                if re.search(pattern, text, re.IGNORECASE):
                    role_label = "客服" if msg.sender_role == SenderRole.AGENT else "客户"
                    violations.append(
                        QAViolation(
                            violation_id=str(uuid.uuid4()),
                            type=ViolationType.FORBIDDEN_WORD,
                            severity="critical" if deduction >= 15 else "major",
                            message_id=msg.message_id,
                            evidence_text=text[:100],
                            description=f"[{role_label}] {desc}",
                            deduction_points=deduction,
                        )
                    )

            # 隐私泄露（仅客服发送的消息）
            if msg.sender_role == SenderRole.AGENT:
                for p in _PRIVACY_PATTERNS:
                    if re.search(p, text):
                        violations.append(
                            QAViolation(
                                violation_id=str(uuid.uuid4()),
                                type=ViolationType.PRIVACY_LEAK,
                                severity="critical",
                                message_id=msg.message_id,
                                evidence_text="[已脱敏]",
                                description="客服消息中含敏感信息，存在隐私泄露风险",
                                deduction_points=25.0,
                            )
                        )
                        break

                # 随意承诺
                for p in _PROMISE_PATTERNS:
                    if re.search(p, text):
                        violations.append(
                            QAViolation(
                                violation_id=str(uuid.uuid4()),
                                type=ViolationType.PROMISE_VIOLATION,
                                severity="major",
                                message_id=msg.message_id,
                                evidence_text=text[:100],
                                description="客服做出不在权限内的承诺",
                                deduction_points=10.0,
                            )
                        )
                        break

        # 响应超时违规
        rt = self._calc_response_time(conversation)
        if rt.timeout_count > 0:
            violations.append(
                QAViolation(
                    violation_id=str(uuid.uuid4()),
                    type=ViolationType.SLOW_RESPONSE,
                    severity="minor" if rt.timeout_count == 1 else "major",
                    message_id="",
                    evidence_text=f"超时{rt.timeout_count}次，最长等待{rt.max_reply_seconds:.0f}秒",
                    description=f"响应时间超过{self.response_timeout}秒阈值",
                    deduction_points=rt.timeout_count * 3.0,
                )
            )

        return violations

    # ── 话术检查 ─────────────────────────────────────────────────────────────

    def _check_script_adherence(self, conversation: Conversation) -> ScriptAdherence:
        agent_texts = [m.content for m in conversation.agent_messages]
        full_agent = " ".join(agent_texts)

        greeting = _match_any(
            agent_texts[0] if agent_texts else "", _GREETING_PATTERNS
        )
        closing = _match_any(
            agent_texts[-1] if agent_texts else "", _CLOSING_PATTERNS
        )
        identity = _match_any(full_agent, _IDENTITY_PATTERNS)
        empathy = _match_any(full_agent, _EMPATHY_PATTERNS)
        solution = _match_any(full_agent, _SOLUTION_PATTERNS)

        score = sum([greeting, closing, identity, empathy, solution]) / 5 * 100

        return ScriptAdherence(
            greeting_correct=greeting,
            identity_disclosed=identity,
            closing_correct=closing,
            empathy_expressed=empathy,
            solution_offered=solution,
            adherence_score=round(score, 1),
        )

    # ── 响应时间统计 ─────────────────────────────────────────────────────────

    def _calc_response_time(self, conversation: Conversation) -> ResponseTimeStats:
        intervals: List[float] = []
        last_customer_time = None
        timeout_count = 0

        for msg in conversation.messages:
            if msg.sender_role == SenderRole.CUSTOMER:
                last_customer_time = msg.timestamp
            elif msg.sender_role == SenderRole.AGENT and last_customer_time:
                delta = (msg.timestamp - last_customer_time).total_seconds()
                if delta >= 0:
                    intervals.append(delta)
                    if delta > self.response_timeout:
                        timeout_count += 1
                last_customer_time = None

        first_reply = conversation.first_agent_reply_seconds()
        avg = sum(intervals) / len(intervals) if intervals else 0.0
        max_rt = max(intervals) if intervals else 0.0

        return ResponseTimeStats(
            first_reply_seconds=first_reply,
            avg_reply_seconds=round(avg, 1),
            max_reply_seconds=round(max_rt, 1),
            timeout_count=timeout_count,
            timeout_threshold_seconds=self.response_timeout,
        )

    # ── 情感分析 ──────────────────────────────────────────────────────────────

    def _analyze_sentiment(self, conversation: Conversation) -> SentimentTimeline:
        customer_text = " ".join(m.content for m in conversation.customer_messages)
        agent_text = " ".join(m.content for m in conversation.agent_messages)

        customer_sentiment = _sentiment(customer_text)
        agent_sentiment = _sentiment(agent_text)

        # 简单升级判断：前半程正面/中性，后半程出现负面
        mid = len(conversation.messages) // 2
        later_msgs = conversation.messages[mid:]
        later_customer = " ".join(
            m.content for m in later_msgs if m.sender_role == SenderRole.CUSTOMER
        )
        escalation = _sentiment(later_customer) in (
            SentimentLabel.NEGATIVE, SentimentLabel.VERY_NEGATIVE
        ) and customer_sentiment not in (
            SentimentLabel.NEGATIVE, SentimentLabel.VERY_NEGATIVE
        )

        return SentimentTimeline(
            customer_overall=customer_sentiment,
            agent_overall=agent_sentiment,
            escalation_detected=escalation,
        )

    # ── 问题解决 ──────────────────────────────────────────────────────────────

    def _check_resolution(self, conversation: Conversation) -> bool:
        positive_closing = [
            "好的", "谢谢", "解决了", "没问题了", "满意", "好", "行", "可以", "成功", "收到"
        ]
        if not conversation.customer_messages:
            return False
        last_customer = conversation.customer_messages[-1].content
        return any(w in last_customer for w in positive_closing)

    # ── 维度打分 ──────────────────────────────────────────────────────────────

    def _compute_dimension_scores(
        self,
        violations: List[QAViolation],
        script: ScriptAdherence,
        rt: ResponseTimeStats,
        sentiment: SentimentTimeline,
        resolution: bool,
    ) -> Dict[str, float]:
        # 响应及时性
        if rt.avg_reply_seconds <= 15:
            timeliness = 100.0
        elif rt.avg_reply_seconds <= 30:
            timeliness = 90.0
        elif rt.avg_reply_seconds <= 60:
            timeliness = 75.0
        elif rt.avg_reply_seconds <= 120:
            timeliness = 55.0
        else:
            timeliness = 30.0
        timeliness -= rt.timeout_count * 5

        # 服务态度（基于情感）
        attitude_map = {
            SentimentLabel.POSITIVE: 95.0,
            SentimentLabel.NEUTRAL: 80.0,
            SentimentLabel.NEGATIVE: 55.0,
            SentimentLabel.VERY_NEGATIVE: 20.0,
        }
        attitude = attitude_map.get(sentiment.agent_overall, 80.0)
        if sentiment.escalation_detected:
            attitude -= 10

        # 合规性
        total_deduction = sum(v.deduction_points for v in violations)
        compliance = max(100.0 - total_deduction, 0.0)

        return {
            "response_timeliness": round(max(timeliness, 0), 1),
            "script_adherence": script.adherence_score,
            "problem_resolution": 100.0 if resolution else 50.0,
            "service_attitude": round(max(attitude, 0), 1),
            "compliance": round(compliance, 1),
        }
