"""
Claude AI 客户端封装。
当 ANTHROPIC_API_KEY 未配置时自动降级为基于规则的离线分析。
"""
import json
import logging
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)


def _build_conversation_text(messages: list[dict]) -> str:
    lines = []
    for msg in messages:
        role_label = {"customer": "买家", "agent": "客服", "system": "系统"}.get(msg["role"], msg["role"])
        lines.append(f"[{role_label}] {msg['content']}")
    return "\n".join(lines)


class LLMClient:
    def __init__(self):
        self._client = None
        if settings.ANTHROPIC_API_KEY:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
            except ImportError:
                logger.warning("anthropic package not installed, falling back to rule-based analysis")

    def _call(self, system_prompt: str, user_content: str, max_tokens: int = 2048) -> str:
        if self._client is None:
            raise RuntimeError("LLM not available")
        message = self._client.messages.create(
            model=settings.CLAUDE_MODEL,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": user_content}],
        )
        return message.content[0].text

    def analyze_opportunity(self, messages: list[dict], session_meta: dict) -> dict[str, Any]:
        """商机挖掘分析，返回结构化 JSON"""
        conversation = _build_conversation_text(messages)

        system_prompt = """你是一名电商数据分析专家，擅长从客服会话中挖掘商业机会。
请分析以下买家与客服的对话，以 JSON 格式输出商机分析结果。

输出必须严格遵循以下 JSON 结构（不要输出任何其他内容）：
{
  "has_opportunity": true/false,
  "opportunity_types": ["upsell"|"cross_sell"|"win_back"|"repurchase"|"high_value"|"potential_return"],
  "lead_level": "hot"|"warm"|"cold"|null,
  "confidence_score": 0.0~1.0,
  "customer_intent": "一句话总结买家核心诉求",
  "interested_products": ["商品名称或类别"],
  "price_sensitivity": "high"|"medium"|"low"|null,
  "purchase_urgency": "immediate"|"short_term"|"long_term"|null,
  "sentiment_overall": "positive"|"neutral"|"negative",
  "churn_risk": "high"|"medium"|"low",
  "complaint_detected": true/false,
  "follow_up_action": "具体跟进动作建议",
  "follow_up_priority": "P0"|"P1"|"P2"|null,
  "recommended_products": ["推荐商品"],
  "suggested_discount": "优惠策略描述或null",
  "reasoning": "简要分析依据"
}

判断规则：
- hot lead：明确表达购买意愿、询问库存/发货/支付方式
- warm lead：询问产品详情、对比、犹豫但有兴趣
- cold lead：随便了解、意向模糊
- P0 跟进：高价值热线索或高流失风险
- P1 跟进：温线索或有投诉但已解决
- P2 跟进：冷线索、复购提醒"""

        user_content = f"""会话元信息：
平台: {session_meta.get('platform', '未知')}
咨询类型: {session_meta.get('category', '未知')}
关联商品: {', '.join(session_meta.get('product_ids') or []) or '无'}

对话内容：
{conversation}"""

        try:
            raw = self._call(system_prompt, user_content, max_tokens=1024)
            return json.loads(raw)
        except Exception as e:
            logger.error("LLM opportunity analysis failed: %s", e)
            raise

    def analyze_quality(self, messages: list[dict], session_meta: dict) -> dict[str, Any]:
        """质检分析，返回结构化 JSON"""
        conversation = _build_conversation_text(messages)

        system_prompt = """你是一名严格的电商客服质检专家。
请根据以下对话，从五个维度对客服表现评分，并以 JSON 格式输出质检报告。

输出必须严格遵循以下 JSON 结构（不要输出任何其他内容）：
{
  "total_score": 0~100,
  "grade": "A"|"B"|"C"|"D",
  "score_attitude": 0~100,
  "score_professionalism": 0~100,
  "score_compliance": 0~100,
  "score_resolution": 0~100,
  "has_sensitive_words": true/false,
  "sensitive_words_found": ["词语"],
  "has_forbidden_content": true/false,
  "missing_greeting": true/false,
  "missing_closing": true/false,
  "missing_solution": true/false,
  "issue_resolved": true/false/null,
  "customer_satisfaction": "satisfied"|"neutral"|"dissatisfied",
  "highlights": ["亮点描述"],
  "deductions": [{"reason": "扣分原因", "points": 扣分分值, "dimension": "维度名称"}],
  "improvement_suggestions": ["改进建议"],
  "reasoning": "总体点评"
}

五个维度说明（total_score 为加权平均）：
- score_attitude（25%权重）：是否有礼貌、耐心、共情、安抚情绪
- score_professionalism（25%权重）：产品知识准确、解答专业、不误导
- score_compliance（20%权重）：是否有问候语、结束语、按流程处理
- score_resolution（30%权重）：问题是否得到有效解决

grade 评级：A≥90 / B≥75 / C≥60 / D<60

敏感词示例（仅参考，需结合上下文）：骗子、投诉、差评、死、滚、垃圾、315

禁止内容：私下交易、绕过平台、泄露其他客户信息等"""

        user_content = f"""会话元信息：
平台: {session_meta.get('platform', '未知')}
客服: {session_meta.get('agent_name', '未知')}

对话内容：
{conversation}"""

        try:
            raw = self._call(system_prompt, user_content, max_tokens=1200)
            return json.loads(raw)
        except Exception as e:
            logger.error("LLM quality analysis failed: %s", e)
            raise


# ──────────────────────────────────────────────────────────────────────────────
# 离线规则引擎（无 API Key 时的 fallback）
# ──────────────────────────────────────────────────────────────────────────────

SENSITIVE_WORDS = [
    "骗子", "垃圾", "差评", "投诉", "滚", "死", "315",
    "假货", "维权", "律师", "起诉", "曝光",
]

PURCHASE_SIGNALS = ["买", "下单", "购买", "付款", "拍", "要了", "入手", "多少钱", "怎么买", "有货吗"]
COMPLAINT_SIGNALS = ["不满意", "太差", "退款", "退货", "换货", "骗人", "假的", "问题", "坏了"]
FAREWELL_WORDS = ["感谢", "谢谢", "好的好的", "收到", "没问题了", "解决了"]
GREETING_WORDS = ["您好", "你好", "欢迎", "亲", "感谢您"]
CLOSING_WORDS = ["感谢您的", "祝您购物", "有问题随时", "期待您再次", "拜拜", "再见"]


def _count_signals(text: str, signals: list[str]) -> int:
    return sum(1 for s in signals if s in text)


def rule_based_opportunity(messages: list[dict], session_meta: dict) -> dict[str, Any]:
    """基于关键词规则的商机挖掘（离线降级）"""
    full_text = " ".join(m["content"] for m in messages if m["role"] == "customer")
    purchase_score = _count_signals(full_text, PURCHASE_SIGNALS)
    complaint_score = _count_signals(full_text, COMPLAINT_SIGNALS)

    has_opportunity = purchase_score >= 2 or (purchase_score >= 1 and complaint_score == 0)
    if purchase_score >= 3:
        lead_level = "hot"
        confidence = min(0.9, 0.5 + purchase_score * 0.1)
    elif purchase_score >= 1:
        lead_level = "warm"
        confidence = 0.5
    else:
        lead_level = "cold"
        confidence = 0.2

    opportunity_types = []
    if purchase_score >= 2:
        opportunity_types.append("upsell")
    if complaint_score > 0 and purchase_score > 0:
        opportunity_types.append("win_back")

    return {
        "has_opportunity": has_opportunity,
        "opportunity_types": opportunity_types,
        "lead_level": lead_level if has_opportunity else None,
        "confidence_score": round(confidence, 2),
        "customer_intent": "购买咨询" if purchase_score > 0 else "售后咨询" if complaint_score > 0 else "一般咨询",
        "interested_products": session_meta.get("product_ids") or [],
        "price_sensitivity": "high" if "便宜" in full_text or "打折" in full_text else "medium",
        "purchase_urgency": "immediate" if "今天" in full_text or "马上" in full_text else "short_term",
        "sentiment_overall": "negative" if complaint_score > 1 else "positive" if purchase_score > 0 else "neutral",
        "churn_risk": "high" if complaint_score > 2 else "low",
        "complaint_detected": complaint_score > 0,
        "follow_up_action": "重点跟进，推送专属优惠" if lead_level == "hot" else "发送商品详情页链接",
        "follow_up_priority": "P0" if lead_level == "hot" else "P1" if lead_level == "warm" else "P2",
        "recommended_products": [],
        "suggested_discount": "95折优惠券" if lead_level in ("hot", "warm") else None,
        "reasoning": "基于关键词规则分析（离线模式）",
    }


def rule_based_quality(messages: list[dict], session_meta: dict) -> dict[str, Any]:
    """基于规则的质检分析（离线降级）"""
    agent_msgs = [m for m in messages if m["role"] == "agent"]
    customer_msgs = [m for m in messages if m["role"] == "customer"]
    agent_text = " ".join(m["content"] for m in agent_msgs)
    customer_text = " ".join(m["content"] for m in customer_msgs)

    # 检测敏感词（主要检测客服发送的内容）
    found_sensitive = [w for w in SENSITIVE_WORDS if w in agent_text]

    # 流程规范
    has_greeting = any(w in agent_text for w in GREETING_WORDS)
    has_closing = any(w in agent_text for w in CLOSING_WORDS)
    has_solution = len(agent_msgs) >= 2

    # 问题解决
    last_customer = customer_msgs[-1]["content"] if customer_msgs else ""
    issue_resolved = any(w in last_customer for w in FAREWELL_WORDS)

    # 客户情感
    complaint_count = _count_signals(customer_text, COMPLAINT_SIGNALS)
    satisfaction = "dissatisfied" if complaint_count > 2 else "neutral" if complaint_count > 0 else "satisfied"

    # 计分
    deductions = []
    score_attitude = 85.0
    score_professionalism = 80.0
    score_compliance = 80.0
    score_resolution = 80.0

    if found_sensitive:
        score_attitude -= 20
        deductions.append({"reason": f"使用敏感词：{found_sensitive}", "points": 20, "dimension": "服务态度"})
    if not has_greeting:
        score_compliance -= 15
        deductions.append({"reason": "缺少开场问候语", "points": 15, "dimension": "流程规范"})
    if not has_closing:
        score_compliance -= 10
        deductions.append({"reason": "缺少结束语", "points": 10, "dimension": "流程规范"})
    if not has_solution:
        score_resolution -= 25
        deductions.append({"reason": "未提供有效解决方案", "points": 25, "dimension": "问题解决率"})
    if not issue_resolved and complaint_count > 0:
        score_resolution -= 15
        deductions.append({"reason": "客户投诉未妥善解决", "points": 15, "dimension": "问题解决率"})

    total = (score_attitude * 0.25 + score_professionalism * 0.25 +
             score_compliance * 0.20 + score_resolution * 0.30)

    grade = "A" if total >= 90 else "B" if total >= 75 else "C" if total >= 60 else "D"

    return {
        "total_score": round(total, 1),
        "grade": grade,
        "score_attitude": round(score_attitude, 1),
        "score_professionalism": round(score_professionalism, 1),
        "score_compliance": round(score_compliance, 1),
        "score_resolution": round(score_resolution, 1),
        "has_sensitive_words": bool(found_sensitive),
        "sensitive_words_found": found_sensitive,
        "has_forbidden_content": False,
        "missing_greeting": not has_greeting,
        "missing_closing": not has_closing,
        "missing_solution": not has_solution,
        "issue_resolved": issue_resolved,
        "customer_satisfaction": satisfaction,
        "highlights": ["回复内容齐全"] if len(agent_msgs) >= 3 else [],
        "deductions": deductions,
        "improvement_suggestions": [d["reason"] for d in deductions] or ["整体表现良好，继续保持"],
        "reasoning": "基于关键词规则评分（离线模式）",
    }


# 单例
llm_client = LLMClient()
