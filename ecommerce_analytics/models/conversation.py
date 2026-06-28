import json
from datetime import datetime
from enum import Enum

from sqlalchemy import String, Text, DateTime, Integer, ForeignKey, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class Platform(str, Enum):
    TAOBAO = "taobao"
    JD = "jd"
    PINDUODUO = "pinduoduo"
    DOUYIN = "douyin"
    SELF_OWNED = "self_owned"
    OTHER = "other"


class ConversationStatus(str, Enum):
    ACTIVE = "active"
    CLOSED = "closed"
    PENDING = "pending"


class SenderType(str, Enum):
    CUSTOMER = "customer"
    AGENT = "agent"
    BOT = "bot"


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    platform: Mapped[str] = mapped_column(String(32), default=Platform.OTHER)
    customer_id: Mapped[str] = mapped_column(String(64), index=True)
    customer_name: Mapped[str | None] = mapped_column(String(128))
    agent_id: Mapped[str | None] = mapped_column(String(64), index=True)
    agent_name: Mapped[str | None] = mapped_column(String(128))
    product_category: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default=ConversationStatus.CLOSED)
    start_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    end_time: Mapped[datetime | None] = mapped_column(DateTime)
    order_id: Mapped[str | None] = mapped_column(String(64))

    messages: Mapped[list["Message"]] = relationship(
        "Message", back_populates="conversation", order_by="Message.timestamp"
    )
    opportunity: Mapped["OpportunityAnalysis | None"] = relationship(
        "OpportunityAnalysis", back_populates="conversation", uselist=False
    )
    quality: Mapped["QualityInspection | None"] = relationship(
        "QualityInspection", back_populates="conversation", uselist=False
    )

    @property
    def duration_minutes(self) -> float | None:
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds() / 60
        return None

    def to_text_transcript(self) -> str:
        lines = []
        for msg in self.messages:
            role = {"customer": "客户", "agent": "客服", "bot": "机器人"}.get(
                msg.sender_type, msg.sender_type
            )
            lines.append(f"[{msg.timestamp.strftime('%H:%M:%S')}] {role}: {msg.content}")
        return "\n".join(lines)


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.conversation_id"), index=True
    )
    sender_type: Mapped[str] = mapped_column(String(16))
    sender_id: Mapped[str | None] = mapped_column(String(64))
    content: Mapped[str] = mapped_column(Text)
    message_type: Mapped[str] = mapped_column(String(32), default="text")
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    response_time_seconds: Mapped[float | None] = mapped_column(Float)

    conversation: Mapped["Conversation"] = relationship(
        "Conversation", back_populates="messages"
    )
