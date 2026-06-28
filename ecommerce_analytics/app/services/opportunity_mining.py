"""
商机挖掘引擎

分析会话内容，识别购买意向信号、客户画像、竞品提及，
输出带优先级的商机记录和跟进建议。
"""
from __future__ import annotations
import re
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from app.models.analysis import (
    CustomerProfile,
    IntentCategory,
    IntentSignal,
    OpportunityPriority,
    OpportunityRecord,
)
from app.models.conversation import Conversation, SenderRole


# ── 规则库 ──────────────────────────────────────────────────────────────────

_INTENT_RULES: List[Tuple[IntentCategory, List[str], str, float]] = [
    (
        IntentCategory.PURCHASE_INTENT,
        ["我要买", "下单", "怎么付款", "能发货吗", "今天能拍吗", "加购", "立刻买", "马上买", "决定了"],
        "建议立即推送优惠券或限时活动，促成转化",
        0.90,
    ),
    (
        IntentCategory.PRICE_INQUIRY,
        ["多少钱", "价格", "优惠", "打折", "便宜点", "能降价吗", "有没有券", "满减", "最低多少"],
        "客户对价格敏感，可推送专属优惠或比价说明",
        0.75,
    ),
    (
        IntentCategory.PRODUCT_CONSULT,
        ["这个好用吗", "质量怎么样", "尺寸", "参数", "规格", "适合", "怎么选", "区别是什么", "有没有合适", "推荐一下", "帮我推荐"],
        "客户处于决策前期，推送产品详情页/对比图/好评截图",
        0.65,
    ),
    (
        IntentCategory.COMPETITOR_MENTION,
        ["拼多多", "京东", "淘宝", "天猫", "亚马逊", "同款", "其他家", "别家", "对比"],
        "客户在比较平台，强调本店优势：品质/售后/物流",
        0.80,
    ),
    (
        IntentCategory.REPURCHASE,
        ["上次买过", "之前买的", "还要再买", "老客", "回购", "再来一个"],
        "老客复购，推送会员专属福利或搭配推荐",
        0.85,
    ),
    (
        IntentCategory.UPSELL_OPPORTUNITY,
        ["还有什么", "配套", "一起买", "送什么礼物", "朋友也想要", "再推荐"],
        "追加销售机会，推荐关联商品或套餐",
        0.70,
    ),
    (
        IntentCategory.REFERRAL_HINT,
        ["帮朋友", "推荐给同事", "我朋友也问", "帮忙问一下", "替人问"],
        "潜在转介绍，提供分享优惠券或邀请码",
        0.72,
    ),
]

_COMPETITOR_PATTERNS = [
    r"拼多多|pdd", r"京东|jd\.com", r"抖音小店", r"快手小店",
    r"天猫(?!旗舰)", r"亚马逊|amazon", r"苏宁", r"当当",
]

_BUDGET_PATTERNS = [
    (r"(\d{3,5})\s*[元块]以内", lambda m: f"≤{m.group(1)}元"),
    (r"(\d{3,5})[~-至到](\d{3,5})\s*[元块]", lambda m: f"{m.group(1)}-{m.group(2)}元"),
    (r"不超过\s*(\d{3,5})\s*[元块]", lambda m: f"≤{m.group(1)}元"),
    (r"(\d{4,5})\s*[元块]左右", lambda m: f"≈{m.group(1)}元"),
]


# ── 核心引擎 ─────────────────────────────────────────────────────────────────

class OpportunityMiningEngine:

    def analyze(self, conversation: Conversation) -> Optional[OpportunityRecord]:
        customer_texts = [m.content for m in conversation.customer_messages]
        full_text = " ".join(customer_texts)
        all_text = " ".join(m.content for m in conversation.messages)

        signals = self._detect_intent_signals(conversation)
        if not signals:
            return None

        competitor_mentions = self._detect_competitors(full_text)
        customer_profile = self._build_customer_profile(conversation, full_text)
        score = self._score_opportunity(signals, competitor_mentions, customer_profile)
        priority = self._classify_priority(score)
        recommended = self._recommend_actions(signals, customer_profile)

        deadline = None
        high_intent = any(
            s.category == IntentCategory.PURCHASE_INTENT for s in signals
        )
        if high_intent:
            deadline = datetime.utcnow() + timedelta(hours=2)
        elif priority == OpportunityPriority.MEDIUM:
            deadline = datetime.utcnow() + timedelta(hours=24)

        return OpportunityRecord(
            opportunity_id=str(uuid.uuid4()),
            conversation_id=conversation.conversation_id,
            customer_id=conversation.customer_id,
            priority=priority,
            intent_signals=signals,
            customer_profile=customer_profile,
            opportunity_score=score,
            recommended_products=[],
            follow_up_action=recommended,
            follow_up_deadline=deadline,
            created_at=datetime.utcnow(),
            competitor_mentions=competitor_mentions,
        )

    def _detect_intent_signals(self, conversation: Conversation) -> List[IntentSignal]:
        signals: List[IntentSignal] = []
        for msg in conversation.customer_messages:
            text = msg.content
            for category, keywords, action, base_confidence in _INTENT_RULES:
                for kw in keywords:
                    if kw in text:
                        signals.append(
                            IntentSignal(
                                category=category,
                                confidence=base_confidence,
                                evidence_text=text[:120],
                                message_id=msg.message_id,
                                suggested_action=action,
                            )
                        )
                        break
        # 去重（同会话同类别只保留置信度最高的）
        seen: Dict[IntentCategory, IntentSignal] = {}
        for s in signals:
            if s.category not in seen or s.confidence > seen[s.category].confidence:
                seen[s.category] = s
        return list(seen.values())

    def _detect_competitors(self, text: str) -> List[str]:
        found = []
        for pattern in _COMPETITOR_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                found.append(match.group(0))
        return list(set(found))

    def _build_customer_profile(
        self, conversation: Conversation, customer_text: str
    ) -> CustomerProfile:
        budget = None
        for pattern, formatter in _BUDGET_PATTERNS:
            m = re.search(pattern, customer_text)
            if m:
                budget = formatter(m)
                break

        pain_points = []
        if any(kw in customer_text for kw in ["质量", "耐用", "坏了", "退货", "维修"]):
            pain_points.append("品质担忧")
        if any(kw in customer_text for kw in ["发货慢", "物流", "多久到", "急着用"]):
            pain_points.append("物流时效")
        if any(kw in customer_text for kw in ["贵", "便宜", "价格", "优惠"]):
            pain_points.append("价格敏感")
        if any(kw in customer_text for kw in ["售后", "退款", "换货", "保修"]):
            pain_points.append("售后保障")

        sensitivity = "price" if "价格敏感" in pain_points else "quality"

        return CustomerProfile(
            customer_id=conversation.customer_id,
            inferred_budget=budget,
            interested_categories=conversation.product_ids,
            pain_points=pain_points,
            preferred_brands=[],
            sensitivity=sensitivity,
        )

    def _score_opportunity(
        self,
        signals: List[IntentSignal],
        competitors: List[str],
        profile: CustomerProfile,
    ) -> float:
        base = sum(s.confidence for s in signals) / max(len(signals), 1) * 60
        category_bonus = {
            IntentCategory.PURCHASE_INTENT: 30,
            IntentCategory.REPURCHASE: 25,
            IntentCategory.UPSELL_OPPORTUNITY: 20,
            IntentCategory.REFERRAL_HINT: 18,
            IntentCategory.PRICE_INQUIRY: 10,
            IntentCategory.PRODUCT_CONSULT: 8,
            IntentCategory.COMPETITOR_MENTION: 5,
        }
        bonus = max(
            (category_bonus.get(s.category, 0) for s in signals), default=0
        )
        competitor_penalty = min(len(competitors) * 3, 12)
        score = base + bonus - competitor_penalty
        return round(min(max(score, 0), 100), 1)

    def _classify_priority(self, score: float) -> OpportunityPriority:
        if score >= 70:
            return OpportunityPriority.HIGH
        if score >= 40:
            return OpportunityPriority.MEDIUM
        return OpportunityPriority.LOW

    def _recommend_actions(
        self, signals: List[IntentSignal], profile: CustomerProfile
    ) -> str:
        categories = {s.category for s in signals}
        if IntentCategory.PURCHASE_INTENT in categories:
            return "立即发送专属优惠券，引导完成下单"
        if IntentCategory.REPURCHASE in categories:
            return "发送老客专属福利+搭配推荐，触发复购"
        if IntentCategory.UPSELL_OPPORTUNITY in categories:
            return "推荐关联商品套装，提升客单价"
        if IntentCategory.PRICE_INQUIRY in categories:
            if profile.sensitivity == "price":
                return "推送限时折扣活动，强调性价比"
            return "发送产品对比说明，突出差异化价值"
        if IntentCategory.COMPETITOR_MENTION in categories:
            return "发送竞品对比表，强调本店核心优势"
        return "24小时内主动回访，了解决策进度"
