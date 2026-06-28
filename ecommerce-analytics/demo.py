"""
演示脚本：直接调用服务层，无需启动HTTP服务。
运行前请设置环境变量：export ANTHROPIC_API_KEY=your_key
"""
import os
import sys
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from models.session import Session, ChatMessage, MessageRole, SessionStatus
from services.opportunity import analyze_opportunity
from services.quality import analyze_quality


def build_demo_session() -> Session:
    """构造一个典型的电商客服会话样例。"""
    now = datetime(2024, 1, 15, 14, 0, 0)

    def ts(hour: int, minute: int, second: int = 0):
        return now.replace(hour=hour, minute=minute, second=second)

    messages = [
        ChatMessage(
            role=MessageRole.customer,
            content="你好，请问这款手机还有玫瑰金色吗？",
            timestamp=ts(14, 0, 0),
        ),
        ChatMessage(
            role=MessageRole.agent,
            content="您好，欢迎光临！玫瑰金目前库存充足，请问您需要哪个存储版本呢？",
            timestamp=ts(14, 0, 35),
        ),
        ChatMessage(
            role=MessageRole.customer,
            content="我想要256G的，最近有优惠活动吗？之前看到别家卖3299",
            timestamp=ts(14, 1, 10),
        ),
        ChatMessage(
            role=MessageRole.agent,
            content="256G玫瑰金现价3499元，这周末参加平台活动可以领88元券，"
                    "实付3411元，比同类产品性价比更高哦。",
            timestamp=ts(14, 1, 50),
        ),
        ChatMessage(
            role=MessageRole.customer,
            content="能再便宜点吗？我打算买两台，一台自用一台送朋友",
            timestamp=ts(14, 2, 20),
        ),
        ChatMessage(
            role=MessageRole.agent,
            content="感谢您的大单！两台可以申请团购价，每台再减50元，"
                    "两台共6722元，还包邮送贴膜。这个价格已经是我能申请到的最优惠了。",
            timestamp=ts(14, 2, 55),
        ),
        ChatMessage(
            role=MessageRole.customer,
            content="好的，我考虑一下。快递一般几天到？支持七天无理由吗？",
            timestamp=ts(14, 3, 30),
        ),
        ChatMessage(
            role=MessageRole.agent,
            content="全国顺丰，一般1-3个工作日。支持七天无理由退换货，"
                    "非人为损坏还提供一年保修服务，您可以放心购买。",
            timestamp=ts(14, 3, 58),
        ),
        ChatMessage(
            role=MessageRole.customer,
            content="好，那我和朋友商量一下，应该今天就下单",
            timestamp=ts(14, 4, 30),
        ),
        ChatMessage(
            role=MessageRole.agent,
            content="好的，期待您的下单！有任何问题随时联系我，祝您购物愉快～",
            timestamp=ts(14, 4, 50),
        ),
    ]

    return Session(
        id="demo-001",
        session_id="S2024011500001",
        shop_id="SHOP_XM_001",
        agent_id="AGT_007",
        customer_id="USR_***789",
        product_category="手机数码",
        messages=messages,
        status=SessionStatus.pending,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )


def main():
    print("=" * 60)
    print("  电商客服智能分析平台 - 演示")
    print("=" * 60)

    session = build_demo_session()
    print(f"\n会话ID: {session.session_id}")
    print(f"店铺: {session.shop_id} | 客服: {session.agent_id} | 类目: {session.product_category}")
    print(f"消息数: {len(session.messages)} 条\n")

    # ── 商机挖掘 ──────────────────────────────────────────
    print(">>> 正在进行商机挖掘分析...")
    try:
        opp = analyze_opportunity(session)
        print("\n【商机挖掘结果】")
        print(f"  商机标签:     {opp.tag.value}")
        print(f"  跟进优先级:   {opp.follow_up_priority}/10")
        print(f"  购买意向分:   {opp.purchase_intent.score}/10")
        print(f"  主要顾虑:     {opp.purchase_intent.main_concern}")
        print(f"  提及商品:     {', '.join(opp.product_demand.mentioned_products)}")
        print(f"  价格敏感度:   {opp.price_sensitivity.level}")
        print(f"  预算区间:     {opp.price_sensitivity.budget_range}")
        print(f"  建议动作:     {opp.recommended_action}")
        print("  关键洞察:")
        for insight in opp.key_insights:
            print(f"    · {insight}")
    except Exception as e:
        print(f"  商机分析失败: {e}")

    print()

    # ── 质检分析 ──────────────────────────────────────────
    print(">>> 正在进行质检分析...")
    try:
        qa = analyze_quality(session)
        print("\n【质检分析结果】")
        print(f"  综合评分:     {qa.overall_score:.1f}/100 ({qa.quality_level.value})")
        print(f"  服务态度:     {qa.attitude_score.score:.1f}/100")
        print(f"    礼貌用语:   {qa.attitude_score.politeness:.1f}")
        print(f"    同理心:     {qa.attitude_score.empathy:.1f}")
        print(f"    耐心程度:   {qa.attitude_score.patience:.1f}")
        print(f"  响应速度分:   {qa.response_speed.speed_score:.1f}/100")
        if qa.response_speed.avg_response_seconds:
            print(f"    平均响应:   {qa.response_speed.avg_response_seconds:.1f}秒")
        print(f"  话术合规率:   {qa.compliance.script_compliance_rate:.0%}")
        print(f"    开场问候:   {'✓' if qa.compliance.opening_greeting else '✗'}")
        print(f"    结束语:     {'✓' if qa.compliance.closing_farewell else '✗'}")
        print(f"    提供方案:   {'✓' if qa.compliance.solution_provided else '✗'}")
        print(f"  违禁词检测:   {'发现!' if qa.prohibited_words.detected else '未发现'}")
        print(f"  问题已解决:   {'是' if qa.resolution.issue_resolved else '否'}")
        print(f"  满意度预测:   {qa.satisfaction_prediction.predicted_score:.1f}星 "
              f"(置信度{qa.satisfaction_prediction.confidence:.0%})")
        if qa.improvement_suggestions:
            print("  改进建议:")
            for s in qa.improvement_suggestions:
                print(f"    · {s}")
    except Exception as e:
        print(f"  质检分析失败: {e}")

    print("\n" + "=" * 60)
    print("演示完成")


if __name__ == "__main__":
    main()
