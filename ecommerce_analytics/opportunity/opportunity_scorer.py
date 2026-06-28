"""商机评分引擎：综合各维度信号计算商机得分"""

from __future__ import annotations
import re
from typing import Dict, List

from ..config import OpportunityConfig
from ..models.chat import ChatSession, MessageRole
from ..models.opportunity import IntentSignal, IntentType, OpportunityLevel


_COMPETITOR_PATTERN = re.compile(
    r"(淘宝|天猫|京东|拼多多|苏宁|唯品会|得物|闲鱼|其他家|别家|竞品|对手)"
)

# 意图类型的商机基础价值
_INTENT_BASE_VALUE: Dict[IntentType, float] = {
    IntentType.PURCHASE:        1.00,
    IntentType.REORDER:         0.95,
    IntentType.CART_RECOVERY:   0.90,
    IntentType.UPSELL:          0.75,
    IntentType.PRICE_INQUIRY:   0.70,
    IntentType.COMPARISON:      0.65,
    IntentType.PRODUCT_INQUIRY: 0.55,
    IntentType.BROWSING:        0.20,
    IntentType.COMPLAINT:       0.15,
}


def score_opportunity(
    session: ChatSession,
    intent_signals: List[IntentSignal],
    config: OpportunityConfig,
) -> Dict[str, float]:
    """
    计算商机各分项得分，返回 {dimension: score(0~1)} 字典。

    核心公式：主意图基础价值 × 置信度 (70%) + 辅助信号 (30%)
    这样强购买意向单独就能推高总分，弱信号积累也可达 MEDIUM。
    """
    customer_text = session.full_text(role=MessageRole.CUSTOMER)

    purchase_score = _purchase_intent_score(intent_signals)
    product_score = _product_interest_score(intent_signals)
    price_score = _price_inquiry_score(intent_signals, customer_text, config)
    competitor_score = _competitor_score(customer_text)
    urgency_score = _urgency_score(customer_text, config)

    primary_intent_value = _primary_intent_value(intent_signals)

    # 辅助信号综合分
    auxiliary = (
        product_score      * 0.40
        + price_score      * 0.30
        + competitor_score * 0.20
        + urgency_score    * 0.10
    )

    total = primary_intent_value * 0.80 + auxiliary * 0.20
    total = round(min(total, 1.0), 4)

    return {
        "purchase_intent": round(purchase_score, 4),
        "product_interest": round(product_score, 4),
        "price_inquiry": round(price_score, 4),
        "competitor_mention": round(competitor_score, 4),
        "urgency": round(urgency_score, 4),
        "total": total,
    }


def determine_level(score: float, config: OpportunityConfig) -> OpportunityLevel:
    if score >= config.high_value_threshold:
        return OpportunityLevel.HIGH
    elif score >= config.medium_value_threshold:
        return OpportunityLevel.MEDIUM
    return OpportunityLevel.LOW


def build_followup_suggestion(
    level: OpportunityLevel,
    intent_signals: List[IntentSignal],
    score_breakdown: Dict[str, float],
) -> str:
    primary = intent_signals[0].intent_type if intent_signals else None

    if level == OpportunityLevel.HIGH:
        if primary == IntentType.PURCHASE:
            return "客户购买意图强烈，建议坐席立即主动推送优惠券或限时优惠，促进下单转化。"
        if primary == IntentType.CART_RECOVERY:
            return "客户有购物车遗留商品，建议发送购物车提醒并附上专属优惠码。"
        if primary == IntentType.REORDER:
            return "老客复购信号强，建议推送会员专属折扣，提升客户粘性。"
        return "高价值商机，建议坐席优先跟进，提供专属服务方案。"

    if level == OpportunityLevel.MEDIUM:
        if primary == IntentType.COMPARISON:
            return "客户正在比价，建议坐席主动介绍差异化优势，并提供价格保障承诺。"
        if primary == IntentType.PRICE_INQUIRY:
            return "客户价格敏感，建议推送当前可用优惠活动，降低成交阻力。"
        return "中等商机，建议发送产品亮点和用户评价，加深客户信任。"

    return "低潜力会话，暂无需主动跟进，可加入自动化触达序列。"


# ---------- 各维度计算 ----------

def _primary_intent_value(signals: List[IntentSignal]) -> float:
    """主意图商机价值 = 意图基础价值 × 置信度"""
    if not signals:
        return 0.0
    primary = signals[0]
    base = _INTENT_BASE_VALUE.get(primary.intent_type, 0.3)
    return round(base * primary.confidence, 4)


def _purchase_intent_score(signals: List[IntentSignal]) -> float:
    for sig in signals:
        if sig.intent_type == IntentType.PURCHASE:
            return sig.confidence
    for sig in signals:
        if sig.intent_type == IntentType.REORDER:
            return sig.confidence * 0.9
    for sig in signals:
        if sig.intent_type == IntentType.CART_RECOVERY:
            return sig.confidence * 0.8
    return 0.0


def _product_interest_score(signals: List[IntentSignal]) -> float:
    for sig in signals:
        if sig.intent_type == IntentType.PRODUCT_INQUIRY:
            return sig.confidence
    for sig in signals:
        if sig.intent_type == IntentType.UPSELL:
            return sig.confidence * 0.7
    return 0.0


def _price_inquiry_score(
    signals: List[IntentSignal], text: str, config: OpportunityConfig
) -> float:
    for sig in signals:
        if sig.intent_type == IntentType.PRICE_INQUIRY:
            return sig.confidence
    hits = sum(1 for kw in config.price_keywords if kw in text)
    return min(hits * 0.15, 0.60)


def _competitor_score(text: str) -> float:
    matches = _COMPETITOR_PATTERN.findall(text)
    if not matches:
        return 0.0
    return min(0.40 + len(set(matches)) * 0.15, 1.0)


def _urgency_score(text: str, config: OpportunityConfig) -> float:
    hits = sum(1 for kw in config.urgency_keywords if kw in text)
    return min(hits * 0.30, 1.0)
