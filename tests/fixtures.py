"""测试用夹具：构建模拟会话数据"""

from datetime import datetime, timedelta
from ecommerce_analytics.models.chat import ChatSession, ChannelType, Message, MessageRole


def make_message(
    mid: str,
    role: MessageRole,
    content: str,
    offset_seconds: int = 0,
    agent_id: str = None,
) -> Message:
    return Message(
        message_id=mid,
        session_id="test-session",
        role=role,
        content=content,
        timestamp=datetime(2024, 1, 15, 10, 0, 0) + timedelta(seconds=offset_seconds),
        agent_id=agent_id,
        is_recalled=False,
    )


def high_intent_session() -> ChatSession:
    """高购买意向会话：买家明确表示想买，急需发货"""
    messages = [
        make_message("m1", MessageRole.CUSTOMER, "你好，这款手机还有货吗？", 0),
        make_message("m2", MessageRole.AGENT, "您好！欢迎光临，有现货的～", 30, "agent-001"),
        make_message("m3", MessageRole.CUSTOMER, "太好了！我想买一个，最快多久能到？急需用", 60),
        make_message("m4", MessageRole.AGENT, "下单后48小时内发货，预计3天到达～", 90, "agent-001"),
        make_message("m5", MessageRole.CUSTOMER, "好的，怎么付款？支持微信支付吗？", 120),
        make_message("m6", MessageRole.AGENT, "支持微信、支付宝、银行卡付款，感谢您选择我们！", 150, "agent-001"),
        make_message("m7", MessageRole.CUSTOMER, "好的谢谢，我去下单了", 180),
    ]
    return ChatSession(
        session_id="sess-high-intent-001",
        shop_id="shop-001",
        customer_id="cust-001",
        channel=ChannelType.TAOBAO,
        messages=messages,
        started_at=datetime(2024, 1, 15, 10, 0, 0),
        ended_at=datetime(2024, 1, 15, 10, 5, 0),
        agent_id="agent-001",
    )


def price_comparison_session() -> ChatSession:
    """比价会话：买家在多平台比较价格"""
    messages = [
        make_message("m1", MessageRole.CUSTOMER, "你好，这款耳机多少钱？", 0),
        make_message("m2", MessageRole.AGENT, "您好，欢迎！这款耳机售价299元。", 45, "agent-002"),
        make_message("m3", MessageRole.CUSTOMER, "京东上只要269，你们能优惠吗？可以打折吗", 90),
        make_message("m4", MessageRole.AGENT, "我们可以为您申请专属优惠券，优惠20元，实付279元。", 130, "agent-002"),
        make_message("m5", MessageRole.CUSTOMER, "好，那活动价是这个吗？", 160),
        make_message("m6", MessageRole.AGENT, "是的，这是我们为您争取到的最优价格，感谢您的光临！", 190, "agent-002"),
    ]
    return ChatSession(
        session_id="sess-price-comp-001",
        shop_id="shop-001",
        customer_id="cust-002",
        channel=ChannelType.TAOBAO,
        messages=messages,
        started_at=datetime(2024, 1, 15, 11, 0, 0),
        ended_at=datetime(2024, 1, 15, 11, 6, 0),
        agent_id="agent-002",
    )


def complaint_session() -> ChatSession:
    """投诉会话：买家情绪激动，要求退款"""
    messages = [
        make_message("m1", MessageRole.CUSTOMER, "你们卖的是假货！质量太差了，买了两天就坏了！", 0),
        make_message("m2", MessageRole.AGENT, "您好，非常抱歉给您带来了不好的体验，我们立即为您处理！", 20, "agent-003"),
        make_message("m3", MessageRole.CUSTOMER, "我要投诉，要退款！差评！", 45),
        make_message("m4", MessageRole.AGENT, "深表歉意，已为您发起退款申请，48小时内处理完毕。", 60, "agent-003"),
        make_message("m5", MessageRole.CUSTOMER, "我非常不满意，以后再也不买了", 90),
        make_message("m6", MessageRole.AGENT, "非常抱歉，感谢您的反馈，我们会改进，如有需要随时联系。", 110, "agent-003"),
    ]
    return ChatSession(
        session_id="sess-complaint-001",
        shop_id="shop-001",
        customer_id="cust-003",
        channel=ChannelType.TAOBAO,
        messages=messages,
        started_at=datetime(2024, 1, 15, 14, 0, 0),
        ended_at=datetime(2024, 1, 15, 14, 5, 0),
        agent_id="agent-003",
    )


def violation_session() -> ChatSession:
    """违规会话：坐席使用违禁词，响应超时"""
    base = datetime(2024, 1, 15, 15, 0, 0)
    messages = [
        make_message("m1", MessageRole.CUSTOMER, "请问这个产品的尺寸是多少？", 0),
        # 坐席超时 3 分钟才回复，且用了违禁词
        make_message("m2", MessageRole.AGENT, "这个问题你自己看商品详情，我这边不管", 200, "agent-004"),
        make_message("m3", MessageRole.CUSTOMER, "什么态度？", 230),
        make_message("m4", MessageRole.AGENT, "随便你怎么样", 260, "agent-004"),
    ]
    return ChatSession(
        session_id="sess-violation-001",
        shop_id="shop-001",
        customer_id="cust-004",
        channel=ChannelType.TAOBAO,
        messages=messages,
        started_at=base,
        ended_at=base + timedelta(minutes=10),
        agent_id="agent-004",
    )
