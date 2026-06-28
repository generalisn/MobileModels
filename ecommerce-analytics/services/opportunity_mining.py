"""
商机挖掘服务
通过规则引擎 + Claude AI 对会话进行购买意向分析、商机评分和跟进建议。
"""
import json
import re
from datetime import datetime

import anthropic

from config.settings import settings
from models.database import IntentLevel, Message, OpportunityAnalysis


# ─── 规则引擎关键词 ────────────────────────────────────────────────────────────

HIGH_INTENT_KEYWORDS = [
    "想买", "打算买", "准备入手", "下单", "拍下", "付款", "有货吗",
    "能不能今天发货", "最快几天到", "优惠券", "红包", "满减", "活动价",
    "分期", "定金", "预售", "抢购", "限时"
]

MEDIUM_INTENT_KEYWORDS = [
    "对比", "和xx相比", "推荐", "哪个好", "怎么选", "区别", "值得买吗",
    "性价比", "用起来怎么样", "续航", "拍照", "屏幕", "处理器", "内存",
    "配置", "参数", "评测"
]

LOW_INTENT_KEYWORDS = [
    "看看", "了解一下", "随便问问", "不一定", "再考虑", "还没想好",
    "问问价格", "多少钱", "有什么款式"
]

PRICE_PATTERN = re.compile(
    r"(\d{3,5})\s*(?:元|块|左右|以内|以下|到\s*\d{3,5}|[-–~～至]\s*\d{3,5})?"
)

PHONE_MODELS = [
    "iPhone", "华为", "小米", "OPPO", "vivo", "荣耀", "三星", "一加",
    "Redmi", "魅族", "realme", "努比亚", "黑鲨", "Pixel", "索尼"
]

COMPETITOR_BRANDS = {
    "苹果": ["苹果", "iPhone", "iOS"],
    "华为": ["华为", "Mate", "Pura", "nova"],
    "小米": ["小米", "Redmi", "POCO"],
    "荣耀": ["荣耀", "HONOR"],
    "OPPO": ["OPPO", "Find", "Reno"],
    "vivo": ["vivo", "X Fold", "X100"],
    "三星": ["三星", "Galaxy", "Samsung"],
    "一加": ["一加", "OnePlus"],
}


def _rule_intent(text: str) -> tuple[IntentLevel, float]:
    """基于关键词的意向初判，返回 (等级, 初始概率)"""
    high = sum(kw in text for kw in HIGH_INTENT_KEYWORDS)
    mid = sum(kw in text for kw in MEDIUM_INTENT_KEYWORDS)
    low = sum(kw in text for kw in LOW_INTENT_KEYWORDS)

    if high >= 2:
        return IntentLevel.high, 0.75
    if high == 1:
        return IntentLevel.high, 0.60
    if mid >= 2:
        return IntentLevel.medium, 0.40
    if mid == 1 or low >= 1:
        return IntentLevel.low, 0.20
    return IntentLevel.none, 0.05


def _extract_price_range(text: str) -> str | None:
    nums = PRICE_PATTERN.findall(text)
    if not nums:
        return None
    ints = sorted(int(n) for n in nums if 200 <= int(n) <= 20000)
    if not ints:
        return None
    if len(ints) == 1:
        return f"{ints[0]}元左右"
    return f"{ints[0]}-{ints[-1]}元"


def _detect_competitors(text: str) -> list[str]:
    hits = []
    for brand, kws in COMPETITOR_BRANDS.items():
        if any(kw in text for kw in kws):
            hits.append(brand)
    return hits


def _build_prompt(messages: list[Message]) -> str:
    dialogue = "\n".join(
        f"[{'客户' if m.role == 'customer' else '客服'}] {m.content}"
        for m in sorted(messages, key=lambda x: x.sequence)
    )
    return f"""你是一名电商运营专家，请分析以下客服会话并以 JSON 格式返回商机挖掘结果。

## 会话记录
{dialogue}

## 分析要求
请返回以下 JSON 结构（不要输出其他文字）：
{{
  "intent_level": "high|medium|low|none",
  "conversion_prob": 0.0-1.0,
  "interested_products": [
    {{"name": "产品名", "model": "型号", "price_range": "价格区间"}}
  ],
  "price_range": "客户预算区间或null",
  "budget_sensitive": true|false,
  "competitor_mentions": ["品牌1", "品牌2"],
  "follow_up_priority": 1-5,
  "follow_up_action": "具体的跟进建议，如：1小时内发送优惠券；明日主动询问是否下单",
  "customer_tags": ["价格敏感", "换机需求", "学生党", "商务人士", "数码达人"等标签],
  "key_quotes": ["客户说的关键原话，最多3条"],
  "summary": "50字以内的商机摘要"
}}

评分标准：
- follow_up_priority 5=极高价值立即跟进, 4=高价值今日跟进, 3=中等价值3日内跟进, 2=低价值本周跟进, 1=无明显意向
- conversion_prob 要结合意向强度、预算匹配度、沟通顺畅度综合判断"""


async def _call_claude(prompt: str) -> dict:
    if not settings.anthropic_api_key:
        return {}
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    resp = await client.messages.create(
        model=settings.claude_model,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = resp.content[0].text.strip()
    # 提取 JSON 块
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    return json.loads(m.group()) if m else {}


def _merge_results(
    rule: tuple[IntentLevel, float],
    ai: dict,
    text: str,
    messages: list[Message],
) -> dict:
    """将规则结果与 AI 结果融合"""
    rule_intent, rule_prob = rule

    if ai:
        intent_level = IntentLevel(ai.get("intent_level", rule_intent))
        conversion_prob = float(ai.get("conversion_prob", rule_prob))
        price_range = ai.get("price_range") or _extract_price_range(text)
        competitor_mentions = ai.get("competitor_mentions") or _detect_competitors(text)
        interested_products = ai.get("interested_products", [])
        follow_up_priority = int(ai.get("follow_up_priority", 1))
        follow_up_action = ai.get("follow_up_action")
        customer_tags = ai.get("customer_tags", [])
        key_quotes = ai.get("key_quotes", [])
        summary = ai.get("summary")
        budget_sensitive = bool(ai.get("budget_sensitive", False))
    else:
        # 纯规则降级
        intent_level = rule_intent
        conversion_prob = rule_prob
        price_range = _extract_price_range(text)
        competitor_mentions = _detect_competitors(text)
        interested_products = []
        follow_up_priority = {
            IntentLevel.high: 4,
            IntentLevel.medium: 3,
            IntentLevel.low: 2,
            IntentLevel.none: 1,
        }[intent_level]
        follow_up_action = None
        customer_tags = []
        key_quotes = []
        summary = None
        budget_sensitive = "价格" in text or "贵" in text or "便宜" in text

    return dict(
        intent_level=intent_level,
        conversion_prob=min(max(conversion_prob, 0.0), 1.0),
        price_range=price_range,
        competitor_mentions=competitor_mentions,
        interested_products=interested_products,
        follow_up_priority=follow_up_priority,
        follow_up_action=follow_up_action,
        customer_tags=customer_tags,
        key_quotes=key_quotes,
        summary=summary,
        budget_sensitive=budget_sensitive,
    )


async def mine_opportunity(
    conversation_id: str,
    messages: list[Message],
) -> OpportunityAnalysis:
    text = " ".join(m.content for m in messages)
    rule_result = _rule_intent(text)

    prompt = _build_prompt(messages)
    ai_result = await _call_claude(prompt)

    merged = _merge_results(rule_result, ai_result, text, messages)

    return OpportunityAnalysis(
        conversation_id=conversation_id,
        analyzed_at=datetime.utcnow(),
        **merged,
    )
