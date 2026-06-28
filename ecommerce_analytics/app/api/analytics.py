"""商机挖掘接口"""
from __future__ import annotations
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException

from app.api.conversations import get_store
from app.services.opportunity_mining import OpportunityMiningEngine

router = APIRouter(prefix="/analytics", tags=["商机挖掘"])

_engine = OpportunityMiningEngine()
_opp_store: Dict[str, Any] = {}


def _opp_to_dict(opp: Any) -> Dict:
    return {
        "opportunity_id": opp.opportunity_id,
        "conversation_id": opp.conversation_id,
        "customer_id": opp.customer_id,
        "priority": opp.priority.value,
        "opportunity_score": opp.opportunity_score,
        "follow_up_action": opp.follow_up_action,
        "follow_up_deadline": opp.follow_up_deadline.isoformat() if opp.follow_up_deadline else None,
        "created_at": opp.created_at.isoformat(),
        "competitor_mentions": opp.competitor_mentions,
        "intent_signals": [
            {
                "category": s.category.value,
                "confidence": s.confidence,
                "evidence_text": s.evidence_text,
                "message_id": s.message_id,
                "suggested_action": s.suggested_action,
            }
            for s in opp.intent_signals
        ],
        "customer_profile": {
            "customer_id": opp.customer_profile.customer_id,
            "inferred_budget": opp.customer_profile.inferred_budget,
            "interested_categories": opp.customer_profile.interested_categories,
            "pain_points": opp.customer_profile.pain_points,
            "sensitivity": opp.customer_profile.sensitivity,
        },
    }


@router.post("/mine/{conversation_id}", summary="对单条会话做商机挖掘")
def mine_conversation(conversation_id: str):
    store = get_store()
    conv = store.get(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")
    opp = _engine.analyze(conv)
    if opp is None:
        return {"message": "未检测到商机信号", "conversation_id": conversation_id}
    _opp_store[opp.opportunity_id] = opp
    return _opp_to_dict(opp)


@router.post("/mine/batch", summary="批量商机挖掘")
def mine_batch(conversation_ids: List[str]):
    store = get_store()
    results = []
    no_signal = []
    for cid in conversation_ids:
        conv = store.get(cid)
        if not conv:
            continue
        opp = _engine.analyze(conv)
        if opp:
            _opp_store[opp.opportunity_id] = opp
            results.append(_opp_to_dict(opp))
        else:
            no_signal.append(cid)
    return {
        "total_opportunities": len(results),
        "no_signal_conversations": no_signal,
        "opportunities": results,
    }


@router.get("/opportunities", summary="商机列表")
def list_opportunities(
    priority: str | None = None,
    min_score: float = 0,
    limit: int = 50,
):
    items = list(_opp_store.values())
    if priority:
        items = [o for o in items if o.priority.value == priority]
    items = [o for o in items if o.opportunity_score >= min_score]
    items.sort(key=lambda o: o.opportunity_score, reverse=True)
    items = items[:limit]
    return {
        "total": len(items),
        "items": [_opp_to_dict(o) for o in items],
    }


@router.get("/opportunities/{opportunity_id}", summary="商机详情")
def get_opportunity(opportunity_id: str):
    opp = _opp_store.get(opportunity_id)
    if not opp:
        raise HTTPException(status_code=404, detail="商机记录不存在")
    return _opp_to_dict(opp)


def get_opp_store() -> Dict[str, Any]:
    return _opp_store
