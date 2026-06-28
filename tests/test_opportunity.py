"""商机挖掘模块测试"""

import pytest
from .fixtures import (
    high_intent_session,
    price_comparison_session,
    complaint_session,
)
from ecommerce_analytics.opportunity.intent_classifier import classify_intents
from ecommerce_analytics.opportunity.pipeline import OpportunityPipeline
from ecommerce_analytics.models.opportunity import IntentType, OpportunityLevel
from ecommerce_analytics.config import DEFAULT_CONFIG


class TestIntentClassifier:
    def test_high_purchase_intent(self):
        session = high_intent_session()
        signals = classify_intents(session, DEFAULT_CONFIG.opportunity)
        intents = [s.intent_type for s in signals]
        assert IntentType.PURCHASE in intents

    def test_purchase_confidence_above_threshold(self):
        session = high_intent_session()
        signals = classify_intents(session, DEFAULT_CONFIG.opportunity)
        purchase = next(s for s in signals if s.intent_type == IntentType.PURCHASE)
        assert purchase.confidence >= 0.80

    def test_price_comparison_detected(self):
        session = price_comparison_session()
        signals = classify_intents(session, DEFAULT_CONFIG.opportunity)
        intents = [s.intent_type for s in signals]
        assert IntentType.COMPARISON in intents or IntentType.PRICE_INQUIRY in intents

    def test_complaint_detected(self):
        session = complaint_session()
        signals = classify_intents(session, DEFAULT_CONFIG.opportunity)
        intents = [s.intent_type for s in signals]
        assert IntentType.COMPLAINT in intents

    def test_complaint_high_confidence(self):
        session = complaint_session()
        signals = classify_intents(session, DEFAULT_CONFIG.opportunity)
        complaint = next((s for s in signals if s.intent_type == IntentType.COMPLAINT), None)
        assert complaint is not None and complaint.confidence >= 0.85

    def test_signals_sorted_by_confidence(self):
        session = high_intent_session()
        signals = classify_intents(session, DEFAULT_CONFIG.opportunity)
        confidences = [s.confidence for s in signals]
        assert confidences == sorted(confidences, reverse=True)


class TestOpportunityPipeline:
    def setup_method(self):
        self.pipeline = OpportunityPipeline()

    def test_high_intent_session_scores_high(self):
        session = high_intent_session()
        opp = self.pipeline.analyze(session)
        assert opp.level == OpportunityLevel.HIGH
        assert opp.score >= DEFAULT_CONFIG.opportunity.high_value_threshold

    def test_price_comparison_medium_or_high(self):
        session = price_comparison_session()
        opp = self.pipeline.analyze(session)
        assert opp.level in (OpportunityLevel.HIGH, OpportunityLevel.MEDIUM)

    def test_opportunity_has_followup_suggestion(self):
        session = high_intent_session()
        opp = self.pipeline.analyze(session)
        assert len(opp.followup_suggestion) > 10

    def test_score_breakdown_keys(self):
        session = high_intent_session()
        opp = self.pipeline.analyze(session)
        assert "total" in opp.score_breakdown
        assert "purchase_intent" in opp.score_breakdown

    def test_score_within_range(self):
        for session in [high_intent_session(), price_comparison_session(), complaint_session()]:
            opp = self.pipeline.analyze(session)
            assert 0.0 <= opp.score <= 1.0

    def test_batch_analyze_returns_all(self):
        sessions = [high_intent_session(), price_comparison_session()]
        results = self.pipeline.batch_analyze(sessions)
        assert len(results) == 2

    def test_opportunity_id_unique(self):
        sessions = [high_intent_session(), high_intent_session()]
        opps = self.pipeline.batch_analyze(sessions)
        ids = [o.opportunity_id for o in opps]
        assert ids[0] != ids[1]
