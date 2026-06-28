import json
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from models.conversation import Conversation
from models.analysis import OpportunityAnalysis, OpportunityType, UrgencyLevel
from services.claude_client import ClaudeClient
from config import settings

SYSTEM_PROMPT = """你是一名资深电商运营分析师，专注于从客服对话记录中挖掘销售商机。

请分析给定的客服对话记录，识别潜在的销售商机，输出严格的 JSON 格式结果。

商机类型定义：
- purchase_intent: 客户明确表达购买意向或询问具体商品
- upgrade: 客户有升级换购需求（旧换新、升级配置等）
- cross_sell: 存在配件、周边、关联商品销售机会
- repurchase: 老客户有复购信号
- complaint_conversion: 投诉问题解决后可能转化为留存或购买
- consultation: 纯咨询，当前购买意向较低
- none: 无明显商机

urgency_level:
- high: 客户有明确购买计划，近期（3天内）会下单
- medium: 有意向但尚在犹豫，1-2周内可能成交
- low: 潜在兴趣，短期内不会购买

请返回如下 JSON（不要包含任何其他文字）：
{
  "opportunity_type": "...",
  "opportunity_score": 85,
  "urgency_level": "high|medium|low",
  "product_interests": ["具体商品或品类1", "商品2"],
  "budget_range": "1000-2000元 或 null",
  "key_signals": ["触发商机的关键话语或行为1", "关键信号2"],
  "recommended_actions": ["建议跟进动作1", "动作2"],
  "follow_up_required": true,
  "follow_up_deadline": "24小时内 或 null",
  "summary": "一句话商机摘要"
}"""


class OpportunityMiningService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.claude = ClaudeClient()

    async def analyze(self, conversation_id: str) -> OpportunityAnalysis:
        result = await self.db.execute(
            select(Conversation)
            .where(Conversation.conversation_id == conversation_id)
            .options(selectinload(Conversation.messages))
        )
        conv = result.scalar_one_or_none()
        if conv is None:
            raise ValueError(f"会话 {conversation_id} 不存在")

        existing = await self.db.execute(
            select(OpportunityAnalysis)
            .where(OpportunityAnalysis.conversation_id == conversation_id)
        )
        opp = existing.scalar_one_or_none()

        transcript = conv.to_text_transcript()
        analysis_data = self._run_analysis(conv, transcript)

        if opp is None:
            opp = OpportunityAnalysis(conversation_id=conversation_id)
            self.db.add(opp)

        opp.opportunity_type = analysis_data["opportunity_type"]
        opp.opportunity_score = float(analysis_data["opportunity_score"])
        opp.urgency_level = analysis_data["urgency_level"]
        opp.product_interests = json.dumps(analysis_data["product_interests"], ensure_ascii=False)
        opp.budget_range = analysis_data.get("budget_range")
        opp.key_signals = json.dumps(analysis_data["key_signals"], ensure_ascii=False)
        opp.recommended_actions = json.dumps(analysis_data["recommended_actions"], ensure_ascii=False)
        opp.follow_up_required = analysis_data.get("follow_up_required", False)
        opp.follow_up_deadline = analysis_data.get("follow_up_deadline")
        opp.summary = analysis_data.get("summary")
        opp.analyzed_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(opp)
        return opp

    def _run_analysis(self, conv: Conversation, transcript: str) -> dict:
        if not self.claude.is_available():
            return self._rule_based_fallback(conv, transcript)

        user_prompt = f"""平台：{conv.platform}
品类：{conv.product_category or '未知'}
对话时长：{conv.duration_minutes:.1f if conv.duration_minutes else '未知'} 分钟

对话记录：
{transcript}"""

        return self.claude.analyze(SYSTEM_PROMPT, user_prompt)

    def _rule_based_fallback(self, conv: Conversation, transcript: str) -> dict:
        """无 API Key 时的规则兜底，用于演示。"""
        purchase_keywords = ["想买", "购买", "下单", "多少钱", "价格", "有货吗", "什么时候到"]
        upgrade_keywords = ["换新", "以旧换新", "升级", "旧机器"]
        cross_sell_keywords = ["配件", "耳机", "充电器", "保护壳", "贴膜"]
        complaint_keywords = ["投诉", "退款", "坏了", "质量问题", "不满意"]

        text = transcript.lower()
        score = 0
        opp_type = OpportunityType.NONE
        signals = []
        products = []

        for kw in purchase_keywords:
            if kw in text:
                score += 15
                signals.append("客户提及「" + kw + "」")
                opp_type = OpportunityType.PURCHASE_INTENT

        for kw in upgrade_keywords:
            if kw in text:
                score += 20
                signals.append("客户提及「" + kw + "」")
                opp_type = OpportunityType.UPGRADE

        for kw in cross_sell_keywords:
            if kw in text:
                score += 10
                signals.append("提及配件需求「" + kw + "」")
                if opp_type == OpportunityType.NONE:
                    opp_type = OpportunityType.CROSS_SELL
                products.append(kw)

        for kw in complaint_keywords:
            if kw in text:
                signals.append("客户表达不满「" + kw + "」")
                if opp_type == OpportunityType.NONE:
                    opp_type = OpportunityType.COMPLAINT_CONVERSION

        score = min(score, 100)
        urgency = UrgencyLevel.LOW
        if score >= 60:
            urgency = UrgencyLevel.HIGH
        elif score >= 30:
            urgency = UrgencyLevel.MEDIUM

        return {
            "opportunity_type": opp_type,
            "opportunity_score": score,
            "urgency_level": urgency,
            "product_interests": products,
            "budget_range": None,
            "key_signals": signals[:5],
            "recommended_actions": ["请配置 ANTHROPIC_API_KEY 以获得 AI 驱动的精准建议"],
            "follow_up_required": score >= 40,
            "follow_up_deadline": "24小时内" if score >= 60 else None,
            "summary": f"规则引擎初步识别商机类型：{opp_type}，评分 {score}/100",
        }
