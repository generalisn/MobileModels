from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class MessageRole(str, Enum):
    customer = "customer"
    agent = "agent"
    system = "system"


class Platform(str, Enum):
    taobao = "淘宝"
    jd = "京东"
    pinduoduo = "拼多多"
    douyin = "抖音"
    self_operated = "自营"
    other = "其他"


class SessionCategory(str, Enum):
    pre_sale = "售前"
    in_sale = "售中"
    after_sale = "售后"


class Message(BaseModel):
    role: MessageRole
    content: str
    timestamp: datetime


class SessionCreate(BaseModel):
    session_id: str = Field(..., description="会话唯一ID")
    shop_id: str = Field(..., description="店铺ID")
    agent_id: str = Field(..., description="客服ID")
    agent_name: Optional[str] = Field(None, description="客服姓名")
    customer_id: str = Field(..., description="客户ID")
    platform: Platform = Field(Platform.other, description="平台来源")
    session_start: datetime = Field(..., description="会话开始时间")
    session_end: Optional[datetime] = Field(None, description="会话结束时间")
    messages: list[Message] = Field(..., min_length=1, description="对话消息列表")
    category: Optional[SessionCategory] = Field(None, description="会话分类")
    order_id: Optional[str] = Field(None, description="关联订单号")


class SessionBatchCreate(BaseModel):
    sessions: list[SessionCreate] = Field(..., min_length=1, max_length=100)


class SessionResponse(BaseModel):
    session_id: str
    shop_id: str
    agent_id: str
    agent_name: Optional[str]
    customer_id: str
    platform: str
    session_start: datetime
    session_end: Optional[datetime]
    category: Optional[str]
    order_id: Optional[str]
    message_count: int
    created_at: datetime

    class Config:
        from_attributes = True
