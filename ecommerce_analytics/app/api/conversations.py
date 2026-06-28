"""会话记录接入接口"""
from __future__ import annotations
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.models.conversation import Conversation
from app.services.conversation_parser import parse_generic_json, parse_batch

router = APIRouter(prefix="/conversations", tags=["会话管理"])

# 内存存储（生产环境替换为数据库）
_store: Dict[str, Conversation] = {}


class ConversationIn(BaseModel):
    conversation_id: str
    channel: str = "custom"
    agent_id: str
    agent_name: str
    customer_id: str
    started_at: Any
    ended_at: Any = None
    status: str = "closed"
    messages: List[Dict[str, Any]]
    order_id: str | None = None
    product_ids: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)


@router.post("/ingest", summary="单条会话导入")
def ingest_conversation(payload: ConversationIn):
    conv = parse_generic_json(payload.model_dump())
    _store[conv.conversation_id] = conv
    return {"conversation_id": conv.conversation_id, "message_count": conv.message_count}


@router.post("/ingest/batch", summary="批量会话导入")
def ingest_batch(payload: List[ConversationIn]):
    results = []
    for item in payload:
        conv = parse_generic_json(item.model_dump())
        _store[conv.conversation_id] = conv
        results.append({"conversation_id": conv.conversation_id, "message_count": conv.message_count})
    return {"imported": len(results), "items": results}


@router.get("/{conversation_id}", summary="获取单条会话")
def get_conversation(conversation_id: str):
    conv = _store.get(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {
        "conversation_id": conv.conversation_id,
        "agent_id": conv.agent_id,
        "agent_name": conv.agent_name,
        "customer_id": conv.customer_id,
        "channel": conv.channel,
        "status": conv.status,
        "message_count": conv.message_count,
        "duration_seconds": conv.duration_seconds,
        "started_at": conv.started_at.isoformat(),
        "ended_at": conv.ended_at.isoformat() if conv.ended_at else None,
    }


@router.get("/", summary="会话列表")
def list_conversations(agent_id: str | None = None, limit: int = 50):
    items = list(_store.values())
    if agent_id:
        items = [c for c in items if c.agent_id == agent_id]
    items = items[:limit]
    return {
        "total": len(items),
        "items": [
            {
                "conversation_id": c.conversation_id,
                "agent_name": c.agent_name,
                "customer_id": c.customer_id,
                "channel": c.channel,
                "status": c.status,
                "message_count": c.message_count,
                "started_at": c.started_at.isoformat(),
            }
            for c in items
        ],
    }


def get_store() -> Dict[str, Conversation]:
    """供其他路由访问共享存储"""
    return _store
