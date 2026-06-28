"""
Demo script — shows how to use the analytics platform end-to-end
without running the HTTP server.

Run:
    ANTHROPIC_API_KEY=sk-... python -m service_analytics.demo
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta

from .analytics import compute_summary, generate_alerts
from .models import (
    AnalysisReport,
    Conversation,
    ConversationMessage,
    SenderRole,
)
from .opportunity import analyze_opportunity
from .quality import analyze_quality


def _make_conversation(
    cid: str,
    agent_id: str,
    messages: list[tuple[str, SenderRole, int]],  # (content, role, offset_seconds)
    base_time: datetime | None = None,
) -> Conversation:
    base = base_time or datetime(2024, 6, 1, 10, 0, 0)
    msgs = [
        ConversationMessage(
            id=f"{cid}-{i}",
            sender_role=role,
            sender_id="C001" if role == SenderRole.USER else agent_id,
            content=content,
            timestamp=base + timedelta(seconds=offset),
        )
        for i, (content, role, offset) in enumerate(messages)
    ]
    return Conversation(
        conversation_id=cid,
        platform="淘宝",
        channel="im",
        agent_id=agent_id,
        agent_name="张三" if agent_id == "A001" else "李四",
        customer_id=f"U{cid}",
        customer_tier="金牌",
        product_category="手机",
        messages=msgs,
        started_at=base,
        ended_at=base + timedelta(seconds=messages[-1][2] + 30),
    )


SAMPLE_CONVERSATIONS: list[Conversation] = [
    # ── 高意向购买会话 (A级商机) ──────────────────────────────────────────────
    _make_conversation(
        "CONV001", "A001",
        [
            ("你好，请问小米15 Ultra现在什么价格？", SenderRole.USER, 0),
            ("您好！小米15 Ultra目前售价5999元起，欢迎了解。", SenderRole.AGENT, 45),
            ("有没有优惠？我上周看是5799的。", SenderRole.USER, 70),
            ("本月有满减活动，实付最低5699，另外送延保。您需要哪个配色和存储？", SenderRole.AGENT, 105),
            ("黑色16+512，你们能送货多快？我后天要用。", SenderRole.USER, 130),
            ("今天下单明天可达，需要帮您预留库存吗？", SenderRole.AGENT, 160),
            ("好的，先给我发付款链接，我对比下华为Mate70看看。", SenderRole.USER, 200),
            ("明白，我为您整理了对比表，如有疑问随时联系我。", SenderRole.AGENT, 240),
        ],
    ),
    # ── 售后投诉会话（高投诉风险，质检扣分）─────────────────────────────────
    _make_conversation(
        "CONV002", "A001",
        [
            ("我买的手机快递到了，屏幕有划痕！", SenderRole.USER, 0),
            ("您好，请提供订单号。", SenderRole.AGENT, 180),  # 3分钟才回
            ("123456789，都买了多少钱了还有问题，太差了。", SenderRole.USER, 200),
            ("这种情况随便你怎么投诉，我们按流程走。", SenderRole.AGENT, 260),  # 违禁词
            ("你什么态度！我要投诉你！", SenderRole.USER, 280),
            ("您可以联系售后，我这边没有权限处理。", SenderRole.AGENT, 320),
        ],
    ),
    # ── 中意向对比咨询（B级商机）──────────────────────────────────────────────
    _make_conversation(
        "CONV003", "A002",
        [
            ("你们OPPO Find X8 Pro和vivo X200 Pro哪个拍照更好？", SenderRole.USER, 0),
            ("您好！两款都是旗舰机，Find X8 Pro哈苏调色更适合人像，X200 Pro蔡司镜头适合风景。您主要拍哪类？", SenderRole.AGENT, 30),
            ("主要拍孩子，预算6000以内。", SenderRole.USER, 60),
            ("那推荐Find X8 Pro，人像AI优化更强，目前6199有以旧换新补贴，实付约5600。", SenderRole.AGENT, 85),
            ("嗯，我再考虑考虑，想再看看苹果16。", SenderRole.USER, 120),
            ("了解，如有疑问欢迎再咨询，我给您发份对比资料。", SenderRole.AGENT, 145),
        ],
    ),
]


def run_demo() -> None:
    print("=" * 60)
    print("  电商客服智能分析平台 — Demo")
    print("=" * 60)

    reports: list[AnalysisReport] = []

    for conv in SAMPLE_CONVERSATIONS:
        print(f"\n▶ 分析会话: {conv.conversation_id}")

        opp = analyze_opportunity(conv)
        qual = analyze_quality(conv)

        report = AnalysisReport(
            conversation_id=conv.conversation_id,
            opportunity=opp,
            quality=qual,
        )
        reports.append(report)

        print(f"  商机等级: {opp.intent_level.value}  |  商机评分: {opp.opportunity_score:.1f}")
        print(f"  跟进优先级: {opp.follow_up_priority}")
        print(f"  商机摘要: {opp.summary}")
        print(f"  质检评分: {qual.total_score:.1f} ({qual.grade.value})")
        print(f"  投诉风险: {qual.complaint_risk_level.value}")
        print(f"  质检摘要: {qual.summary}")
        if qual.prohibited_word_hits:
            print(f"  ⚠ 违禁词: {[h.word for h in qual.prohibited_word_hits]}")

    # Summary
    print("\n" + "=" * 60)
    print("  汇总统计")
    print("=" * 60)
    summary = compute_summary(
        reports,
        period_start=datetime(2024, 6, 1),
        period_end=datetime(2024, 6, 30),
    )
    print(f"  总会话数: {summary.total_conversations}")
    print(f"  平均质检分: {summary.avg_quality_score}")
    print(f"  高投诉风险: {summary.complaint_risk_high_count}")
    print(f"  违禁词命中: {summary.prohibited_word_hit_count}")
    print(f"  A+B级商机: {summary.high_value_lead_count}")
    print(f"  平均商机分: {summary.avg_opportunity_score}")
    print("\n  商机漏斗:")
    for item in summary.opportunity_funnel:
        print(f"    {item.intent_level.value}级: {item.count}条 ({item.percentage}%)")
    print("\n  客服绩效排名:")
    for ap in summary.agent_performance:
        print(f"    {ap.agent_id}: 质检均分={ap.avg_quality_score}  优秀率={ap.excellent_rate}%")

    # Alerts
    print("\n" + "=" * 60)
    print("  告警列表")
    print("=" * 60)
    alerts = generate_alerts(reports)
    for alert in alerts:
        icon = "🔴" if alert["level"] == "high" else "🟡"
        print(f"  {icon} [{alert['type']}] {alert['message']}")

    print("\nDemo 完成。")


if __name__ == "__main__":
    run_demo()
