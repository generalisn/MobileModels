import json
from datetime import timedelta
import anthropic
from models.session import Session
from models.analysis import (
    QualityAnalysis, QualityLevel,
    AttitudeScore, ResponseSpeedAnalysis, ComplianceCheck,
    ProhibitedWordDetection, ResolutionAnalysis, SatisfactionPrediction,
)
from config import settings

_SCHEMA = {
    "type": "object",
    "required": [
        "overall_score", "attitude_score", "response_speed",
        "compliance", "prohibited_words_detected", "resolution",
        "satisfaction_prediction", "improvement_suggestions",
    ],
    "properties": {
        "overall_score": {"type": "number"},
        "attitude_score": {
            "type": "object",
            "required": ["score", "politeness", "empathy", "patience", "issues"],
            "properties": {
                "score": {"type": "number"},
                "politeness": {"type": "number"},
                "empathy": {"type": "number"},
                "patience": {"type": "number"},
                "issues": {"type": "array", "items": {"type": "string"}},
            },
        },
        "response_speed": {
            "type": "object",
            "required": ["avg_response_seconds", "max_response_seconds",
                         "slow_responses", "speed_score", "note"],
            "properties": {
                "avg_response_seconds": {"type": ["number", "null"]},
                "max_response_seconds": {"type": ["number", "null"]},
                "slow_responses": {"type": "integer"},
                "speed_score": {"type": "number"},
                "note": {"type": "string"},
            },
        },
        "compliance": {
            "type": "object",
            "required": ["script_compliance_rate", "opening_greeting",
                         "closing_farewell", "solution_provided", "violations"],
            "properties": {
                "script_compliance_rate": {"type": "number"},
                "opening_greeting": {"type": "boolean"},
                "closing_farewell": {"type": "boolean"},
                "solution_provided": {"type": "boolean"},
                "violations": {"type": "array", "items": {"type": "string"}},
            },
        },
        "prohibited_words_detected": {
            "type": "object",
            "required": ["detected", "words_found", "occurrences", "severity"],
            "properties": {
                "detected": {"type": "boolean"},
                "words_found": {"type": "array", "items": {"type": "string"}},
                "occurrences": {"type": "integer"},
                "severity": {"type": "string"},
            },
        },
        "resolution": {
            "type": "object",
            "required": ["issue_identified", "issue_resolved",
                         "resolution_summary", "escalation_needed"],
            "properties": {
                "issue_identified": {"type": "boolean"},
                "issue_resolved": {"type": "boolean"},
                "resolution_summary": {"type": "string"},
                "escalation_needed": {"type": "boolean"},
            },
        },
        "satisfaction_prediction": {
            "type": "object",
            "required": ["predicted_score", "confidence", "risk_factors", "positive_factors"],
            "properties": {
                "predicted_score": {"type": "number"},
                "confidence": {"type": "number"},
                "risk_factors": {"type": "array", "items": {"type": "string"}},
                "positive_factors": {"type": "array", "items": {"type": "string"}},
            },
        },
        "improvement_suggestions": {"type": "array", "items": {"type": "string"}},
    },
}

_SYSTEM_PROMPT = """你是一位专业的电商客服质检专家，负责对客服会话进行全面质量评估。

评分维度（综合评分0-100）：
1. 服务态度（权重30%）：礼貌用语、同理心表达、耐心程度（各0-100分）
2. 响应速度（权重20%）：如有时间戳则计算实际响应时间；无时间戳时根据内容推断并在note说明（0-100分）
3. 话术合规（权重25%）：开场/结束语规范、解决方案提供、违规话术检测
4. 问题解决（权重15%）：是否识别并解决客户问题
5. 违禁词检测：严重性分级 none/low/medium/high
6. 客户满意度预测（1-5星）：综合评估后预测

违禁词参考（以实际会话中出现为准）：{prohibited_words}

请严格按照JSON Schema输出，综合评分请客观准确。"""


def _compute_response_times(session: Session) -> dict:
    """Calculate actual response times when timestamps are available."""
    times = []
    msgs = session.messages
    for i in range(1, len(msgs)):
        prev, curr = msgs[i - 1], msgs[i]
        if (curr.role == "agent" and prev.role == "customer"
                and curr.timestamp and prev.timestamp):
            delta = (curr.timestamp - prev.timestamp).total_seconds()
            if 0 < delta < 3600:
                times.append(delta)
    if not times:
        return {}
    return {
        "avg": round(sum(times) / len(times), 1),
        "max": round(max(times), 1),
        "slow": sum(1 for t in times if t > 60),
    }


def _build_conversation_text(session: Session) -> str:
    lines = []
    for msg in session.messages:
        role_label = "买家" if msg.role == "customer" else "客服"
        ts = f"[{msg.timestamp.strftime('%H:%M:%S')}] " if msg.timestamp else ""
        lines.append(f"{ts}{role_label}：{msg.content}")
    return "\n".join(lines)


def _determine_quality_level(score: float) -> QualityLevel:
    if score >= 90:
        return QualityLevel.excellent
    if score >= 75:
        return QualityLevel.good
    if score >= 60:
        return QualityLevel.pass_
    return QualityLevel.fail


def analyze_quality(session: Session) -> QualityAnalysis:
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    conversation = _build_conversation_text(session)
    rt = _compute_response_times(session)

    system = _SYSTEM_PROMPT.format(
        prohibited_words="、".join(settings.prohibited_words)
    )

    rt_hint = ""
    if rt:
        rt_hint = (
            f"\n响应时间数据（已预计算，请直接使用）："
            f"平均{rt['avg']}秒，最长{rt['max']}秒，慢响应次数{rt['slow']}次"
        )

    user_content = f"""请对以下电商客服会话进行质检分析。

会话信息：
- 店铺ID：{session.shop_id}
- 客服工号：{session.agent_id}
- 商品类目：{session.product_category or "未知"}{rt_hint}

会话内容：
{conversation}"""

    response = client.messages.create(
        model=settings.model,
        max_tokens=4096,
        thinking={"type": "adaptive"},
        system=system,
        messages=[{"role": "user", "content": user_content}],
        output_config={
            "effort": "high",
            "format": {
                "type": "json_schema",
                "name": "quality_analysis",
                "schema": _SCHEMA,
            },
        },
    )

    raw = json.loads(response.content[-1].text)

    # Merge pre-computed response times if Claude had no timestamps to work with
    rs_raw = raw["response_speed"]
    if rt and rs_raw.get("avg_response_seconds") is None:
        rs_raw["avg_response_seconds"] = rt["avg"]
        rs_raw["max_response_seconds"] = rt["max"]
        rs_raw["slow_responses"] = rt["slow"]

    overall = float(raw["overall_score"])
    pw_raw = raw["prohibited_words_detected"]

    # Hard penalty: if prohibited word found and Claude missed it, enforce
    found_prohibited = [
        w for w in settings.prohibited_words if w in conversation
    ]
    if found_prohibited and not pw_raw["detected"]:
        pw_raw["detected"] = True
        pw_raw["words_found"] = found_prohibited
        pw_raw["occurrences"] = sum(conversation.count(w) for w in found_prohibited)
        pw_raw["severity"] = "high"
        overall = min(overall, 50.0)

    return QualityAnalysis(
        session_id=session.session_id,
        overall_score=overall,
        quality_level=_determine_quality_level(overall),
        attitude_score=AttitudeScore(**raw["attitude_score"]),
        response_speed=ResponseSpeedAnalysis(**rs_raw),
        compliance=ComplianceCheck(**raw["compliance"]),
        prohibited_words=ProhibitedWordDetection(**pw_raw),
        resolution=ResolutionAnalysis(**raw["resolution"]),
        satisfaction_prediction=SatisfactionPrediction(**raw["satisfaction_prediction"]),
        improvement_suggestions=raw["improvement_suggestions"],
    )
