from datetime import datetime
from sqlalchemy import String, Text, Integer, DateTime, Boolean, JSON, ForeignKey, Float, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from app.database import Base


class OpportunityType(str, enum.Enum):
    UPSELL = "upsell"                    # 增购
    CROSS_SELL = "cross_sell"            # 关联购买
    WIN_BACK = "win_back"                # 流失召回
    REPURCHASE = "repurchase"            # 复购
    HIGH_VALUE = "high_value"            # 高价值客户
    POTENTIAL_RETURN = "potential_return" # 潜在退换货风险


class LeadLevel(str, enum.Enum):
    HOT = "hot"       # 热线索：明确购买意向
    WARM = "warm"     # 温线索：有兴趣但未决策
    COLD = "cold"     # 冷线索：初步接触


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class OpportunityAnalysis(Base):
    """商机挖掘结果"""
    __tablename__ = "opportunity_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), ForeignKey("chat_sessions.id"), unique=True, index=True)

    # 商机判定
    has_opportunity: Mapped[bool] = mapped_column(Boolean, default=False)
    opportunity_types: Mapped[list] = mapped_column(JSON, default=list)    # List[OpportunityType]
    lead_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)    # 0~1

    # 客户意图
    customer_intent: Mapped[str | None] = mapped_column(String(128), nullable=True)  # 核心诉求摘要
    interested_products: Mapped[list] = mapped_column(JSON, default=list)   # 感兴趣的商品
    price_sensitivity: Mapped[str | None] = mapped_column(String(16), nullable=True)  # high/medium/low
    purchase_urgency: Mapped[str | None] = mapped_column(String(16), nullable=True)   # immediate/short_term/long_term

    # 情感与行为
    sentiment_overall: Mapped[str | None] = mapped_column(String(16), nullable=True)  # positive/neutral/negative
    churn_risk: Mapped[str | None] = mapped_column(String(16), nullable=True)         # high/medium/low
    complaint_detected: Mapped[bool] = mapped_column(Boolean, default=False)

    # 跟进建议
    follow_up_action: Mapped[str | None] = mapped_column(Text, nullable=True)   # 推荐跟进动作
    follow_up_priority: Mapped[str | None] = mapped_column(String(16), nullable=True)  # P0/P1/P2
    recommended_products: Mapped[list] = mapped_column(JSON, default=list)      # 推荐商品列表
    suggested_discount: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 建议优惠策略

    # AI 原始输出
    raw_analysis: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    analyzed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped["ChatSession"] = relationship("ChatSession", back_populates="opportunity")


class QualityInspection(Base):
    """质检分析结果"""
    __tablename__ = "quality_inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), ForeignKey("chat_sessions.id"), unique=True, index=True)

    # 总分（0~100）
    total_score: Mapped[float] = mapped_column(Float, default=0.0)
    is_passed: Mapped[bool] = mapped_column(Boolean, default=False)
    grade: Mapped[str | None] = mapped_column(String(4), nullable=True)  # A/B/C/D

    # 五大维度得分（每项满分100）
    score_attitude: Mapped[float] = mapped_column(Float, default=0.0)        # 服务态度
    score_timeliness: Mapped[float] = mapped_column(Float, default=0.0)      # 响应及时性
    score_professionalism: Mapped[float] = mapped_column(Float, default=0.0) # 专业能力
    score_compliance: Mapped[float] = mapped_column(Float, default=0.0)      # 流程规范
    score_resolution: Mapped[float] = mapped_column(Float, default=0.0)      # 问题解决率

    # 响应时效
    first_response_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_response_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_response_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)

    # 合规检测
    has_sensitive_words: Mapped[bool] = mapped_column(Boolean, default=False)
    sensitive_words_found: Mapped[list] = mapped_column(JSON, default=list)
    has_forbidden_content: Mapped[bool] = mapped_column(Boolean, default=False)
    missing_greeting: Mapped[bool] = mapped_column(Boolean, default=False)
    missing_closing: Mapped[bool] = mapped_column(Boolean, default=False)
    missing_solution: Mapped[bool] = mapped_column(Boolean, default=False)

    # 问题解决
    issue_resolved: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    escalated: Mapped[bool] = mapped_column(Boolean, default=False)
    customer_satisfaction: Mapped[str | None] = mapped_column(String(16), nullable=True)  # satisfied/neutral/dissatisfied

    # 亮点与扣分项
    highlights: Mapped[list] = mapped_column(JSON, default=list)    # 正向亮点
    deductions: Mapped[list] = mapped_column(JSON, default=list)    # 扣分项明细

    # 改进建议
    improvement_suggestions: Mapped[list] = mapped_column(JSON, default=list)

    # AI 原始输出
    raw_analysis: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    inspected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped["ChatSession"] = relationship("ChatSession", back_populates="quality")


class AnalysisTask(Base):
    """批量分析任务"""
    __tablename__ = "analysis_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_type: Mapped[str] = mapped_column(String(32))   # opportunity / quality / both
    status: Mapped[str] = mapped_column(String(16), default=TaskStatus.PENDING)
    shop_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    date_from: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    date_to: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    total_sessions: Mapped[int] = mapped_column(Integer, default=0)
    processed_sessions: Mapped[int] = mapped_column(Integer, default=0)
    failed_sessions: Mapped[int] = mapped_column(Integer, default=0)

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
