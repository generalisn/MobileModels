from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class SenderRole(str, Enum):
    CUSTOMER = "customer"
    AGENT = "agent"
    BOT = "bot"


class ConversationChannel(str, Enum):
    TAOBAO = "taobao"
    JD = "jd"
    DOUYIN = "douyin"
    PINDUODUO = "pinduoduo"
    WECHAT = "wechat"
    CUSTOM = "custom"


class ConversationStatus(str, Enum):
    OPEN = "open"
    CLOSED = "closed"
    TRANSFERRED = "transferred"
    PENDING = "pending"


@dataclass
class Message:
    message_id: str
    sender_role: SenderRole
    sender_id: str
    content: str
    timestamp: datetime
    is_recalled: bool = False
    attachments: List[str] = field(default_factory=list)


@dataclass
class Conversation:
    conversation_id: str
    channel: ConversationChannel
    agent_id: str
    agent_name: str
    customer_id: str
    started_at: datetime
    ended_at: Optional[datetime]
    status: ConversationStatus
    messages: List[Message]
    order_id: Optional[str] = None
    product_ids: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)

    @property
    def duration_seconds(self) -> Optional[int]:
        if self.ended_at:
            return int((self.ended_at - self.started_at).total_seconds())
        return None

    @property
    def message_count(self) -> int:
        return len(self.messages)

    @property
    def agent_messages(self) -> List[Message]:
        return [m for m in self.messages if m.sender_role == SenderRole.AGENT]

    @property
    def customer_messages(self) -> List[Message]:
        return [m for m in self.messages if m.sender_role == SenderRole.CUSTOMER]

    def first_agent_reply_seconds(self) -> Optional[float]:
        customer_first = next((m for m in self.messages if m.sender_role == SenderRole.CUSTOMER), None)
        agent_first = next((m for m in self.messages if m.sender_role == SenderRole.AGENT), None)
        if customer_first and agent_first:
            delta = (agent_first.timestamp - customer_first.timestamp).total_seconds()
            return max(delta, 0)
        return None
