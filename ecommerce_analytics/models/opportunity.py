"""商机数据模型"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional


class OpportunityLevel(str, Enum):
    HIGH = "high"       # 高价值商机 (评分 ≥ 0.75)
    MEDIUM = "medium"   # 中等商机   (评分 0.45–0.74)
    LOW = "low"         # 低潜力     (评分 < 0.45)


class IntentType(str, Enum):
    PURCHASE = "purchase"               # 明确购买意向
    PRICE_INQUIRY = "price_inquiry"     # 价格咨询
    PRODUCT_INQUIRY = "product_inquiry" # 商品咨询
    COMPARISON = "comparison"           # 比价/竞品比较
    CART_RECOVERY = "cart_recovery"     # 购物车恢复
    UPSELL = "upsell"                   # 追加销售机会
    REORDER = "reorder"                 # 复购信号
    COMPLAINT = "complaint"             # 投诉 (负向商机)
    BROWSING = "browsing"               # 浏览/无明确意向


@dataclass
class IntentSignal:
    intent_type: IntentType
    confidence: float           # 0.0–1.0
    matched_keywords: List[str] = field(default_factory=list)
    evidence_text: str = ""     # 触发该意图的原文片段


@dataclass
class Opportunity:
    opportunity_id: str
    session_id: str
    shop_id: str
    customer_id: str
    detected_at: datetime

    # 核心评分
    score: float                            # 综合商机评分 0.0–1.0
    level: OpportunityLevel

    # 意图信号列表 (按置信度降序)
    intent_signals: List[IntentSignal] = field(default_factory=list)

    # 提取信息
    interested_products: List[str] = field(default_factory=list)   # 感兴趣商品
    mentioned_price_range: Optional[str] = None                    # 价格区间
    competitor_mentions: List[str] = field(default_factory=list)   # 提及竞品
    hot_keywords: List[str] = field(default_factory=list)          # 热词

    # 评分分项
    score_breakdown: Dict[str, float] = field(default_factory=dict)

    # 跟进建议
    followup_suggestion: str = ""

    @property
    def primary_intent(self) -> Optional[IntentType]:
        if self.intent_signals:
            return self.intent_signals[0].intent_type
        return None
