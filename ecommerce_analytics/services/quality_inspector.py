"""
质检分析引擎

评分维度（满分 100）：
  - 首响时长      20分  first_response_score
  - 平均响应时长  15分  response_time_score
  - 问题解决率    25分  resolution_score
  - 服务态度      20分  attitude_score
  - 话术合规      10分  compliance_score
  - 情感关怀      10分  empathy_score
"""
import re
from typing import List, Tuple
from dataclasses import dataclass, field

# ── 违规话术 ──────────────────────────────────────────────────────────────────

VIOLATION_PATTERNS = {
    "offensive_language": {
        "patterns": ["傻", "蠢", "烦死了", "你自己", "关我什么事", "我不管"],
        "deduct": 20,
        "desc": "使用不当用语",
    },
    "no_greeting": {
        "check": "first_agent_no_greet",
        "deduct": 5,
        "desc": "未使用欢迎语",
    },
    "long_silence": {
        "check": "first_response_too_long",
        "deduct": 10,
        "desc": "首响超过 60 秒",
    },
    "no_closing": {
        "check": "no_closing_remark",
        "deduct": 5,
        "desc": "未使用结束语",
    },
    "promise_not_fulfilled": {
        "patterns": ["我帮你查一下", "稍等一下", "马上给你"],
        "check": "unfulfilled_promise",
        "deduct": 8,
        "desc": "承诺未落实",
    },
}

GREETING_PATTERNS = ["您好", "你好", "欢迎", "亲", "感谢"]
CLOSING_PATTERNS = ["感谢您", "再见", "祝您", "有问题随时", "很高兴为您"]
EMPATHY_PATTERNS = [
    "非常抱歉", "理解您", "感同身受", "确实", "给您带来不便",
    "我完全理解", "您说得对", "辛苦了", "不好意思",
]
RESOLUTION_PATTERNS = [
    "已经为您", "已处理", "问题解决", "帮您", "操作成功",
    "退款已", "订单已", "已申请", "问题已",
]
NEGATIVE_RESOLUTION = ["无法", "不能", "没办法", "不支持", "无能为力"]


@dataclass
class QualityScore:
    total_score: float = 0.0
    first_response_score: float = 20.0
    response_time_score: float = 15.0
    resolution_score: float = 25.0
    attitude_score: float = 20.0
    compliance_score: float = 10.0
    empathy_score: float = 10.0
    first_response_s: float = 0.0
    avg_response_s: float = 0.0
    message_count: int = 0
    violations: List[str] = field(default_factory=list)
    highlights: List[str] = field(default_factory=list)
    grade: str = "A"

    def compute_total(self):
        self.total_score = round(
            self.first_response_score
            + self.response_time_score
            + self.resolution_score
            + self.attitude_score
            + self.compliance_score
            + self.empathy_score,
            1,
        )
        if self.total_score >= 90:
            self.grade = "A"
        elif self.total_score >= 75:
            self.grade = "B"
        elif self.total_score >= 60:
            self.grade = "C"
        else:
            self.grade = "D"


def _agent_messages(messages: List[dict]) -> List[dict]:
    return [m for m in messages if m["role"] == "agent"]


def _customer_messages(messages: List[dict]) -> List[dict]:
    return [m for m in messages if m["role"] == "customer"]


def _contains_any(text: str, patterns: List[str]) -> bool:
    text_lower = text.lower()
    return any(p in text_lower for p in patterns)


def inspect_quality(messages: List[dict]) -> QualityScore:
    """
    对会话消息列表进行质检评分。
    messages 格式: [{"role": str, "content": str, "sent_at": str, "response_time_s": float|None}]
    """
    score = QualityScore()
    score.message_count = len(messages)

    agent_msgs = _agent_messages(messages)
    customer_msgs = _customer_messages(messages)

    if not agent_msgs:
        score.total_score = 0.0
        score.grade = "D"
        score.violations.append("无客服消息记录")
        return score

    full_agent_text = " ".join(m["content"] for m in agent_msgs)

    # ── 1. 首响时长（满分 20）─────────────────────────────────────────────────
    first_response_s = None
    for m in messages:
        if m["role"] == "agent" and m.get("response_time_s") is not None:
            first_response_s = float(m["response_time_s"])
            break

    score.first_response_s = first_response_s or 0.0
    if first_response_s is None:
        score.first_response_score = 10.0
    elif first_response_s <= 10:
        score.first_response_score = 20.0
        score.highlights.append("首响极速（≤10s）")
    elif first_response_s <= 30:
        score.first_response_score = 17.0
    elif first_response_s <= 60:
        score.first_response_score = 13.0
    elif first_response_s <= 120:
        score.first_response_score = 8.0
        score.violations.append(VIOLATION_PATTERNS["long_silence"]["desc"])
    else:
        score.first_response_score = 3.0
        score.violations.append(VIOLATION_PATTERNS["long_silence"]["desc"])

    # ── 2. 平均响应时长（满分 15）────────────────────────────────────────────
    response_times = [
        float(m["response_time_s"])
        for m in agent_msgs
        if m.get("response_time_s") is not None
    ]
    avg_rt = sum(response_times) / len(response_times) if response_times else 0.0
    score.avg_response_s = round(avg_rt, 1)

    if avg_rt == 0:
        score.response_time_score = 10.0
    elif avg_rt <= 15:
        score.response_time_score = 15.0
    elif avg_rt <= 45:
        score.response_time_score = 12.0
    elif avg_rt <= 90:
        score.response_time_score = 8.0
    else:
        score.response_time_score = 4.0

    # ── 3. 问题解决率（满分 25）──────────────────────────────────────────────
    has_resolution = _contains_any(full_agent_text, RESOLUTION_PATTERNS)
    has_negative = _contains_any(full_agent_text, NEGATIVE_RESOLUTION)
    customer_complaint = len(customer_msgs) >= 5 and _contains_any(
        " ".join(m["content"] for m in customer_msgs),
        ["还没解决", "还是不行", "问题还在", "依然"],
    )

    if has_resolution and not customer_complaint:
        score.resolution_score = 25.0
        score.highlights.append("问题已妥善解决")
    elif has_resolution and customer_complaint:
        score.resolution_score = 15.0
    elif has_negative:
        score.resolution_score = 10.0
    else:
        score.resolution_score = 18.0

    # ── 4. 服务态度（满分 20）────────────────────────────────────────────────
    attitude_score = 20.0
    has_greeting = _contains_any(agent_msgs[0]["content"], GREETING_PATTERNS)
    last_agent_content = agent_msgs[-1]["content"]
    has_closing = _contains_any(last_agent_content, CLOSING_PATTERNS)

    if not has_greeting:
        attitude_score -= VIOLATION_PATTERNS["no_greeting"]["deduct"]
        score.violations.append(VIOLATION_PATTERNS["no_greeting"]["desc"])

    if not has_closing:
        attitude_score -= VIOLATION_PATTERNS["no_closing"]["deduct"]
        score.violations.append(VIOLATION_PATTERNS["no_closing"]["desc"])

    for pat_cfg in [VIOLATION_PATTERNS["offensive_language"]]:
        if "patterns" in pat_cfg and _contains_any(full_agent_text, pat_cfg["patterns"]):
            attitude_score -= pat_cfg["deduct"]
            score.violations.append(pat_cfg["desc"])

    score.attitude_score = max(attitude_score, 0.0)
    if has_greeting and has_closing:
        score.highlights.append("开场/结束语规范")

    # ── 5. 话术合规（满分 10）────────────────────────────────────────────────
    compliance_score = 10.0
    promised_words = ["我帮你查一下", "稍等一下", "马上给你"]
    unfulfilled = []
    for promise in promised_words:
        if promise in full_agent_text:
            # 判断后续是否有跟进
            idx = next(
                (i for i, m in enumerate(agent_msgs) if promise in m["content"]), None
            )
            if idx is not None and idx == len(agent_msgs) - 1:
                unfulfilled.append(promise)

    if unfulfilled:
        compliance_score -= 5.0
        score.violations.append(f"承诺未跟进: {', '.join(unfulfilled)}")

    score.compliance_score = max(compliance_score, 0.0)

    # ── 6. 情感关怀（满分 10）────────────────────────────────────────────────
    empathy_count = sum(
        1 for p in EMPATHY_PATTERNS if p in full_agent_text
    )
    if empathy_count >= 3:
        score.empathy_score = 10.0
        score.highlights.append("情感关怀表达充分")
    elif empathy_count == 2:
        score.empathy_score = 8.0
    elif empathy_count == 1:
        score.empathy_score = 5.0
    else:
        score.empathy_score = 2.0

    score.compute_total()
    return score
