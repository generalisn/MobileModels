"""核心引擎单元测试"""
import pytest
from datetime import datetime, timedelta
from app.models.conversation import Conversation, ConversationChannel, ConversationStatus, Message, SenderRole
from app.services.opportunity_mining import OpportunityMiningEngine
from app.services.quality_inspection import QualityInspectionEngine
from app.models.analysis import IntentCategory, OpportunityPriority, SentimentLabel, ViolationType


def _make_conversation(messages_spec, conv_id="c001", agent_id="a001"):
    base = datetime(2024, 1, 15, 10, 0, 0)
    messages = []
    for i, (role_str, content, delay) in enumerate(messages_spec):
        role = SenderRole.CUSTOMER if role_str == "customer" else SenderRole.AGENT
        messages.append(Message(
            message_id=f"m{i:03d}",
            sender_role=role,
            sender_id="cust001" if role_str == "customer" else "agent001",
            content=content,
            timestamp=base + timedelta(seconds=delay),
        ))
    return Conversation(
        conversation_id=conv_id,
        channel=ConversationChannel.TAOBAO,
        agent_id=agent_id,
        agent_name="小李",
        customer_id="cust001",
        started_at=base,
        ended_at=base + timedelta(minutes=10),
        status=ConversationStatus.CLOSED,
        messages=messages,
    )


# ── 商机挖掘测试 ──────────────────────────────────────────────────────────────

class TestOpportunityMining:
    engine = OpportunityMiningEngine()

    def test_purchase_intent_detected(self):
        conv = _make_conversation([
            ("customer", "这个我要买，怎么付款？", 0),
            ("agent", "您好，可以直接拍下付款", 10),
        ])
        opp = self.engine.analyze(conv)
        assert opp is not None
        categories = {s.category for s in opp.intent_signals}
        assert IntentCategory.PURCHASE_INTENT in categories

    def test_price_inquiry_detected(self):
        conv = _make_conversation([
            ("customer", "这个多少钱，能便宜点吗，有没有优惠券", 0),
            ("agent", "您好，目前有满减活动", 15),
        ])
        opp = self.engine.analyze(conv)
        assert opp is not None
        categories = {s.category for s in opp.intent_signals}
        assert IntentCategory.PRICE_INQUIRY in categories

    def test_competitor_mention_detected(self):
        conv = _make_conversation([
            ("customer", "拼多多上同款更便宜，你们能不能优惠", 0),
            ("agent", "您好，我们品质有保障", 20),
        ])
        opp = self.engine.analyze(conv)
        assert opp is not None
        assert len(opp.competitor_mentions) > 0
        assert IntentCategory.COMPETITOR_MENTION in {s.category for s in opp.intent_signals}

    def test_no_signal_returns_none(self):
        conv = _make_conversation([
            ("customer", "我的订单什么时候发货", 0),
            ("agent", "您好，预计明天发出", 10),
        ])
        opp = self.engine.analyze(conv)
        assert opp is None

    def test_high_priority_for_purchase_intent(self):
        conv = _make_conversation([
            ("customer", "我要买，今天能发货吗，下单了！", 0),
            ("agent", "没问题，今天下午发货", 5),
        ])
        opp = self.engine.analyze(conv)
        assert opp is not None
        assert opp.priority == OpportunityPriority.HIGH

    def test_budget_extraction(self):
        conv = _make_conversation([
            ("customer", "我预算2000元以内，有没有合适的", 0),
            ("agent", "给您推荐几款", 15),
        ])
        opp = self.engine.analyze(conv)
        assert opp is not None
        assert opp.customer_profile.inferred_budget is not None
        assert "2000" in opp.customer_profile.inferred_budget

    def test_repurchase_signal(self):
        conv = _make_conversation([
            ("customer", "上次买过你们的，还要再买一个", 0),
            ("agent", "欢迎回来，老客户有专属优惠", 8),
        ])
        opp = self.engine.analyze(conv)
        assert opp is not None
        assert IntentCategory.REPURCHASE in {s.category for s in opp.intent_signals}


# ── 质检分析测试 ──────────────────────────────────────────────────────────────

class TestQualityInspection:
    engine = QualityInspectionEngine(response_timeout_seconds=60)

    def test_full_score_conversation(self):
        conv = _make_conversation([
            ("customer", "你好，我想咨询一下", 0),
            ("agent", "您好！我是01号客服，很高兴为您服务，请问有什么可以帮您的？", 5),
            ("customer", "这个产品质量怎么样", 30),
            ("agent", "非常抱歉打扰您，这款产品品质非常好，已经为您安排了详细介绍，如有需要随时告知", 40),
            ("customer", "好的，谢谢", 90),
            ("agent", "感谢您的惠顾，祝您购物愉快，期待再次光临！", 95),
        ])
        report = self.engine.inspect(conv)
        assert report.total_score > 70
        assert report.script_adherence.greeting_correct
        assert report.script_adherence.empathy_expressed

    def test_forbidden_word_detected(self):
        conv = _make_conversation([
            ("customer", "什么时候发货", 0),
            ("agent", "你懂不懂啊，这都不知道", 5),
        ])
        report = self.engine.inspect(conv)
        violation_types = {v.type for v in report.violations}
        assert ViolationType.FORBIDDEN_WORD in violation_types
        assert report.total_score < 80

    def test_slow_response_detected(self):
        conv = _make_conversation([
            ("customer", "请问有货吗", 0),
            ("agent", "有的", 120),  # 超过60秒
        ])
        report = self.engine.inspect(conv)
        assert report.response_time_stats.timeout_count >= 1
        violation_types = {v.type for v in report.violations}
        assert ViolationType.SLOW_RESPONSE in violation_types

    def test_resolution_detected(self):
        conv = _make_conversation([
            ("customer", "我的快递在哪里", 0),
            ("agent", "已经为您查询，明天到达", 10),
            ("customer", "好的谢谢，解决了", 30),
        ])
        report = self.engine.inspect(conv)
        assert report.resolution_achieved

    def test_negative_sentiment_detected(self):
        conv = _make_conversation([
            ("customer", "太差了，骗子，投诉你们", 0),
            ("agent", "非常抱歉给您带来不便", 10),
        ])
        report = self.engine.inspect(conv)
        assert report.sentiment_timeline.customer_overall in (
            SentimentLabel.NEGATIVE, SentimentLabel.VERY_NEGATIVE
        )

    def test_dimension_scores_present(self):
        conv = _make_conversation([
            ("customer", "问题咨询", 0),
            ("agent", "您好，为您解答", 5),
        ])
        report = self.engine.inspect(conv)
        expected_dims = {
            "response_timeliness", "script_adherence",
            "problem_resolution", "service_attitude", "compliance"
        }
        assert expected_dims.issubset(report.dimension_scores.keys())

    def test_score_range(self):
        conv = _make_conversation([
            ("customer", "你好", 0),
            ("agent", "好", 5),
        ])
        report = self.engine.inspect(conv)
        assert 0 <= report.total_score <= 100
