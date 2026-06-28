from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from models.database import ConversationStatus


class MessageIn(BaseModel):
    role: str = Field(..., pattern="^(customer|agent|bot)$")
    content: str
    sent_at: Optional[datetime] = None


class ConversationIn(BaseModel):
    external_id: Optional[str] = None
    shop_id: Optional[str] = None
    agent_id: Optional[str] = None
    agent_name: Optional[str] = None
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    platform: str = "unknown"
    channel: str = "chat"
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    messages: list[MessageIn] = Field(..., min_length=1)


class MessageOut(BaseModel):
    id: str
    sequence: int
    role: str
    content: str
    sent_at: Optional[datetime]
    response_seconds: Optional[float]

    model_config = {"from_attributes": True}


class ConversationOut(BaseModel):
    id: str
    external_id: Optional[str]
    shop_id: Optional[str]
    agent_id: Optional[str]
    agent_name: Optional[str]
    customer_id: Optional[str]
    customer_name: Optional[str]
    platform: str
    channel: str
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    status: ConversationStatus
    created_at: datetime
    messages: list[MessageOut] = []

    model_config = {"from_attributes": True}


class ConversationListItem(BaseModel):
    id: str
    external_id: Optional[str]
    agent_name: Optional[str]
    customer_name: Optional[str]
    platform: str
    status: ConversationStatus
    started_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}
