from sqlalchemy import (
    Column, String, Text, Float, Integer, Boolean, DateTime, JSON, ForeignKey, Enum
)
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, relationship
from datetime import datetime
import enum
import uuid

from config.settings import settings


class Base(AsyncAttrs, DeclarativeBase):
    pass


class ConversationStatus(str, enum.Enum):
    pending = "pending"
    analyzing = "analyzing"
    done = "done"
    failed = "failed"


class IntentLevel(str, enum.Enum):
    high = "high"        # 强购买意向
    medium = "medium"    # 中等意向
    low = "low"          # 浏览/询价
    none = "none"        # 无明显意向


class QCResult(str, enum.Enum):
    pass_ = "pass"
    fail = "fail"
    review = "review"    # 需人工复核


def new_uuid() -> str:
    return str(uuid.uuid4())


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String(36), primary_key=True, default=new_uuid)
    external_id = Column(String(128), index=True, nullable=True)   # 来源系统会话ID
    shop_id = Column(String(64), index=True, nullable=True)
    agent_id = Column(String(64), index=True, nullable=True)       # 客服工号
    agent_name = Column(String(64), nullable=True)
    customer_id = Column(String(64), index=True, nullable=True)
    customer_name = Column(String(64), nullable=True)
    platform = Column(String(32), default="unknown")               # 淘宝/京东/拼多多/抖音…
    channel = Column(String(32), default="chat")                   # chat/voice
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    status = Column(Enum(ConversationStatus), default=ConversationStatus.pending)
    raw_text = Column(Text, nullable=True)                          # 原始文本备份
    created_at = Column(DateTime, default=datetime.utcnow)

    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")
    opportunity = relationship("OpportunityAnalysis", back_populates="conversation", uselist=False)
    inspection = relationship("QualityInspection", back_populates="conversation", uselist=False)


class Message(Base):
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=new_uuid)
    conversation_id = Column(String(36), ForeignKey("conversations.id"), nullable=False)
    sequence = Column(Integer, nullable=False)
    role = Column(String(16), nullable=False)    # "customer" | "agent" | "bot"
    content = Column(Text, nullable=False)
    sent_at = Column(DateTime, nullable=True)
    response_seconds = Column(Float, nullable=True)   # 距上一条消息间隔秒数

    conversation = relationship("Conversation", back_populates="messages")


class OpportunityAnalysis(Base):
    """商机挖掘结果"""
    __tablename__ = "opportunity_analyses"

    id = Column(String(36), primary_key=True, default=new_uuid)
    conversation_id = Column(String(36), ForeignKey("conversations.id"), unique=True, nullable=False)

    intent_level = Column(Enum(IntentLevel), default=IntentLevel.none)
    conversion_prob = Column(Float, default=0.0)     # 成单概率 0-1
    interested_products = Column(JSON, default=list) # [{name, model, price_range}]
    price_range = Column(String(64), nullable=True)  # "2000-3000元"
    budget_sensitive = Column(Boolean, default=False)
    competitor_mentions = Column(JSON, default=list) # ["华为", "苹果"]
    follow_up_priority = Column(Integer, default=0)  # 1-5，5最高
    follow_up_action = Column(Text, nullable=True)   # 建议跟进动作
    customer_tags = Column(JSON, default=list)        # ["价格敏感","换机需求","学生党"]
    key_quotes = Column(JSON, default=list)           # 关键话语摘录
    summary = Column(Text, nullable=True)             # AI 总结
    analyzed_at = Column(DateTime, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="opportunity")


class QualityInspection(Base):
    """质检分析结果"""
    __tablename__ = "quality_inspections"

    id = Column(String(36), primary_key=True, default=new_uuid)
    conversation_id = Column(String(36), ForeignKey("conversations.id"), unique=True, nullable=False)

    total_score = Column(Float, default=0.0)          # 总分 0-100
    result = Column(Enum(QCResult), default=QCResult.review)

    # 各维度得分
    score_response_time = Column(Float, default=0.0)   # 响应及时性（20分）
    score_attitude = Column(Float, default=0.0)        # 服务态度（25分）
    score_professionalism = Column(Float, default=0.0) # 专业能力（25分）
    score_compliance = Column(Float, default=0.0)      # 话术合规（20分）
    score_resolution = Column(Float, default=0.0)      # 问题解决（10分）

    # 明细
    avg_response_seconds = Column(Float, nullable=True)
    max_response_seconds = Column(Float, nullable=True)
    forbidden_words_hit = Column(JSON, default=list)   # 命中的违禁词
    required_phrases_hit = Column(JSON, default=list)  # 命中的必要话术
    required_phrases_miss = Column(JSON, default=list) # 缺失的必要话术
    issue_resolved = Column(Boolean, nullable=True)
    customer_sentiment = Column(String(16), nullable=True)  # positive/negative/neutral
    agent_sentiment = Column(String(16), nullable=True)
    deduction_reasons = Column(JSON, default=list)     # 扣分原因列表
    highlights = Column(JSON, default=list)            # 优秀话术摘录
    ai_comment = Column(Text, nullable=True)           # AI 点评
    inspected_at = Column(DateTime, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="inspection")


engine = create_async_engine(settings.database_url, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
