"""
商机挖掘引擎

检测维度：
  - purchase_intent    购买意向
  - upsell             向上销售
  - cross_sell         交叉销售
  - churn_risk         流失风险（负向商机）
  - reactivation       沉睡用户激活
  - referral           转介绍机会
"""
import re
from typing import List, Tuple
from dataclasses import dataclass, field

# ── 信号词典 ──────────────────────────────────────────────────────────────────

SIGNAL_RULES = {
    "purchase_intent": {
        "keywords": [
            "想买", "打算买", "准备入手", "考虑购买", "下单", "想要", "打算要",
            "多少钱", "价格", "优惠", "促销", "折扣", "活动价", "最新款",
            "哪款好", "推荐", "对比", "区别", "什么配置", "性能怎么样",
            "支持分期", "可以贷款", "首付", "月供",
        ],
        "weight": 1.0,
    },
    "upsell": {
        "keywords": [
            "更好的", "高端的", "旗舰", "顶配", "全配", "加钱", "升级",
            "pro版", "plus版", "max版", "高配", "内存大", "存储大",
            "还有没有更好", "预算可以多一点",
        ],
        "weight": 0.9,
    },
    "cross_sell": {
        "keywords": [
            "配件", "手机壳", "保护膜", "耳机", "充电器", "充电宝", "支架",
            "还有什么", "一起买", "套餐", "组合", "顺便", "还需要",
        ],
        "weight": 0.8,
    },
    "churn_risk": {
        "keywords": [
            "退款", "退货", "不想要了", "取消订单", "换一家", "去别家",
            "差评", "投诉", "质量问题", "坏了", "出问题", "不满意",
            "后悔", "骗人", "假货", "卖家", "太贵了", "不值",
        ],
        "weight": 0.85,
    },
    "reactivation": {
        "keywords": [
            "上次", "之前买过", "以前", "再买一个", "家人要用", "给朋友",
            "老客户", "回购", "继续用", "再来一台",
        ],
        "weight": 0.75,
    },
    "referral": {
        "keywords": [
            "朋友也想买", "帮朋友问", "家人", "同事推荐来的", "一起买",
            "帮我带一个", "团购", "拼单",
        ],
        "weight": 0.7,
    },
}

PRODUCT_KEYWORDS = [
    "手机", "平板", "iphone", "华为", "小米", "oppo", "vivo", "三星",
    "荣耀", "一加", "魅族", "realme", "红米", "nova", "mate", "p60",
    "find", "reno", "galaxy", "pixel", "ipad", "mac", "笔记本",
    "耳机", "watch", "手表", "充电器", "配件",
]


@dataclass
class OpportunitySignal:
    opportunity_type: str
    matched_keywords: List[str] = field(default_factory=list)
    raw_score: float = 0.0
    product_hints: List[str] = field(default_factory=list)


def _normalize(text: str) -> str:
    return text.lower()


def _extract_product_hints(messages: List[dict]) -> List[str]:
    hints = set()
    full_text = " ".join(m["content"] for m in messages if m["role"] == "customer")
    for kw in PRODUCT_KEYWORDS:
        if kw in _normalize(full_text):
            hints.add(kw)
    return list(hints)


def mine_opportunities(messages: List[dict]) -> List[OpportunitySignal]:
    """
    分析会话消息列表，返回检测到的所有商机信号。
    messages 格式: [{"role": "customer"|"agent", "content": "..."}]
    """
    customer_text = " ".join(
        _normalize(m["content"]) for m in messages if m["role"] == "customer"
    )
    product_hints = _extract_product_hints(messages)
    results: List[OpportunitySignal] = []

    for opp_type, cfg in SIGNAL_RULES.items():
        matched = [kw for kw in cfg["keywords"] if kw in customer_text]
        if not matched:
            continue
        # 命中词越多置信度越高，上限 1.0
        hit_ratio = min(len(matched) / max(len(cfg["keywords"]) * 0.3, 1), 1.0)
        raw_score = round(cfg["weight"] * (0.5 + 0.5 * hit_ratio), 3)
        results.append(OpportunitySignal(
            opportunity_type=opp_type,
            matched_keywords=matched,
            raw_score=raw_score,
            product_hints=product_hints,
        ))

    return sorted(results, key=lambda x: x.raw_score, reverse=True)


def priority_from_score(score: float) -> str:
    if score >= 0.75:
        return "high"
    if score >= 0.5:
        return "medium"
    return "low"
