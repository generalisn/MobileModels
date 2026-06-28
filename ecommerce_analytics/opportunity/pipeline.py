"""商机挖掘流水线：整合意图分类、评分、关键词提取"""

from __future__ import annotations
import uuid
from datetime import datetime
from typing import List, Optional

from ..config import OpportunityConfig, DEFAULT_CONFIG
from ..models.chat import ChatSession
from ..models.opportunity import Opportunity
from .intent_classifier import classify_intents, extract_product_mentions
from .keyword_extractor import extract_session_keywords
from .opportunity_scorer import (
    score_opportunity,
    determine_level,
    build_followup_suggestion,
)


class OpportunityPipeline:
    """
    商机挖掘流水线。

    用法:
        pipeline = OpportunityPipeline()
        opportunity = pipeline.analyze(session)
    """

    def __init__(self, config: Optional[OpportunityConfig] = None) -> None:
        self.config = config or DEFAULT_CONFIG.opportunity

    def analyze(self, session: ChatSession) -> Opportunity:
        """对单条会话做完整的商机分析"""
        # Step 1: 意图分类
        intent_signals = classify_intents(session, self.config)

        # Step 2: 商机评分
        score_breakdown = score_opportunity(session, intent_signals, self.config)
        total_score = score_breakdown["total"]

        # Step 3: 等级判定
        level = determine_level(total_score, self.config)

        # Step 4: 产品/关键词提取
        products = extract_product_mentions(session)
        hot_keywords = extract_session_keywords(session, top_n=8)

        # Step 5: 竞品提取
        competitor_mentions = _extract_competitor_mentions(session)

        # Step 6: 跟进建议
        suggestion = build_followup_suggestion(level, intent_signals, score_breakdown)

        return Opportunity(
            opportunity_id=str(uuid.uuid4()),
            session_id=session.session_id,
            shop_id=session.shop_id,
            customer_id=session.customer_id,
            detected_at=datetime.now(),
            score=total_score,
            level=level,
            intent_signals=intent_signals,
            interested_products=products,
            hot_keywords=hot_keywords,
            competitor_mentions=competitor_mentions,
            score_breakdown=score_breakdown,
            followup_suggestion=suggestion,
        )

    def batch_analyze(self, sessions: List[ChatSession]) -> List[Opportunity]:
        """批量分析会话，返回全部商机结果"""
        return [self.analyze(s) for s in sessions]


def _extract_competitor_mentions(session: ChatSession) -> List[str]:
    import re
    pattern = re.compile(
        r"(淘宝|天猫|京东|拼多多|苏宁|唯品会|得物|闲鱼|其他家|竞品)"
    )
    text = session.full_text()
    return list(set(pattern.findall(text)))
