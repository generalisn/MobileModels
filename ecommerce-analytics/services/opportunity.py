import json
import anthropic
from models.session import Session
from models.analysis import (
    OpportunityAnalysis, OpportunityTag, PurchaseIntent,
    ProductDemand, PriceSensitivity,
)
from config import settings

_SCHEMA = {
    "type": "object",
    "required": ["tag", "follow_up_priority", "purchase_intent", "product_demand",
                 "price_sensitivity", "recommended_action", "key_insights"],
    "properties": {
        "tag": {"type": "string", "enum": ["HOT", "WARM", "COLD", "LOST"]},
        "follow_up_priority": {"type": "number"},
        "purchase_intent": {
            "type": "object",
            "required": ["score", "signals", "main_concern"],
            "properties": {
                "score": {"type": "number"},
                "signals": {"type": "array", "items": {"type": "string"}},
                "main_concern": {"type": "string"},
            },
        },
        "product_demand": {
            "type": "object",
            "required": ["mentioned_products", "preferred_features", "use_scenario"],
            "properties": {
                "mentioned_products": {"type": "array", "items": {"type": "string"}},
                "preferred_features": {"type": "array", "items": {"type": "string"}},
                "use_scenario": {"type": "string"},
            },
        },
        "price_sensitivity": {
            "type": "object",
            "required": ["level", "budget_range", "price_signals"],
            "properties": {
                "level": {"type": "string"},
                "budget_range": {"type": "string"},
                "price_signals": {"type": "array", "items": {"type": "string"}},
            },
        },
        "recommended_action": {"type": "string"},
        "key_insights": {"type": "array", "items": {"type": "string"}},
    },
}

_SYSTEM_PROMPT = """你是一位资深电商运营分析师，专注于从客服会话中挖掘商业机会。
你的任务是分析客服与买家的对话，识别购买意向信号，量化商机价值，并给出精准的跟进建议。

分析维度：
1. 购买意向（0-10分）：结合询问次数、对比行为、催促到货、询问库存等信号
2. 商品需求：识别具体商品需求、功能偏好、使用场景
3. 价格敏感度（high/medium/low）：关注砍价、比价、优惠询问等行为
4. 商机标签：HOT=强烈意向48h内跟进，WARM=有兴趣1周内跟进，COLD=兴趣弱常规维护，LOST=已流失
5. 跟进优先级（1-10）：综合评估后给出量化优先级

请严格按照JSON Schema输出，不要输出其他内容。"""


def _build_conversation_text(session: Session) -> str:
    lines = []
    for msg in session.messages:
        role_label = "买家" if msg.role == "customer" else "客服"
        ts = f"[{msg.timestamp.strftime('%H:%M:%S')}] " if msg.timestamp else ""
        lines.append(f"{ts}{role_label}：{msg.content}")
    return "\n".join(lines)


def analyze_opportunity(session: Session) -> OpportunityAnalysis:
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    conversation = _build_conversation_text(session)

    user_content = f"""请分析以下电商客服会话，输出商机挖掘分析结果。

会话信息：
- 店铺ID：{session.shop_id}
- 客服工号：{session.agent_id}
- 商品类目：{session.product_category or "未知"}

会话内容：
{conversation}"""

    response = client.messages.create(
        model=settings.model,
        max_tokens=4096,
        thinking={"type": "adaptive"},
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
        output_config={
            "effort": "high",
            "format": {
                "type": "json_schema",
                "name": "opportunity_analysis",
                "schema": _SCHEMA,
            },
        },
    )

    raw = json.loads(response.content[-1].text)

    return OpportunityAnalysis(
        session_id=session.session_id,
        tag=OpportunityTag(raw["tag"]),
        follow_up_priority=float(raw["follow_up_priority"]),
        purchase_intent=PurchaseIntent(**raw["purchase_intent"]),
        product_demand=ProductDemand(**raw["product_demand"]),
        price_sensitivity=PriceSensitivity(**raw["price_sensitivity"]),
        recommended_action=raw["recommended_action"],
        key_insights=raw["key_insights"],
    )
