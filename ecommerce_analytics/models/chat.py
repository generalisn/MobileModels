"""会话与消息数据模型"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class MessageRole(str, Enum):
    CUSTOMER = "customer"   # 用户/买家
    AGENT = "agent"         # 客服坐席
    BOT = "bot"             # 机器人


class ChannelType(str, Enum):
    TAOBAO = "taobao"
    JD = "jd"
    WECHAT = "wechat"
    DOUYIN = "douyin"
    APP = "app"
    WEB = "web"
    OTHER = "other"


@dataclass
class Message:
    message_id: str
    session_id: str
    role: MessageRole
    content: str
    timestamp: datetime
    agent_id: Optional[str] = None      # 坐席ID (role=agent 时有效)
    is_recalled: bool = False           # 是否撤回

    @property
    def char_count(self) -> int:
        return len(self.content)


@dataclass
class ChatSession:
    session_id: str
    shop_id: str                            # 店铺ID
    customer_id: str                        # 买家ID (脱敏)
    channel: ChannelType
    messages: List[Message]
    started_at: datetime
    ended_at: Optional[datetime] = None
    agent_id: Optional[str] = None          # 主责坐席
    order_id: Optional[str] = None          # 关联订单号
    product_ids: List[str] = field(default_factory=list)  # 咨询商品
    tags: List[str] = field(default_factory=list)         # 人工标签

    @property
    def duration_seconds(self) -> Optional[float]:
        if self.ended_at:
            return (self.ended_at - self.started_at).total_seconds()
        return None

    @property
    def customer_messages(self) -> List[Message]:
        return [m for m in self.messages if m.role == MessageRole.CUSTOMER]

    @property
    def agent_messages(self) -> List[Message]:
        return [m for m in self.messages if m.role in (MessageRole.AGENT, MessageRole.BOT)]

    @property
    def message_count(self) -> int:
        return len(self.messages)

    def first_agent_response(self) -> Optional[Message]:
        """首条客服回复消息"""
        for msg in self.messages:
            if msg.role in (MessageRole.AGENT, MessageRole.BOT):
                return msg
        return None

    def first_response_seconds(self) -> Optional[float]:
        """首次响应时长 (秒)"""
        first_customer = next(
            (m for m in self.messages if m.role == MessageRole.CUSTOMER), None
        )
        first_agent = self.first_agent_response()
        if first_customer and first_agent:
            delta = (first_agent.timestamp - first_customer.timestamp).total_seconds()
            return max(delta, 0)
        return None

    def full_text(self, role: Optional[MessageRole] = None) -> str:
        """拼接会话文本，用于分析"""
        msgs = self.messages if role is None else [
            m for m in self.messages if m.role == role
        ]
        return " ".join(m.content for m in msgs if not m.is_recalled)
