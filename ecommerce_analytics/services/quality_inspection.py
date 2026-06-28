"""
质检分析服务
对客服会话进行多维度评分：首响时长、解决率、服务态度、合规话术、客户满意度。
"""
import json
import logging
from datetime import datetime

import anthropic
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.db import ChatSession, QualityResult

logger = logging.getLogger(__name__)

_client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

_SYSTEM_PROMPT = """你是一名电商客服质检专家，负责对客服对话进行专业质检评分。
请严格按照指定的 JSON 格式输出，不要输出任何其他内容。"""

_ANALYSIS_TEMPLATE = """请对以下电商客服对话进行质检分析。

## 对话信息
- 平台：{platform}
- 客服ID：{agent_id}
- 会话分类：{category}
- 消息数：{msg_count}

## 对话内容
{conversation}

## 质检要求
请输出以下 JSON 格式（所有字段必填）：
{{
  "first_response_seconds": 整数（客服首条回复距客户首条消息的秒数，无法判断填60）,
  "avg_response_seconds": 浮点数（客服平均响应时长秒数）,
  "resolution_status": "resolved|partial|unresolved",
  "attitude_score": 0-100（服务态度评分）,
  "compliance_violations": [
    {{
      "type": "违规类型（如：诱导好评/虚假承诺/辱骂客户/隐瞒信息/夸大宣传）",
      "content": "违规原话片段",
      "severity": "high|medium|low",
      "suggestion": "改进建议"
    }}
  ],
  "satisfaction_score": 0-100（预估客户满意度）,
  "sentiment_trend": [
    {{"turn": 1, "sentiment": -1.0到1.0, "label": "positive|neutral|negative"}}
  ],
  "highlights": ["优秀话术或服务亮点1", "亮点2"],
  "improvement_suggestions": ["具体改进建议1", "建议2"],
  "risk_flags": ["投诉风险", "差评风险", "升级风险"],
  "summary": "80字以内的质检总结"
}}

评分标准：
- attitude_score：
  * 100分：全程礼貌专业，主动帮助，耐心解答
  * 80-99：基本礼貌，偶有不足
  * 60-79：态度一般，有明显不足
  * 60以下：态度差、不耐烦、消极应付

- resolution_status：
  * resolved：客户问题完全解决，客户表示满意或无后续投诉
  * partial：部分解决或客户问题得到响应但未完全闭环
  * unresolved：问题未解决，客户仍有疑问或不满

- 高危违规类型（必须识别）：辱骂/威胁客户、诱导私下交易、虚假发货承诺、
  诱导刷好评、泄露客户隐私、恶意拖延、推诿责任

- 情绪曲线：按对话轮次评估客户情绪变化，有助于定位服务转折点"""


def _build_conversation(messages: list[dict]) -> str:
    lines = []
    for i, msg in enumerate(messages, 1):
        role_label = {"customer": "客户", "agent": "客服", "system": "系统"}.get(
            msg.get("role", "system"), "未知"
        )
        ts = msg.get("timestamp", "")
        if isinstance(ts, datetime):
            ts = ts.strftime("%H:%M:%S")
        lines.append(f"[第{i}轮][{ts}] {role_label}: {msg['content']}")
    return "\n".join(lines)


def _calc_total_score(data: dict) -> float:
    """按权重计算质检综合评分（0-100）。"""
    w = settings

    # 首响得分：60s内满分，超过300s得0分
    first_resp = data.get("first_response_seconds", 120)
    if first_resp <= 60:
        first_resp_score = 100.0
    elif first_resp <= 120:
        first_resp_score = 90.0
    elif first_resp <= 180:
        first_resp_score = 75.0
    elif first_resp <= 300:
        first_resp_score = 50.0
    else:
        first_resp_score = 20.0

    # 解决率得分
    resolution_map = {"resolved": 100.0, "partial": 60.0, "unresolved": 20.0}
    resolution_score = resolution_map.get(data.get("resolution_status", "unresolved"), 20.0)

    attitude_score = data.get("attitude_score", 0.0)
    satisfaction_score = data.get("satisfaction_score", 0.0)

    # 合规得分：根据违规数量和严重程度扣分
    violations = data.get("compliance_violations", [])
    compliance_score = 100.0
    for v in violations:
        severity = v.get("severity", "low")
        deduct = {"high": 30.0, "medium": 15.0, "low": 5.0}.get(severity, 5.0)
        compliance_score = max(0.0, compliance_score - deduct)

    total = (
        first_resp_score * w.qa_weight_first_response
        + resolution_score * w.qa_weight_resolution
        + attitude_score * w.qa_weight_attitude
        + compliance_score * w.qa_weight_compliance
        + satisfaction_score * w.qa_weight_satisfaction
    )

    data["_first_response_score"] = round(first_resp_score, 1)
    data["_resolution_score"] = round(resolution_score, 1)
    data["_compliance_score"] = round(compliance_score, 1)
    return round(total, 1)


def _score_to_grade(score: float) -> str:
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    elif score >= 60:
        return "D"
    return "E"


async def analyze_quality(
    session_record: ChatSession, db: AsyncSession
) -> QualityResult:
    """对单条会话做质检分析，写入数据库并返回结果。"""
    existing = await db.scalar(
        select(QualityResult).where(
            QualityResult.session_id == session_record.id
        )
    )
    if existing:
        return existing

    messages = session_record.messages or []
    prompt = _ANALYSIS_TEMPLATE.format(
        platform=session_record.platform or "未知",
        agent_id=session_record.agent_id,
        category=session_record.category or "未知",
        msg_count=len(messages),
        conversation=_build_conversation(messages),
    )

    result_json = await _call_claude(prompt)
    data = _parse_and_validate(result_json)

    total_score = _calc_total_score(data)

    record = QualityResult(
        session_id=session_record.id,
        total_score=total_score,
        first_response_seconds=data.get("first_response_seconds", 0),
        first_response_score=data.get("_first_response_score", 0.0),
        avg_response_seconds=data.get("avg_response_seconds", 0.0),
        resolution_status=data.get("resolution_status", "unresolved"),
        resolution_score=data.get("_resolution_score", 0.0),
        attitude_score=data.get("attitude_score", 0.0),
        compliance_score=data.get("_compliance_score", 100.0),
        compliance_violations=data.get("compliance_violations", []),
        satisfaction_score=data.get("satisfaction_score", 0.0),
        sentiment_trend=data.get("sentiment_trend", []),
        highlights=data.get("highlights", []),
        improvement_suggestions=data.get("improvement_suggestions", []),
        risk_flags=data.get("risk_flags", []),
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
        logger.error("质检分析 JSON 解析失败: %s\n原始内容: %s", e, raw[:500])
        return {}
