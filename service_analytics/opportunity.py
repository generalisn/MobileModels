"""
Business Opportunity Mining Engine

Combines rule-based pre-processing with LLM analysis to produce
structured OpportunityResult objects from raw Conversation data.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime

import anthropic

from .config import settings
from .models import (
    Conversation,
    IntentLevel,
    OpportunityResult,
    ProductInterest,
    PurchaseStage,
    SenderRole,
)
from .prompts import OPPORTUNITY_SYSTEM, OPPORTUNITY_USER

logger = logging.getLogger(__name__)


def _build_conversation_text(conv: Conversation) -> str:
    """Render messages as a readable transcript for the LLM."""
    lines: list[str] = []
    for msg in sorted(conv.messages, key=lambda m: m.timestamp):
        role_label = {
            SenderRole.USER: "【客户】",
            SenderRole.AGENT: "【客服】",
            SenderRole.BOT: "【机器人】",
        }.get(msg.sender_role, "【未知】")
        ts = msg.timestamp.strftime("%H:%M:%S")
        lines.append(f"{ts} {role_label} {msg.content}")
    return "\n".join(lines)


def _detect_competitors(text: str) -> list[str]:
    """Rule-based competitor brand detection (fast, no LLM needed)."""
    found: list[str] = []
    for brand in settings.competitor_brands:
        if brand in text:
            found.append(brand)
    return list(set(found))


def _parse_llm_response(raw: str, conversation_id: str) -> dict:
    """Extract JSON from LLM output, tolerating markdown code fences."""
    # Strip ```json ... ``` fences if present
    cleaned = re.sub(r"```(?:json)?\s*", "", raw).replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error(
            "Failed to parse LLM JSON for conversation %s: %s\nRaw: %s",
            conversation_id, exc, raw[:500]
        )
        raise ValueError(f"LLM returned invalid JSON: {exc}") from exc


def analyze_opportunity(conv: Conversation) -> OpportunityResult:
    """
    Run business opportunity mining on a single conversation.

    Performs rule-based pre-processing (competitor detection) then
    calls Claude for intent classification and scoring.
    """
    conversation_text = _build_conversation_text(conv)
    full_text = " ".join(m.content for m in conv.messages)

    # Rule-based competitor detection (supplements LLM output)
    rule_competitors = _detect_competitors(full_text)

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    prompt = OPPORTUNITY_USER.format(conversation_text=conversation_text)

    response = client.messages.create(
        model=settings.analysis_model,
        max_tokens=1500,
        system=OPPORTUNITY_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    raw_text = response.content[0].text
    data = _parse_llm_response(raw_text, conv.conversation_id)

    # Merge rule-based competitors with LLM-detected ones
    llm_competitors: list[str] = data.get("competitor_mentions", [])
    merged_competitors = list(set(llm_competitors + rule_competitors))

    products = [
        ProductInterest(
            product_name=p.get("product_name", ""),
            model_or_sku=p.get("model_or_sku"),
            interest_signals=p.get("interest_signals", []),
            price_point_mentioned=p.get("price_point_mentioned"),
        )
        for p in data.get("products_of_interest", [])
    ]

    return OpportunityResult(
        conversation_id=conv.conversation_id,
        intent_level=IntentLevel(data.get("intent_level", "D")),
        purchase_stage=PurchaseStage(data.get("purchase_stage", "awareness")),
        opportunity_score=float(data.get("opportunity_score", 0)),
        products_of_interest=products,
        budget_signals=data.get("budget_signals", []),
        competitor_mentions=merged_competitors,
        price_sensitivity=data.get("price_sensitivity", "unknown"),
        follow_up_priority=data.get("follow_up_priority", "no_action"),
        follow_up_suggestions=data.get("follow_up_suggestions", []),
        key_pain_points=data.get("key_pain_points", []),
        upsell_opportunities=data.get("upsell_opportunities", []),
        summary=data.get("summary", ""),
        analyzed_at=datetime.utcnow(),
    )
