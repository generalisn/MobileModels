import json
import uuid
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from aiosqlite import Connection

from database import get_db
from models import ConversationIn, ConversationOut

router = APIRouter(prefix="/conversations", tags=["会话管理"])


@router.post("", response_model=ConversationOut, summary="导入单条会话")
async def create_conversation(body: ConversationIn, db: Connection = Depends(get_db)):
    conv_id = str(uuid.uuid4())
    await db.execute(
        """INSERT INTO conversations
           (id, session_id, agent_id, agent_name, customer_id, channel,
            started_at, ended_at, status, tags)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            conv_id, body.session_id, body.agent_id, body.agent_name,
            body.customer_id, body.channel, body.started_at, body.ended_at,
            body.status, json.dumps(body.tags, ensure_ascii=False),
        ),
    )
    for msg in body.messages:
        await db.execute(
            """INSERT INTO messages (id, conversation_id, role, content, sent_at, response_time_s)
               VALUES (?,?,?,?,?,?)""",
            (str(uuid.uuid4()), conv_id, msg.role, msg.content,
             msg.sent_at, msg.response_time_s),
        )
    await db.commit()
    return await _get_conv(conv_id, db)


@router.post("/batch", summary="批量导入会话（JSON 数组）")
async def batch_create(body: List[ConversationIn], db: Connection = Depends(get_db)):
    ids = []
    for conv in body:
        conv_id = str(uuid.uuid4())
        await db.execute(
            """INSERT INTO conversations
               (id, session_id, agent_id, agent_name, customer_id, channel,
                started_at, ended_at, status, tags)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                conv_id, conv.session_id, conv.agent_id, conv.agent_name,
                conv.customer_id, conv.channel, conv.started_at, conv.ended_at,
                conv.status, json.dumps(conv.tags, ensure_ascii=False),
            ),
        )
        for msg in conv.messages:
            await db.execute(
                """INSERT INTO messages (id, conversation_id, role, content, sent_at, response_time_s)
                   VALUES (?,?,?,?,?,?)""",
                (str(uuid.uuid4()), conv_id, msg.role, msg.content,
                 msg.sent_at, msg.response_time_s),
            )
        ids.append(conv_id)
    await db.commit()
    return {"imported": len(ids), "ids": ids}


@router.get("", summary="查询会话列表")
async def list_conversations(
    agent_id: Optional[str] = None,
    customer_id: Optional[str] = None,
    channel: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(20, le=100),
    offset: int = 0,
    db: Connection = Depends(get_db),
):
    conditions = []
    params = []
    if agent_id:
        conditions.append("agent_id = ?"); params.append(agent_id)
    if customer_id:
        conditions.append("customer_id = ?"); params.append(customer_id)
    if channel:
        conditions.append("channel = ?"); params.append(channel)
    if status:
        conditions.append("status = ?"); params.append(status)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    async with db.execute(
        f"SELECT * FROM conversations {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        params + [limit, offset],
    ) as cur:
        rows = await cur.fetchall()

    async with db.execute(
        f"SELECT COUNT(*) FROM conversations {where}", params
    ) as cur:
        total = (await cur.fetchone())[0]

    return {
        "total": total,
        "data": [_row_to_dict(r) for r in rows],
    }


@router.get("/{conv_id}", summary="获取单条会话详情（含消息）")
async def get_conversation(conv_id: str, db: Connection = Depends(get_db)):
    conv = await _get_conv(conv_id, db)
    async with db.execute(
        "SELECT * FROM messages WHERE conversation_id=? ORDER BY sent_at", (conv_id,)
    ) as cur:
        msgs = [dict(r) for r in await cur.fetchall()]
    return {**conv.model_dump(), "messages": msgs}


@router.delete("/{conv_id}", summary="删除会话")
async def delete_conversation(conv_id: str, db: Connection = Depends(get_db)):
    await db.execute("DELETE FROM messages WHERE conversation_id=?", (conv_id,))
    await db.execute("DELETE FROM conversations WHERE id=?", (conv_id,))
    await db.commit()
    return {"deleted": conv_id}


# ── helpers ───────────────────────────────────────────────────────────────────

async def _get_conv(conv_id: str, db) -> ConversationOut:
    async with db.execute("SELECT * FROM conversations WHERE id=?", (conv_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "会话不存在")
    d = dict(row)
    d["tags"] = json.loads(d.get("tags") or "[]")
    return ConversationOut(**d)


def _row_to_dict(row) -> dict:
    d = dict(row)
    d["tags"] = json.loads(d.get("tags") or "[]")
    return d
