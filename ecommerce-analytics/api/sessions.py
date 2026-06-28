import uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException, status
from models.session import Session, SessionCreate, SessionStatus, BatchSessionCreate

router = APIRouter(prefix="/sessions", tags=["会话管理"])

# In-memory store for demo. Replace with a real DB in production.
_sessions: dict[str, Session] = {}


@router.post("/", response_model=Session, status_code=status.HTTP_201_CREATED)
def create_session(body: SessionCreate) -> Session:
    """上传一条客服会话记录。"""
    if body.session_id in _sessions:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"会话 {body.session_id} 已存在",
        )
    now = datetime.utcnow()
    session = Session(
        **body.model_dump(),
        id=str(uuid.uuid4()),
        status=SessionStatus.pending,
        created_at=now,
        updated_at=now,
    )
    _sessions[session.session_id] = session
    return session


@router.post("/batch", response_model=list[Session], status_code=status.HTTP_201_CREATED)
def create_sessions_batch(body: BatchSessionCreate) -> list[Session]:
    """批量上传客服会话记录（最多100条）。"""
    created: list[Session] = []
    for item in body.sessions:
        if item.session_id in _sessions:
            continue  # skip duplicates silently
        now = datetime.utcnow()
        session = Session(
            **item.model_dump(),
            id=str(uuid.uuid4()),
            status=SessionStatus.pending,
            created_at=now,
            updated_at=now,
        )
        _sessions[session.session_id] = session
        created.append(session)
    return created


@router.get("/", response_model=list[Session])
def list_sessions(
    shop_id: str | None = None,
    agent_id: str | None = None,
    status: SessionStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Session]:
    """查询会话列表，支持按店铺、客服、状态过滤。"""
    results = list(_sessions.values())
    if shop_id:
        results = [s for s in results if s.shop_id == shop_id]
    if agent_id:
        results = [s for s in results if s.agent_id == agent_id]
    if status:
        results = [s for s in results if s.status == status]
    return results[offset: offset + limit]


@router.get("/{session_id}", response_model=Session)
def get_session(session_id: str) -> Session:
    """获取单条会话详情。"""
    session = _sessions.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"会话 {session_id} 不存在")
    return session


def get_session_store() -> dict[str, Session]:
    return _sessions
