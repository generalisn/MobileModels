from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


class MessageRole(str, Enum):
    customer = "customer"
    agent = "agent"
    system = "system"


class ChatMessage(BaseModel):
    role: MessageRole
    content: str
    timestamp: datetime | None = None


class SessionStatus(str, Enum):
    pending = "pending"
    analyzing = "analyzing"
    completed = "completed"
    failed = "failed"


class SessionCreate(BaseModel):
    session_id: str = Field(..., description="业务侧会话唯一ID")
    shop_id: str = Field(..., description="店铺ID")
    agent_id: str = Field(..., description="客服工号")
    customer_id: str = Field(..., description="买家ID（脱敏）")
    messages: list[ChatMessage] = Field(..., min_length=1, description="会话消息列表")
    product_category: str | None = Field(None, description="商品类目")
    session_start: datetime | None = None
    session_end: datetime | None = None


class Session(SessionCreate):
    id: str
    status: SessionStatus = SessionStatus.pending
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class BatchSessionCreate(BaseModel):
    sessions: list[SessionCreate] = Field(..., min_length=1, max_length=100)
