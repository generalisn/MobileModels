from datetime import datetime
from sqlalchemy import (
    Column, String, Float, Integer, Text, DateTime, JSON, Boolean, ForeignKey
)
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker

from config import settings

engine = create_async_engine(settings.database_url, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(String, primary_key=True)
    shop_id = Column(String, nullable=False, index=True)
    agent_id = Column(String, nullable=False, index=True)
    agent_name = Column(String)
    customer_id = Column(String, nullable=False, index=True)
    platform = Column(String)                    # 淘宝/京东/拼多多/抖音/自营
    session_start = Column(DateTime, nullable=False)
    session_end = Column(DateTime)
    messages = Column(JSON, nullable=False)      # [{role, content, timestamp}]
    category = Column(String)                    # 售前/售中/售后
    order_id = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

    opportunity = relationship("OpportunityResult", back_populates="session", uselist=False)
    quality = relationship("QualityResult", back_populates="session", uselist=False)


class OpportunityResult(Base):
    __tablename__ = "opportunity_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String, ForeignKey("chat_sessions.id"), unique=True, nullable=False)
    purchase_intent_score = Column(Float)        # 0-1 购买意向评分
    intent_level = Column(String)                # high/medium/low
    product_interests = Column(JSON)             # [{name, sku, interest_score}]
    customer_tags = Column(JSON)                 # [价格敏感/冲动消费/比价型/忠诚用户...]
    repurchase_probability = Column(Float)       # 复购概率
    upsell_opportunities = Column(JSON)          # 向上销售机会
    cross_sell_opportunities = Column(JSON)      # 交叉销售机会
    pain_points = Column(JSON)                   # 客户痛点
    decision_blockers = Column(JSON)             # 决策障碍
    recommended_actions = Column(JSON)           # 建议跟进动作
    summary = Column(Text)
    analyzed_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("ChatSession", back_populates="opportunity")


class QualityResult(Base):
    __tablename__ = "quality_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String, ForeignKey("chat_sessions.id"), unique=True, nullable=False)
    total_score = Column(Float)                  # 综合质检评分 0-100
    first_response_seconds = Column(Integer)     # 首响时长（秒）
    first_response_score = Column(Float)         # 首响得分
    avg_response_seconds = Column(Float)         # 平均响应时长
    resolution_status = Column(String)           # resolved/partial/unresolved
    resolution_score = Column(Float)             # 解决率得分
    attitude_score = Column(Float)               # 服务态度得分
    compliance_score = Column(Float)             # 合规话术得分
    compliance_violations = Column(JSON)         # 违规记录 [{type, content, severity}]
    satisfaction_score = Column(Float)           # 客户满意度得分
    sentiment_trend = Column(JSON)               # 情绪曲线 [{turn, sentiment}]
    highlights = Column(JSON)                    # 优秀话术亮点
    improvement_suggestions = Column(JSON)       # 改进建议
    risk_flags = Column(JSON)                    # 风险标记（投诉风险/差评风险）
    summary = Column(Text)
    analyzed_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("ChatSession", back_populates="quality")


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
