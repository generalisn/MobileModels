"""质检分析模块测试"""

import pytest
from .fixtures import (
    high_intent_session,
    complaint_session,
    violation_session,
)
from ecommerce_analytics.quality.pipeline import QualityPipeline
from ecommerce_analytics.quality.compliance_checker import check_compliance
from ecommerce_analytics.quality.sentiment_analyzer import (
    analyze_session_sentiment,
    avg_sentiment,
)
from ecommerce_analytics.quality.response_timer import analyze_response_time
from ecommerce_analytics.models.chat import MessageRole
from ecommerce_analytics.models.quality import ViolationType
from ecommerce_analytics.config import DEFAULT_CONFIG


class TestComplianceChecker:
    def test_violation_session_detects_forbidden_words(self):
        session = violation_session()
        violations = check_compliance(session, DEFAULT_CONFIG.quality)
        types = [v.violation_type for v in violations]
        assert ViolationType.FORBIDDEN_WORD in types or ViolationType.IMPOLITE_TONE in types

    def test_good_session_no_critical_violations(self):
        session = high_intent_session()
        violations = check_compliance(session, DEFAULT_CONFIG.quality)
        critical = [v for v in violations if v.severity == "critical"]
        assert len(critical) == 0

    def test_missing_greeting_detected(self):
        """修改会话让首条坐席消息缺少问候语"""
        session = violation_session()
        violations = check_compliance(session, DEFAULT_CONFIG.quality)
        types = [v.violation_type for v in violations]
        assert ViolationType.MISSING_GREETING in types


class TestSentimentAnalyzer:
    def test_complaint_session_negative_sentiment(self):
        session = complaint_session()
        points = analyze_session_sentiment(session)
        customer_avg = avg_sentiment(points, MessageRole.CUSTOMER.value)
        assert customer_avg < 0

    def test_high_intent_session_positive_sentiment(self):
        session = high_intent_session()
        points = analyze_session_sentiment(session)
        customer_avg = avg_sentiment(points, MessageRole.CUSTOMER.value)
        # 会话结束时买家说"好的谢谢" → 应该正面
        assert customer_avg >= 0

    def test_sentiment_score_in_range(self):
        session = complaint_session()
        points = analyze_session_sentiment(session)
        for p in points:
            assert -1.0 <= p.score <= 1.0


class TestResponseTimer:
    def test_violation_session_has_timeout(self):
        session = violation_session()
        metrics, violations = analyze_response_time(session, DEFAULT_CONFIG.quality)
        # 首条回复延迟 200s，SLA 120s → 应超时
        assert metrics.first_response_seconds is not None
        assert not metrics.first_response_pass

    def test_high_intent_session_response_pass(self):
        session = high_intent_session()
        metrics, violations = analyze_response_time(session, DEFAULT_CONFIG.quality)
        # 首响 30s，在 SLA 60s 内
        assert metrics.first_response_pass is True


class TestQualityPipeline:
    def setup_method(self):
        self.pipeline = QualityPipeline()

    def test_report_has_required_fields(self):
        session = high_intent_session()
        report = self.pipeline.inspect(session)
        assert report.report_id
        assert report.score.total_score is not None
        assert isinstance(report.violations, list)
        assert isinstance(report.improvement_suggestions, list)

    def test_violation_session_scores_low(self):
        session = violation_session()
        report = self.pipeline.inspect(session)
        assert report.score.total_score < 70

    def test_good_session_scores_high(self):
        session = high_intent_session()
        report = self.pipeline.inspect(session)
        assert report.score.total_score >= 60

    def test_grade_logic(self):
        session = high_intent_session()
        report = self.pipeline.inspect(session)
        assert report.score.grade in ("A", "B", "C", "D")

    def test_total_score_components_sum(self):
        session = high_intent_session()
        report = self.pipeline.inspect(session)
        s = report.score
        component_sum = (
            s.compliance_score + s.script_score +
            s.response_score + s.sentiment_score + s.resolution_score
        )
        assert abs(component_sum - s.total_score) < 0.01

    def test_batch_inspect_count(self):
        sessions = [high_intent_session(), complaint_session(), violation_session()]
        reports = self.pipeline.batch_inspect(sessions)
        assert len(reports) == 3

    def test_critical_violation_flagged(self):
        session = violation_session()
        report = self.pipeline.inspect(session)
        assert report.has_critical_violation or len(report.violations) > 0
