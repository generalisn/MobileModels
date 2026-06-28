"""告警引擎：实时触发规则、告警分级"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable, List, Optional

from ..config import AlertConfig, DEFAULT_CONFIG
from ..models.opportunity import Opportunity, OpportunityLevel
from ..models.quality import QualityReport, ViolationType


class AlertLevel(str, Enum):
    CRITICAL = "critical"   # 严重 - 立即人工介入
    HIGH = "high"           # 高   - 5分钟内处理
    MEDIUM = "medium"       # 中   - 30分钟内处理
    LOW = "low"             # 低   - 当日汇总处理


class AlertType(str, Enum):
    HIGH_VALUE_OPPORTUNITY = "high_value_opportunity"       # 高价值商机
    FORBIDDEN_WORD = "forbidden_word"                       # 违禁词
    NEGATIVE_EMOTION = "negative_emotion"                   # 客户负面情绪
    RESPONSE_DELAY = "response_delay"                       # 响应超时
    CRITICAL_VIOLATION = "critical_violation"               # 严重合规违规
    LOW_QUALITY_SCORE = "low_quality_score"                 # 质检低分


@dataclass
class Alert:
    alert_id: str
    alert_type: AlertType
    level: AlertLevel
    session_id: str
    shop_id: str
    agent_id: Optional[str]
    triggered_at: datetime
    title: str
    description: str
    recommended_action: str
    data: dict = field(default_factory=dict)


AlertHandler = Callable[[Alert], None]


class AlertEngine:
    """
    告警引擎：对质检报告和商机结果实时评估，触发告警。

    用法:
        engine = AlertEngine()
        engine.register_handler(lambda a: print(a.title))
        alerts = engine.evaluate_quality(report)
        alerts += engine.evaluate_opportunity(opportunity)
    """

    def __init__(self, config: Optional[AlertConfig] = None) -> None:
        self.config = config or DEFAULT_CONFIG.alert
        self._handlers: List[AlertHandler] = []
        self._alert_counter = 0

    def register_handler(self, handler: AlertHandler) -> None:
        """注册告警回调（可接入短信、钉钉、企业微信等）"""
        self._handlers.append(handler)

    def evaluate_quality(self, report: QualityReport) -> List[Alert]:
        """对质检报告评估，返回触发的告警列表"""
        alerts: List[Alert] = []

        # 1. 违禁词告警
        if self.config.forbidden_word_alert:
            forbidden_viols = [
                v for v in report.violations
                if v.violation_type == ViolationType.FORBIDDEN_WORD
            ]
            if forbidden_viols:
                alerts.append(self._make_alert(
                    alert_type=AlertType.FORBIDDEN_WORD,
                    level=AlertLevel.CRITICAL,
                    session_id=report.session_id,
                    shop_id=report.shop_id,
                    agent_id=report.agent_id,
                    title="【严重】坐席使用违禁词",
                    description=f"坐席 {report.agent_id} 在会话 {report.session_id} 中使用了违禁词："
                                + "、".join(v.description for v in forbidden_viols),
                    action="立即联系坐席，暂停接待并进行合规培训。",
                    data={"violation_count": len(forbidden_viols)},
                ))

        # 2. 客户负面情绪告警
        if report.customer_sentiment_avg < self.config.negative_sentiment_alert:
            alerts.append(self._make_alert(
                alert_type=AlertType.NEGATIVE_EMOTION,
                level=AlertLevel.HIGH,
                session_id=report.session_id,
                shop_id=report.shop_id,
                agent_id=report.agent_id,
                title="【高】客户情绪强烈负面",
                description=(
                    f"会话 {report.session_id} 客户情感均值 {report.customer_sentiment_avg:.2f}，"
                    f"低于阈值 {self.config.negative_sentiment_alert}，存在流失/投诉风险。"
                ),
                action="主管立即接入该会话，主动安抚客户，必要时提供补偿方案。",
                data={"sentiment_score": report.customer_sentiment_avg},
            ))

        # 3. 严重合规违规
        if report.has_critical_violation:
            alerts.append(self._make_alert(
                alert_type=AlertType.CRITICAL_VIOLATION,
                level=AlertLevel.HIGH,
                session_id=report.session_id,
                shop_id=report.shop_id,
                agent_id=report.agent_id,
                title="【高】严重合规违规",
                description=f"会话 {report.session_id} 存在严重合规问题，请立即复查。",
                action="质检主管复核该会话，按规章处理。",
                data={"violations": len(report.violations)},
            ))

        # 4. 质检低分告警
        if report.score.total_score < 60:
            alerts.append(self._make_alert(
                alert_type=AlertType.LOW_QUALITY_SCORE,
                level=AlertLevel.MEDIUM,
                session_id=report.session_id,
                shop_id=report.shop_id,
                agent_id=report.agent_id,
                title="【中】质检评分不合格",
                description=(
                    f"会话 {report.session_id} 质检总分 {report.score.total_score}（<60），"
                    f"等级 {report.score.grade}。"
                ),
                action="坐席改进建议已生成，请同步培训计划。",
                data={"total_score": report.score.total_score},
            ))

        for alert in alerts:
            self._dispatch(alert)
        return alerts

    def evaluate_opportunity(self, opportunity: Opportunity) -> List[Alert]:
        """对商机评估，高价值商机实时通知"""
        alerts: List[Alert] = []

        if opportunity.score >= self.config.opportunity_alert_threshold:
            alerts.append(self._make_alert(
                alert_type=AlertType.HIGH_VALUE_OPPORTUNITY,
                level=AlertLevel.HIGH,
                session_id=opportunity.session_id,
                shop_id=opportunity.shop_id,
                agent_id=None,
                title="【商机】高价值客户，请立即跟进",
                description=(
                    f"会话 {opportunity.session_id} 商机评分 {opportunity.score:.2f}，"
                    f"主意图：{opportunity.primary_intent}。"
                    f"{opportunity.followup_suggestion}"
                ),
                action="建议在10分钟内主动发送优惠或跟进消息。",
                data={
                    "score": opportunity.score,
                    "level": opportunity.level.value,
                    "primary_intent": opportunity.primary_intent.value if opportunity.primary_intent else None,
                    "products": opportunity.interested_products,
                },
            ))

        for alert in alerts:
            self._dispatch(alert)
        return alerts

    def _make_alert(
        self,
        alert_type: AlertType,
        level: AlertLevel,
        session_id: str,
        shop_id: str,
        agent_id: Optional[str],
        title: str,
        description: str,
        action: str,
        data: dict,
    ) -> Alert:
        import uuid
        self._alert_counter += 1
        return Alert(
            alert_id=str(uuid.uuid4()),
            alert_type=alert_type,
            level=level,
            session_id=session_id,
            shop_id=shop_id,
            agent_id=agent_id,
            triggered_at=datetime.now(),
            title=title,
            description=description,
            recommended_action=action,
            data=data,
        )

    def _dispatch(self, alert: Alert) -> None:
        for handler in self._handlers:
            try:
                handler(alert)
            except Exception:
                pass  # 告警分发不影响主流程
