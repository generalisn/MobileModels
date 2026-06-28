import json
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from models.conversation import Conversation, Message, SenderType
from models.analysis import QualityInspection, QCGrade
from services.claude_client import ClaudeClient
from config import settings

SYSTEM_PROMPT = """你是一名电商客服质检专家，负责对客服对话进行全面的质量评估。

请从以下5个维度对对话进行评分（每项0-100分）并给出详细分析：

1. **响应时效**（response_time）：客服响应速度、是否让客户久等
2. **服务态度**（attitude）：用语礼貌、积极主动、耐心程度
3. **专业能力**（professionalism）：产品知识、问题解答准确性、解决方案质量
4. **合规规范**（compliance）：是否遵守服务规范、有无敏感词/违规表达
5. **问题解决**（resolution）：客户问题是否得到有效解决

请返回如下 JSON（不要包含任何其他文字）：
{
  "score_response_time": 85,
  "score_attitude": 90,
  "score_professionalism": 80,
  "score_compliance": 95,
  "score_resolution": 75,
  "violations": [
    {"type": "violation_type", "description": "违规描述", "severity": "high|medium|low", "evidence": "原文引用"}
  ],
  "forbidden_words_found": ["发现的禁用词1"],
  "highlights": ["服务亮点1", "亮点2"],
  "improvement_suggestions": ["改进建议1", "建议2"],
  "customer_sentiment": "positive|neutral|negative",
  "is_resolved": true,
  "review_summary": "质检综合评价（2-3句话）"
}

violation_type 可选值：
- forbidden_word: 使用禁用词/敏感词
- attitude_problem: 服务态度问题
- wrong_info: 提供错误信息
- slow_response: 响应过慢
- unresolved: 问题未解决
- compliance_violation: 违反服务规范"""


def _calculate_total_score(data: dict) -> float:
    weights = {
        "score_response_time": settings.qc_weight_response_time,
        "score_attitude": settings.qc_weight_attitude,
        "score_professionalism": settings.qc_weight_professionalism,
        "score_compliance": settings.qc_weight_compliance,
        "score_resolution": settings.qc_weight_resolution,
    }
    return sum(data.get(k, 0) * w for k, w in weights.items())


def _to_grade(score: float) -> str:
    if score >= 90:
        return QCGrade.A
    if score >= 75:
        return QCGrade.B
    if score >= 60:
        return QCGrade.C
    return QCGrade.D


def _calc_avg_response_time(messages: list[Message]) -> float | None:
    times = []
    prev_customer_ts = None
    for msg in messages:
        if msg.sender_type == SenderType.CUSTOMER:
            prev_customer_ts = msg.timestamp
        elif msg.sender_type == SenderType.AGENT and prev_customer_ts:
            delta = (msg.timestamp - prev_customer_ts).total_seconds()
            if delta >= 0:
                times.append(delta)
            prev_customer_ts = None
    return sum(times) / len(times) if times else None


class QualityInspectionService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.claude = ClaudeClient()

    async def inspect(self, conversation_id: str) -> QualityInspection:
        result = await self.db.execute(
            select(Conversation)
            .where(Conversation.conversation_id == conversation_id)
            .options(selectinload(Conversation.messages))
        )
        conv = result.scalar_one_or_none()
        if conv is None:
            raise ValueError(f"会话 {conversation_id} 不存在")

        existing = await self.db.execute(
            select(QualityInspection)
            .where(QualityInspection.conversation_id == conversation_id)
        )
        qc = existing.scalar_one_or_none()

        transcript = conv.to_text_transcript()
        avg_rt = _calc_avg_response_time(conv.messages)
        data = self._run_inspection(conv, transcript, avg_rt)

        total = _calculate_total_score(data)
        grade = _to_grade(total)

        if qc is None:
            qc = QualityInspection(conversation_id=conversation_id)
            self.db.add(qc)

        qc.agent_id = conv.agent_id
        qc.score_response_time = float(data["score_response_time"])
        qc.score_attitude = float(data["score_attitude"])
        qc.score_professionalism = float(data["score_professionalism"])
        qc.score_compliance = float(data["score_compliance"])
        qc.score_resolution = float(data["score_resolution"])
        qc.total_score = round(total, 2)
        qc.grade = grade
        qc.violations = json.dumps(data.get("violations", []), ensure_ascii=False)
        qc.forbidden_words_found = json.dumps(data.get("forbidden_words_found", []), ensure_ascii=False)
        qc.highlights = json.dumps(data.get("highlights", []), ensure_ascii=False)
        qc.improvement_suggestions = json.dumps(data.get("improvement_suggestions", []), ensure_ascii=False)
        qc.avg_response_time_seconds = avg_rt
        qc.customer_sentiment = data.get("customer_sentiment", "neutral")
        qc.is_resolved = data.get("is_resolved", False)
        qc.review_summary = data.get("review_summary")
        qc.inspected_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(qc)
        return qc

    def _run_inspection(self, conv: Conversation, transcript: str, avg_rt: float | None) -> dict:
        if not self.claude.is_available():
            return self._rule_based_fallback(conv, transcript, avg_rt)

        rt_info = f"{avg_rt:.1f} 秒" if avg_rt else "未知"
        user_prompt = f"""平台：{conv.platform}
品类：{conv.product_category or '未知'}
平均响应时间：{rt_info}
对话时长：{conv.duration_minutes:.1f if conv.duration_minutes else '未知'} 分钟
配置的禁用词列表：{', '.join(settings.forbidden_words)}

对话记录：
{transcript}"""

        return self.claude.analyze(SYSTEM_PROMPT, user_prompt)

    def _rule_based_fallback(self, conv: Conversation, transcript: str, avg_rt: float | None) -> dict:
        """无 API Key 时的规则兜底。"""
        violations = []
        forbidden_found = []

        for word in settings.forbidden_words:
            if word in transcript:
                forbidden_found.append(word)
                violations.append({
                    "type": "forbidden_word",
                    "description": "使用了禁用词：" + word,
                    "severity": "high",
                    "evidence": word,
                })

        score_compliance = max(0, 100 - len(forbidden_found) * 20)

        score_rt = 70
        if avg_rt is not None:
            if avg_rt <= 30:
                score_rt = 95
            elif avg_rt <= 60:
                score_rt = 85
            elif avg_rt <= 120:
                score_rt = 70
            else:
                score_rt = 50
                violations.append({
                    "type": "slow_response",
                    "description": f"平均响应时间 {avg_rt:.0f}s，超过2分钟",
                    "severity": "medium",
                    "evidence": "",
                })

        positive_words = ["感谢", "您好", "请问", "帮您", "非常抱歉", "为您"]
        attitude_bonus = sum(5 for w in positive_words if w in transcript)
        score_attitude = min(100, 65 + attitude_bonus)

        resolve_keywords = ["已为您", "解决了", "处理好了", "好的没问题", "已安排"]
        is_resolved = any(kw in transcript for kw in resolve_keywords)
        score_resolution = 80 if is_resolved else 55

        negative_customer = ["不满意", "很差", "太慢了", "没用", "差评"]
        sentiment = "negative" if any(w in transcript for w in negative_customer) else "neutral"

        return {
            "score_response_time": score_rt,
            "score_attitude": score_attitude,
            "score_professionalism": 70,
            "score_compliance": score_compliance,
            "score_resolution": score_resolution,
            "violations": violations,
            "forbidden_words_found": forbidden_found,
            "highlights": ["请配置 ANTHROPIC_API_KEY 以获得 AI 驱动的精准质检结果"],
            "improvement_suggestions": ["建议接入 Claude API 获取详细改进建议"],
            "customer_sentiment": sentiment,
            "is_resolved": is_resolved,
            "review_summary": "规则引擎初步质检完成，建议配置 ANTHROPIC_API_KEY 获取 AI 深度质检。",
        }
