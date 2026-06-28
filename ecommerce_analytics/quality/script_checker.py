"""话术检查器：话术覆盖率、关键节点话术合规"""

from __future__ import annotations
from typing import Dict, List, Tuple

from ..config import QualityConfig
from ..models.chat import ChatSession, MessageRole


# 场景化必须话术规则
# 格式: (触发词-买家侧, 期望坐席话术, 场景名, 权重)
_SCENARIO_SCRIPTS: List[Tuple[List[str], List[str], str, float]] = [
    (
        ["退款", "退货", "申请退"],
        ["已为您发起", "退款申请", "处理退款", "48小时", "工作日"],
        "退款处理",
        0.20,
    ),
    (
        ["快递", "物流", "发货", "什么时候到"],
        ["快递单号", "查询物流", "已发货", "预计", "天到达"],
        "物流查询",
        0.15,
    ),
    (
        ["投诉", "举报", "找平台"],
        ["非常抱歉", "深表歉意", "为您解决", "负责到底", "立即处理"],
        "投诉处理",
        0.25,
    ),
    (
        ["换货", "以旧换新"],
        ["换货流程", "寄回", "收到后", "安排发出", "邮费"],
        "换货流程",
        0.15,
    ),
    (
        ["优惠", "折扣", "券", "活动"],
        ["优惠券", "活动", "折扣", "为您申请", "专属"],
        "优惠活动",
        0.10,
    ),
    (
        ["等等", "稍等", "问一下"],
        ["稍等", "马上", "请稍候", "为您查询", "稍微等"],
        "等待安抚",
        0.15,
    ),
]


def check_scripts(session: ChatSession, config: QualityConfig) -> Dict[str, object]:
    """
    话术检查：
    1. 必要开场/结束语覆盖
    2. 场景化话术触发率
    返回 {hit_rate, scenario_results, score(0-25)}
    """
    customer_text = session.full_text(role=MessageRole.CUSTOMER)
    agent_text = session.full_text(
        role=MessageRole.AGENT
    ) + " " + session.full_text(role=MessageRole.BOT if hasattr(MessageRole, "BOT") else MessageRole.AGENT)

    scenario_results: List[Dict] = []
    weighted_score = 0.0
    total_weight = 0.0

    for trigger_words, expected_scripts, scenario_name, weight in _SCENARIO_SCRIPTS:
        # 判断该场景是否被触发（买家侧有触发词）
        triggered = any(w in customer_text for w in trigger_words)
        if not triggered:
            continue

        total_weight += weight
        # 判断坐席是否命中期望话术
        hit_count = sum(1 for s in expected_scripts if s in agent_text)
        hit_rate = hit_count / len(expected_scripts)
        weighted_score += weight * hit_rate

        scenario_results.append({
            "scenario": scenario_name,
            "triggered": True,
            "hit_rate": round(hit_rate, 2),
            "hit_keywords": [s for s in expected_scripts if s in agent_text],
            "missing_keywords": [s for s in expected_scripts if s not in agent_text],
        })

    # 基础话术分（开场 + 结束）
    has_greeting = _check_greeting(session, config)
    has_closing = _check_closing(session, config)
    base_score = (10.0 if has_greeting else 5.0) + (5.0 if has_closing else 2.0)

    # 场景话术分 (满10分)
    scenario_score = (weighted_score / total_weight * 10.0) if total_weight > 0 else 10.0

    total_script_score = round(min(base_score + scenario_score, 25.0), 2)

    overall_hit_rate = (weighted_score / total_weight) if total_weight > 0 else 1.0

    return {
        "script_score": total_script_score,
        "overall_hit_rate": round(overall_hit_rate, 3),
        "has_greeting": has_greeting,
        "has_closing": has_closing,
        "scenario_results": scenario_results,
    }


def _check_greeting(session: ChatSession, config: QualityConfig) -> bool:
    agent_msgs = session.agent_messages
    if not agent_msgs:
        return False
    first = agent_msgs[0].content
    return any(g in first for g in config.required_greetings)


def _check_closing(session: ChatSession, config: QualityConfig) -> bool:
    agent_msgs = session.agent_messages
    if not agent_msgs:
        return False
    last = agent_msgs[-1].content
    return any(c in last for c in config.required_closings)
