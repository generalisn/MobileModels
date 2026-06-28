"""
商机挖掘服务
分析客服会话，识别购买意向、产品兴趣、客户画像，输出跟进建议。
"""
import json
import logging
from datetime import datetime

import anthropic
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.db import ChatSession, OpportunityResult

logger = logging.getLogger(__name__)

_client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

_SYSTEM_PROMPT = """你是一名电商商机分析专家，擅长从客服对话中识别销售机会。
请严格按照指定的 JSON 格式输出，不要输出任何其他内容。"""

_ANALYSIS_TEMPLATE = """请分析以下电商客服对话，挖掘商业机会。

## 对话信息
- 平台：{platform}
- 会话分类：{category}
- 会话时长：{duration_min:.1f} 分钟
- 消息数：{msg_count}

## 对话内容
{conversation}

## 分析要求
请输出以下 JSON 格式（所有字段必填）：
{{
  "purchase_intent_score": 0.0-1.0,
  "intent_level": "high|medium|low",
  "product_interests": [
    {{"name": "商品名", "sku": "SKU或null", "interest_score": 0.0-1.0}}
  ],
  "customer_tags": ["价格敏感型", "比价型", "冲动消费", "理性决策", "忠诚用户", "新客", "高净值", "犹豫型"],
  "repurchase_probability": 0.0-1.0,
  "upsell_opportunities": [
    {{"product": "升级推荐商品", "reason": "理由", "estimated_value": null}}
  ],
  "cross_sell_opportunities": [
    {{"product": "关联商品", "reason": "理由"}}
  ],
  "pain_points": ["客户核心痛点1", "痛点2"],
  "decision_blockers": ["阻碍下单的因素1", "因素2"],
  "recommended_actions": [
    {{"action": "具体跟进动作", "priority": "high|medium|low", "timing": "immediate|within_24h|within_week"}}
  ],
  "summary": "50字以内的商机总结"
}}

评分标准：
- purchase_intent_score >= 0.7 为高意向（high），0.4-0.7 为中意向（medium），< 0.4 为低意向（low）
- 重点关注：问价、问库存、问活动、问优惠券、要求发样品、反复询问同款"""


def _build_conversation(messages: list[dict]) -> str:
    lines = []
    for msg in messages:
        role_label = {"customer": "客户", "agent": "客服", "system": "系统"}.get(
            msg.get("role", "system"), "未知"
        )
        ts = msg.get("timestamp", "")
        if isinstance(ts, datetime):
            ts = ts.strftime("%H:%M:%S")
        lines.append(f"[{ts}] {role_label}: {msg['content']}")
    return "\n".join(lines)


async def analyze_opportunity(
    session_record: ChatSession, db: AsyncSession
) -> OpportunityResult:
    """对单条会话做商机挖掘，写入数据库并返回结果。"""
    existing = await db.scalar(
        select(OpportunityResult).where(
            OpportunityResult.session_id == session_record.id
        )
    )
    if existing:
        return existing

    messages = session_record.messages or []
    duration_min = 0.0
    if session_record.session_end and session_record.session_start:
        delta = session_record.session_end - session_record.session_start
        duration_min = delta.total_seconds() / 60

    prompt = _ANALYSIS_TEMPLATE.format(
        platform=session_record.platform or "未知",
        category=session_record.category or "未知",
        duration_min=duration_min,
        msg_count=len(messages),
        conversation=_build_conversation(messages),
    )

    result_json = await _call_claude(prompt)
    data = _parse_and_validate(result_json)

    intent_level = data.get("intent_level", "low")
    if not intent_level:
        score = data.get("purchase_intent_score", 0.0)
        intent_level = (
            "high" if score >= settings.opportunity_high_intent_threshold
            else "medium" if score >= settings.opportunity_medium_intent_threshold
            else "low"
        )

    record = OpportunityResult(
        session_id=session_record.id,
        purchase_intent_score=data.get("purchase_intent_score", 0.0),
        intent_level=intent_level,
        product_interests=data.get("product_interests", []),
        customer_tags=data.get("customer_tags", []),
        repurchase_probability=data.get("repurchase_probability", 0.0),
        upsell_opportunities=data.get("upsell_opportunities", []),
        cross_sell_opportunities=data.get("cross_sell_opportunities", []),
        pain_points=data.get("pain_points", []),
        decision_blockers=data.get("decision_blockers", []),
        recommended_actions=data.get("recommended_actions", []),
        summary=data.get("summary", ""),
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


async def _call_claude(prompt: str) -> str:
    response = await _client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=2048,
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


def _parse_and_validate(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        logger.error("商机分析 JSON 解析失败: %s\n原始内容: %s", e, raw[:500])
        return {}
