"""意图分类器：识别用户购买意图和商机类型"""

from __future__ import annotations
import re
from typing import List, Tuple

from ..config import OpportunityConfig
from ..models.chat import ChatSession, MessageRole
from ..models.opportunity import IntentSignal, IntentType


# 意图识别规则库
_INTENT_RULES: List[Tuple[IntentType, List[str], float]] = [
    # (意图类型, 关键词列表, 基础置信度)
    (IntentType.PURCHASE, [
        "想买", "要买", "购买", "下单", "拍下", "付款", "支付", "加购",
        "立即购买", "怎么买", "能买吗", "可以买", "买一个", "买两个",
        "这款多少", "有货吗", "现货", "能发货", "什么时候发",
    ], 0.85),
    (IntentType.CART_RECOVERY, [
        "之前放到", "购物车", "收藏了", "想了很久", "一直在看", "犹豫",
        "还没下单", "忘记下单", "帮我留着",
    ], 0.75),
    (IntentType.REORDER, [
        "上次买过", "之前买过", "再买一次", "还要买", "复购", "再来一单",
        "上次的那个", "还是这款", "老顾客",
    ], 0.80),
    (IntentType.PRICE_INQUIRY, [
        "多少钱", "什么价格", "价格是", "报个价", "费用多少", "收费",
        "有优惠吗", "打折吗", "有券吗", "满减", "活动价", "促销",
        "最低多少", "能便宜吗", "可以优惠吗", "砍价", "让价",
    ], 0.70),
    (IntentType.COMPARISON, [
        "和别家", "其他店", "比较", "哪个好", "哪家便宜", "对比",
        "淘宝同款", "京东也有", "拼多多", "更便宜", "差多少",
        "你们和", "为什么比", "竞品", "同款",
    ], 0.65),
    (IntentType.PRODUCT_INQUIRY, [
        "这个怎么样", "质量如何", "好不好用", "有没有", "款式", "颜色",
        "尺寸", "规格", "参数", "材质", "适合", "能用于",
        "效果怎么样", "评价怎么样", "推荐吗",
    ], 0.55),
    (IntentType.UPSELL, [
        "还有什么", "配套", "搭配", "一起买", "套装", "全套",
        "再推荐", "还需要什么", "完整版", "升级版", "高级版",
    ], 0.60),
    (IntentType.COMPLAINT, [
        "投诉", "差评", "退款", "退货", "坏了", "质量差", "假货",
        "不满意", "骗人", "维权", "曝光", "举报", "找平台",
    ], 0.90),
]

_URGENCY_PATTERNS = re.compile(
    r"(急|马上|立刻|今天|明天|尽快|赶紧|快点|最快|当天|今晚|紧急|赶时间)"
)
_PRODUCT_PATTERN = re.compile(
    r"([A-Za-z0-9一-龥]{2,12}(?:手机|电脑|耳机|手表|相机|平板|充电|配件|衣服|鞋|包|护肤|化妆品|食品))"
)


def classify_intents(session: ChatSession, config: OpportunityConfig) -> List[IntentSignal]:
    """
    对整条会话做意图分类，返回所有命中的意图信号（按置信度降序）。
    只分析买家侧消息。
    """
    customer_text = session.full_text(role=MessageRole.CUSTOMER)
    if not customer_text:
        return []

    signals: List[IntentSignal] = []

    for intent_type, keywords, base_conf in _INTENT_RULES:
        matched = [kw for kw in keywords if kw in customer_text]
        if not matched:
            continue

        # 命中多个关键词置信度加权
        conf = min(base_conf + 0.05 * (len(matched) - 1), 0.98)

        # 紧迫性信号拉高置信度
        if intent_type == IntentType.PURCHASE and _URGENCY_PATTERNS.search(customer_text):
            conf = min(conf + 0.08, 0.99)

        evidence = _extract_evidence(customer_text, matched[0])
        signals.append(IntentSignal(
            intent_type=intent_type,
            confidence=round(conf, 3),
            matched_keywords=matched,
            evidence_text=evidence,
        ))

    signals.sort(key=lambda s: s.confidence, reverse=True)
    return signals


def extract_product_mentions(session: ChatSession) -> List[str]:
    """从会话中提取提及的商品名"""
    text = session.full_text()
    found = _PRODUCT_PATTERN.findall(text)
    return list(dict.fromkeys(found))  # 去重保序


def _extract_evidence(text: str, keyword: str, window: int = 20) -> str:
    """截取关键词前后文片段作为证据"""
    idx = text.find(keyword)
    if idx == -1:
        return ""
    start = max(0, idx - window)
    end = min(len(text), idx + len(keyword) + window)
    snippet = text[start:end]
    return f"...{snippet}..."
