from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class ChatMessageIn(BaseModel):
    role: str = Field(..., pattern="^(customer|agent|system)$")
    content: str
    content_type: str = "text"
    sent_at: datetime
    response_seconds: Optional[float] = None


class ChatSessionCreate(BaseModel):
    id: str
    platform: str = Field(..., description="平台标识：taobao/jd/douyin/pinduoduo/wechat")
    shop_id: str
    customer_id: str
    agent_id: Optional[str] = None
    agent_name: Optional[str] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    status: str = "closed"
    category: Optional[str] = None
    order_id: Optional[str] = None
    product_ids: Optional[list[str]] = None
    messages: list[ChatMessageIn] = Field(..., min_length=1)


class ChatSessionResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    platform: str
    shop_id: str
    customer_id: str
    agent_id: Optional[str]
    agent_name: Optional[str]
    started_at: datetime
    ended_at: Optional[datetime]
    duration_seconds: Optional[int]
    status: str
    category: Optional[str]
    is_analyzed: bool
    order_id: Optional[str]
    message_count: int = 0
    created_at: datetime


class ChatMessageResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    role: str
    content: str
    content_type: str
    sent_at: datetime
    response_seconds: Optional[float]
    sentiment: Optional[str]
    intent: Optional[str]


class ChatSessionDetail(ChatSessionResponse):
    messages: list[ChatMessageResponse] = []


class BulkImportRequest(BaseModel):
    sessions: list[ChatSessionCreate] = Field(..., min_length=1, max_length=500)
    auto_analyze: bool = Field(False, description="导入后是否自动触发分析")


class BulkImportResponse(BaseModel):
    imported: int
    skipped: int
    failed: int
    task_id: Optional[int] = None
    errors: list[str] = []
