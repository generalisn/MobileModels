"""
将各平台原始聊天数据解析为统一的 Conversation 对象。
支持通用 JSON 格式和阿里/京东标准导出格式。
"""
from __future__ import annotations
import json
import uuid
from datetime import datetime
from typing import Any, Dict, List

from app.models.conversation import (
    Conversation,
    ConversationChannel,
    ConversationStatus,
    Message,
    SenderRole,
)


def _to_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000 if value > 1e10 else value)
    return datetime.fromisoformat(str(value))


def _map_role(raw: str) -> SenderRole:
    raw = raw.lower()
    if raw in ("customer", "buyer", "user", "买家", "消费者"):
        return SenderRole.CUSTOMER
    if raw in ("bot", "robot", "系统", "机器人"):
        return SenderRole.BOT
    return SenderRole.AGENT


def parse_generic_json(data: Dict[str, Any]) -> Conversation:
    """解析通用 JSON 格式会话记录"""
    messages: List[Message] = []
    for raw_msg in data.get("messages", []):
        messages.append(
            Message(
                message_id=str(raw_msg.get("id", uuid.uuid4())),
                sender_role=_map_role(raw_msg.get("role", "agent")),
                sender_id=str(raw_msg.get("sender_id", "")),
                content=str(raw_msg.get("content", "")),
                timestamp=_to_datetime(raw_msg.get("timestamp", datetime.utcnow())),
                is_recalled=bool(raw_msg.get("recalled", False)),
                attachments=raw_msg.get("attachments", []),
            )
        )

    started_at = _to_datetime(data.get("started_at", datetime.utcnow()))
    ended_raw = data.get("ended_at")
    ended_at = _to_datetime(ended_raw) if ended_raw else None

    return Conversation(
        conversation_id=str(data.get("conversation_id", uuid.uuid4())),
        channel=ConversationChannel(data.get("channel", "custom")),
        agent_id=str(data.get("agent_id", "")),
        agent_name=str(data.get("agent_name", "")),
        customer_id=str(data.get("customer_id", "")),
        started_at=started_at,
        ended_at=ended_at,
        status=ConversationStatus(data.get("status", "closed")),
        messages=messages,
        order_id=data.get("order_id"),
        product_ids=data.get("product_ids", []),
        tags=data.get("tags", []),
    )


def parse_json_string(raw: str) -> Conversation:
    return parse_generic_json(json.loads(raw))


def parse_batch(raw_list: List[Dict[str, Any]]) -> List[Conversation]:
    return [parse_generic_json(item) for item in raw_list]
