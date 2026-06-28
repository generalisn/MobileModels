"""
质检分析服务
规则打分（响应时长、违禁词、必要话术）+ Claude AI 主观维度评分。

评分维度（满分100）：
  响应及时性   20分 —— 规则判定
  服务态度     25分 —— AI 判定
  专业能力     25分 —— AI 判定
  话术合规     20分 —— 规则 + AI
  问题解决     10分 —— 规则 + AI
"""
import json
import re
import statistics
from datetime import datetime

import anthropic

from config.settings import settings
from models.database import Message, QualityInspection, QCResult


# ─── 响应及时性（规则） ────────────────────────────────────────────────────────

def _score_response_time(messages: list[Message]) -> tuple[float, float | None, float | None]:
    """返回 (得分, 平均响应秒, 最大响应秒)"""
    # 只统计客服接收到客户消息后的首条回复耗时
    agent_delays: list[float] = []
    for i, msg in enumerate(messages):
        if msg.role == "agent" and msg.response_seconds is not None:
            # 找上一条客户消息
            prev_customer = next(
                (m for m in reversed(messages[:i]) if m.role == "customer"), None
            )
            if prev_customer:
                agent_delays.append(msg.response_seconds)

    if not agent_delays:
        return 15.0, None, None

    avg = statistics.mean(agent_delays)
    max_ = max(agent_delays)
    threshold = settings.max_response_seconds

    if avg <= threshold * 0.5:
        score = 20.0
    elif avg <= threshold:
        score = 15.0
    elif avg <= threshold * 1.5:
        score = 10.0
    else:
        score = 5.0

    # 有超时记录额外扣分
    overtime_count = sum(1 for d in agent_delays if d > threshold)
    score = max(0.0, score - overtime_count * 2)

    return round(score, 1), round(avg, 1), round(max_, 1)


# ─── 话术合规（规则部分） ─────────────────────────────────────────────────────

def _score_compliance_rule(agent_text: str) -> tuple[float, list[str], list[str], list[str]]:
    """返回 (基础合规得分, 命中违禁词, 命中必要话术, 缺失必要话术)"""
    forbidden_hit = [w for w in settings.forbidden_words if w in agent_text]
    required_hit = [p for p in settings.required_phrases if p in agent_text]
    required_miss = [p for p in settings.required_phrases if p not in agent_text]

    score = 20.0
    score -= len(forbidden_hit) * 5          # 每个违禁词扣5分
    miss_ratio = len(required_miss) / max(len(settings.required_phrases), 1)
    score -= miss_ratio * 8                  # 缺失比例扣最多8分
    score = max(0.0, score)

    return round(score, 1), forbidden_hit, required_hit, required_miss


# ─── 问题解决率（简单规则） ───────────────────────────────────────────────────

RESOLUTION_POSITIVE = ["已为您", "已处理", "已申请", "已提交", "已解决", "感谢您的配合", "祝您购物愉快"]
RESOLUTION_NEGATIVE = ["无法", "不支持", "没办法", "解决不了", "不归我管"]


def _detect_resolution(agent_text: str) -> bool | None:
    pos = sum(kw in agent_text for kw in RESOLUTION_POSITIVE)
    neg = sum(kw in agent_text for kw in RESOLUTION_NEGATIVE)
    if pos > neg:
        return True
    if neg > pos:
        return False
    return None


# ─── AI 评分 ──────────────────────────────────────────────────────────────────

def _build_qc_prompt(messages: list[Message]) -> str:
    dialogue = "\n".join(
        f"[{'客户' if m.role == 'customer' else '客服'}] {m.content}"
        for m in sorted(messages, key=lambda x: x.sequence)
    )
    return f"""你是一名专业的电商客服质检员，请对以下会话进行质量评估并返回 JSON 格式结果。

## 会话记录
{dialogue}

## 评分要求（请返回以下 JSON，不要输出其他文字）
{{
  "score_attitude": 0-25,
  "score_professionalism": 0-25,
  "score_compliance_ai": 0-10,
  "score_resolution_ai": 0-10,
  "customer_sentiment": "positive|negative|neutral",
  "agent_sentiment": "professional|indifferent|negative",
  "issue_resolved": true|false|null,
  "highlights": ["值得肯定的客服话语，最多2条"],
  "deduction_reasons": ["扣分原因描述，最多5条"],
  "ai_comment": "对本次服务的综合点评，80字以内"
}}

评分标准：
- score_attitude: 是否礼貌、耐心、有同理心（满分25）
- score_professionalism: 产品知识准确性、解答完整度、处理专业度（满分25）
- score_compliance_ai: 是否遵循服务规范、避免承诺超出权限（满分10，叠加规则分合计20）
- score_resolution_ai: 最终是否解决或推进解决客户问题（满分10，叠加规则分合计10）
- 所有分值为非负整数"""


async def _call_claude_qc(prompt: str) -> dict:
    if not settings.anthropic_api_key:
        return {}
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    resp = await client.messages.create(
        model=settings.claude_model,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = resp.content[0].text.strip()
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    return json.loads(m.group()) if m else {}


# ─── 主入口 ───────────────────────────────────────────────────────────────────

async def inspect_quality(
    conversation_id: str,
    messages: list[Message],
) -> QualityInspection:
    agent_text = " ".join(m.content for m in messages if m.role == "agent")

    # 规则维度
    score_rt, avg_rt, max_rt = _score_response_time(messages)
    score_compliance_rule, forbidden_hit, required_hit, required_miss = _score_compliance_rule(agent_text)
    issue_resolved_rule = _detect_resolution(agent_text)

    # AI 维度
    prompt = _build_qc_prompt(messages)
    ai = await _call_claude_qc(prompt)

    if ai:
        score_attitude = float(ai.get("score_attitude", 15))
        score_professionalism = float(ai.get("score_professionalism", 15))
        score_compliance_ai = float(ai.get("score_compliance_ai", 7))
        score_resolution_ai = float(ai.get("score_resolution_ai", 6))
        customer_sentiment = ai.get("customer_sentiment", "neutral")
        agent_sentiment = ai.get("agent_sentiment", "professional")
        issue_resolved = ai.get("issue_resolved", issue_resolved_rule)
        highlights = ai.get("highlights", [])
        deduction_reasons = ai.get("deduction_reasons", [])
        ai_comment = ai.get("ai_comment")
    else:
        # 降级默认值
        score_attitude = 15.0
        score_professionalism = 15.0
        score_compliance_ai = 7.0
        score_resolution_ai = 6.0
        customer_sentiment = "neutral"
        agent_sentiment = "professional"
        issue_resolved = issue_resolved_rule
        highlights = []
        deduction_reasons = []
        ai_comment = None

    # 合并合规分（规则+AI）
    score_compliance = min(20.0, score_compliance_rule * 1.0 + score_compliance_ai)
    score_compliance = max(0.0, score_compliance)

    # 合并解决率分
    if issue_resolved is True:
        score_resolution = min(10.0, 7.0 + score_resolution_ai * 0.3)
    elif issue_resolved is False:
        score_resolution = min(10.0, 3.0 + score_resolution_ai * 0.3)
    else:
        score_resolution = min(10.0, 5.0 + score_resolution_ai * 0.3)

    total_score = score_rt + score_attitude + score_professionalism + score_compliance + score_resolution
    total_score = round(min(100.0, max(0.0, total_score)), 1)

    if total_score >= settings.min_quality_score and not forbidden_hit:
        result = QCResult.pass_
    elif total_score < settings.min_quality_score * 0.7 or len(forbidden_hit) >= 2:
        result = QCResult.fail
    else:
        result = QCResult.review

    return QualityInspection(
        conversation_id=conversation_id,
        total_score=total_score,
        result=result,
        score_response_time=round(score_rt, 1),
        score_attitude=round(score_attitude, 1),
        score_professionalism=round(score_professionalism, 1),
        score_compliance=round(score_compliance, 1),
        score_resolution=round(score_resolution, 1),
        avg_response_seconds=avg_rt,
        max_response_seconds=max_rt,
        forbidden_words_hit=forbidden_hit,
        required_phrases_hit=required_hit,
        required_phrases_miss=required_miss,
        issue_resolved=issue_resolved,
        customer_sentiment=customer_sentiment,
        agent_sentiment=agent_sentiment,
        deduction_reasons=deduction_reasons,
        highlights=highlights,
        ai_comment=ai_comment,
        inspected_at=datetime.utcnow(),
    )
