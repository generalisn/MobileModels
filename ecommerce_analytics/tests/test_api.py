"""
集成测试：覆盖会话提交、分析触发、看板查询的完整链路。
使用 httpx + pytest-asyncio 驱动，不依赖真实 Anthropic API（使用 mock）。
"""
import json
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from database.db import Base, get_db
from main import app

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"
test_engine = create_async_engine(TEST_DB_URL)
TestSessionLocal = sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


async def override_get_db():
    async with TestSessionLocal() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True, scope="module")
def setup_db():
    import asyncio

    async def _init():
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.get_event_loop().run_until_complete(_init())


MOCK_OPPORTUNITY_JSON = json.dumps({
    "purchase_intent_score": 0.85,
    "intent_level": "high",
    "product_interests": [{"name": "iPhone 15 Pro", "sku": "IP15P-256-BLK", "interest_score": 0.9}],
    "customer_tags": ["高净值", "理性决策"],
    "repurchase_probability": 0.6,
    "upsell_opportunities": [{"product": "Apple Care+", "reason": "保障高价值设备", "estimated_value": 1299.0}],
    "cross_sell_opportunities": [{"product": "MagSafe 充电器", "reason": "配套使用"}],
    "pain_points": ["担心续航"],
    "decision_blockers": ["价格偏高"],
    "recommended_actions": [{"action": "发送限时优惠券", "priority": "high", "timing": "immediate"}],
    "summary": "客户对 iPhone 15 Pro 高度感兴趣，主要顾虑为价格，建议立即发优惠券促单",
})

MOCK_QUALITY_JSON = json.dumps({
    "first_response_seconds": 45,
    "avg_response_seconds": 30.5,
    "resolution_status": "resolved",
    "attitude_score": 92.0,
    "compliance_violations": [],
    "satisfaction_score": 88.0,
    "sentiment_trend": [
        {"turn": 1, "sentiment": 0.1, "label": "neutral"},
        {"turn": 2, "sentiment": 0.7, "label": "positive"},
    ],
    "highlights": ["主动告知活动信息", "耐心解答产品对比"],
    "improvement_suggestions": ["可主动询问客户预算区间"],
    "risk_flags": [],
    "summary": "服务流程规范，态度积极，成功解决客户疑问，建议继续保持",
})


def make_session_payload(session_id: str = "test-001") -> dict:
    now = datetime.utcnow()
    return {
        "session_id": session_id,
        "shop_id": "shop-001",
        "agent_id": "agent-001",
        "agent_name": "小李",
        "customer_id": "cust-001",
        "platform": "淘宝",
        "session_start": now.isoformat(),
        "session_end": (now + timedelta(minutes=10)).isoformat(),
        "category": "售前",
        "messages": [
            {"role": "customer", "content": "你好，iPhone 15 Pro 还有货吗？", "timestamp": now.isoformat()},
            {"role": "agent", "content": "您好！有的，现货充足，请问您需要哪个颜色？", "timestamp": (now + timedelta(seconds=40)).isoformat()},
            {"role": "customer", "content": "黑色的，256G，现在有优惠吗？", "timestamp": (now + timedelta(seconds=80)).isoformat()},
            {"role": "agent", "content": "黑色256G有！现在活动价6999，还可以用店铺优惠券再减100哦！", "timestamp": (now + timedelta(seconds=110)).isoformat()},
        ],
    }


client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_create_session():
    payload = make_session_payload("test-001")
    r = client.post("/sessions", json=payload)
    assert r.status_code == 201
    data = r.json()
    assert data["session_id"] == "test-001"
    assert data["message_count"] == 4


def test_create_session_duplicate():
    payload = make_session_payload("test-001")
    r = client.post("/sessions", json=payload)
    assert r.status_code == 409


def test_batch_create():
    payloads = [make_session_payload(f"batch-{i}") for i in range(3)]
    r = client.post("/sessions/batch", json={"sessions": payloads})
    assert r.status_code == 200
    data = r.json()
    assert data["created"] == 3
    assert data["skipped"] == 0


@patch("services.opportunity_mining._call_claude", new_callable=AsyncMock)
@patch("services.quality_inspection._call_claude", new_callable=AsyncMock)
def test_manual_analyze(mock_qa, mock_opp):
    mock_opp.return_value = MOCK_OPPORTUNITY_JSON
    mock_qa.return_value = MOCK_QUALITY_JSON

    r = client.post("/sessions/test-001/analyze")
    assert r.status_code == 200
    data = r.json()
    assert data["opportunity_analyzed"] is True
    assert data["quality_analyzed"] is True


@patch("services.opportunity_mining._call_claude", new_callable=AsyncMock)
@patch("services.quality_inspection._call_claude", new_callable=AsyncMock)
def test_get_opportunity(mock_qa, mock_opp):
    mock_opp.return_value = MOCK_OPPORTUNITY_JSON
    mock_qa.return_value = MOCK_QUALITY_JSON

    client.post("/sessions/test-opp/analyze", json=None)
    make_session_payload("test-opp")
    client.post("/sessions", json=make_session_payload("test-opp2"))
    client.post("/sessions/test-opp2/analyze")

    r = client.get("/sessions/test-001/opportunity")
    assert r.status_code in (200, 202)
    if r.status_code == 200:
        data = r.json()
        assert data["intent_level"] == "high"
        assert data["purchase_intent_score"] == 0.85


@patch("services.opportunity_mining._call_claude", new_callable=AsyncMock)
@patch("services.quality_inspection._call_claude", new_callable=AsyncMock)
def test_get_quality(mock_qa, mock_opp):
    mock_opp.return_value = MOCK_OPPORTUNITY_JSON
    mock_qa.return_value = MOCK_QUALITY_JSON

    r = client.get("/sessions/test-001/quality")
    assert r.status_code in (200, 202)
    if r.status_code == 200:
        data = r.json()
        assert data["grade"] in ["A", "B", "C", "D", "E"]
        assert 0 <= data["total_score"] <= 100


def test_dashboard_overview():
    r = client.get("/dashboard/overview?shop_id=shop-001&period=week")
    assert r.status_code == 200
    data = r.json()
    assert "total_sessions" in data
    assert "avg_quality_score" in data


def test_opportunity_funnel():
    r = client.get("/dashboard/opportunities?shop_id=shop-001&period=week")
    assert r.status_code == 200


def test_quality_summary():
    r = client.get("/dashboard/quality?shop_id=shop-001&period=week")
    assert r.status_code == 200


def test_agent_leaderboard():
    r = client.get("/dashboard/agents?shop_id=shop-001&period=week")
    assert r.status_code == 200
    assert isinstance(r.json(), list)
