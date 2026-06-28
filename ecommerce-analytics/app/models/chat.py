from datetime import datetime
from sqlalchemy import String, Text, Integer, DateTime, Boolean, JSON, ForeignKey, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ChatSession(Base):
    """一次完整的客服会话"""
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    platform: Mapped[str] = mapped_column(String(32), index=True)          # 平台：taobao/jd/douyin/...
    shop_id: Mapped[str] = mapped_column(String(64), index=True)           # 店铺ID
    customer_id: Mapped[str] = mapped_column(String(64), index=True)       # 买家ID
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True) # 客服工号
    agent_name: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # 时间维度
    started_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # 会话状态
    status: Mapped[str] = mapped_column(String(16), default="open")        # open/closed/transferred
    category: Mapped[str | None] = mapped_column(String(64), nullable=True) # 咨询类型
    is_analyzed: Mapped[bool] = mapped_column(Boolean, default=False)

    # 订单关联
    order_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    product_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    messages: Mapped[list["ChatMessage"]] = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")
    opportunity: Mapped["OpportunityAnalysis | None"] = relationship("OpportunityAnalysis", back_populates="session", uselist=False)
    quality: Mapped["QualityInspection | None"] = relationship("QualityInspection", back_populates="session", uselist=False)


class ChatMessage(Base):
    """会话中的单条消息"""
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), ForeignKey("chat_sessions.id"), index=True)

    role: Mapped[str] = mapped_column(String(16))         # customer / agent / system
    content: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(String(16), default="text")  # text/image/order
    sent_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    response_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)  # 本条回复距上条的秒数

    # 消息级标注（可选，用于精细化分析）
    sentiment: Mapped[str | None] = mapped_column(String(16), nullable=True)  # positive/neutral/negative
    intent: Mapped[str | None] = mapped_column(String(64), nullable=True)

    session: Mapped["ChatSession"] = relationship("ChatSession", back_populates="messages")
