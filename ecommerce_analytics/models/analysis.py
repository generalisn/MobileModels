import json
from datetime import datetime
from enum import Enum

from sqlalchemy import String, Text, DateTime, Integer, Float, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class OpportunityType(str, Enum):
    PURCHASE_INTENT = "purchase_intent"        # 购买意向
    UPGRADE = "upgrade"                         # 升级换购
    CROSS_SELL = "cross_sell"                  # 交叉销售
    REPURCHASE = "repurchase"                  # 复购
    COMPLAINT_CONVERSION = "complaint_conversion"  # 投诉转化
    CONSULTATION = "consultation"              # 纯咨询（低价值）
    NONE = "none"                              # 无商机


class UrgencyLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class QCGrade(str, Enum):
    A = "A"   # 90-100 优秀
    B = "B"   # 75-89  良好
    C = "C"   # 60-74  一般
    D = "D"   # 0-59   不合格


class OpportunityAnalysis(Base):
    __tablename__ = "opportunity_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id"), unique=True, index=True
    )
    opportunity_type: Mapped[str] = mapped_column(String(32), default=OpportunityType.NONE)
    opportunity_score: Mapped[float] = mapped_column(Float, default=0.0)  # 0-100
    urgency_level: Mapped[str] = mapped_column(String(16), default=UrgencyLevel.LOW)

    # JSON 序列化存储
    product_interests: Mapped[str] = mapped_column(Text, default="[]")   # list[str]
    budget_range: Mapped[str | None] = mapped_column(String(128))        # "1000-2000元"
    key_signals: Mapped[str] = mapped_column(Text, default="[]")         # list[str]
    recommended_actions: Mapped[str] = mapped_column(Text, default="[]") # list[str]

    follow_up_required: Mapped[bool] = mapped_column(Boolean, default=False)
    follow_up_deadline: Mapped[str | None] = mapped_column(String(64))
    summary: Mapped[str | None] = mapped_column(Text)

    analyzed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversation: Mapped["Conversation"] = relationship(
        "Conversation", back_populates="opportunity"
    )

    def get_product_interests(self) -> list[str]:
        return json.loads(self.product_interests)

    def get_key_signals(self) -> list[str]:
        return json.loads(self.key_signals)

    def get_recommended_actions(self) -> list[str]:
        return json.loads(self.recommended_actions)


class QualityInspection(Base):
    __tablename__ = "quality_inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id"), unique=True, index=True
    )
    agent_id: Mapped[str | None] = mapped_column(String(64), index=True)

    # 分项评分 (0-100)
    score_response_time: Mapped[float] = mapped_column(Float, default=0.0)   # 响应时效
    score_attitude: Mapped[float] = mapped_column(Float, default=0.0)        # 服务态度
    score_professionalism: Mapped[float] = mapped_column(Float, default=0.0) # 专业能力
    score_compliance: Mapped[float] = mapped_column(Float, default=0.0)      # 合规规范
    score_resolution: Mapped[float] = mapped_column(Float, default=0.0)      # 问题解决

    total_score: Mapped[float] = mapped_column(Float, default=0.0)
    grade: Mapped[str] = mapped_column(String(2), default=QCGrade.C)

    # JSON 序列化存储
    violations: Mapped[str] = mapped_column(Text, default="[]")             # list[dict]
    forbidden_words_found: Mapped[str] = mapped_column(Text, default="[]")  # list[str]
    highlights: Mapped[str] = mapped_column(Text, default="[]")             # list[str] 亮点
    improvement_suggestions: Mapped[str] = mapped_column(Text, default="[]") # list[str]

    avg_response_time_seconds: Mapped[float | None] = mapped_column(Float)
    customer_sentiment: Mapped[str | None] = mapped_column(String(32))  # positive/neutral/negative
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    review_summary: Mapped[str | None] = mapped_column(Text)

    inspected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversation: Mapped["Conversation"] = relationship(
        "Conversation", back_populates="quality"
    )

    def get_violations(self) -> list[dict]:
        return json.loads(self.violations)

    def get_forbidden_words_found(self) -> list[str]:
        return json.loads(self.forbidden_words_found)

    def get_highlights(self) -> list[str]:
        return json.loads(self.highlights)

    def get_improvement_suggestions(self) -> list[str]:
        return json.loads(self.improvement_suggestions)
