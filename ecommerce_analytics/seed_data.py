"""
生成示例数据并写入系统，用于演示和测试。
运行：python seed_data.py
"""
import asyncio
import aiosqlite
import json
import uuid
from database import init_db, DB_PATH
from services.opportunity_miner import mine_opportunities, priority_from_score
from services.quality_inspector import inspect_quality

SAMPLE_CONVERSATIONS = [
    {
        "session_id": "S001", "agent_id": "A001", "agent_name": "小红",
        "customer_id": "C001", "channel": "chat",
        "started_at": "2024-06-01T10:00:00", "ended_at": "2024-06-01T10:15:00",
        "status": "closed", "tags": ["咨询", "旗舰机"],
        "messages": [
            {"role": "customer", "content": "你好，我想买一款旗舰手机，8000以内有推荐吗？", "sent_at": "2024-06-01T10:00:00", "response_time_s": None},
            {"role": "agent", "content": "您好，欢迎咨询！我来为您推荐几款旗舰机型。", "sent_at": "2024-06-01T10:00:08", "response_time_s": 8},
            {"role": "customer", "content": "华为和小米哪款更好？", "sent_at": "2024-06-01T10:01:00", "response_time_s": None},
            {"role": "agent", "content": "完全理解您的纠结，两款都非常优秀。华为Mate60 Pro摄影更强，小米14 Ultra游戏性能更好，您更看重哪方面？", "sent_at": "2024-06-01T10:01:20", "response_time_s": 20},
            {"role": "customer", "content": "想要配件也一起买，有套餐吗？耳机和充电器", "sent_at": "2024-06-01T10:02:00", "response_time_s": None},
            {"role": "agent", "content": "已经为您整理了套餐方案，手机+耳机+充电器套餐优惠200元，帮您节省了不少。感谢您的咨询，祝您购物愉快！", "sent_at": "2024-06-01T10:02:30", "response_time_s": 30},
        ],
    },
    {
        "session_id": "S002", "agent_id": "A001", "agent_name": "小红",
        "customer_id": "C002", "channel": "chat",
        "started_at": "2024-06-01T11:00:00", "ended_at": "2024-06-01T11:20:00",
        "status": "closed", "tags": ["投诉", "退货"],
        "messages": [
            {"role": "customer", "content": "我上周买的手机出问题了！质量问题，我要退货退款！", "sent_at": "2024-06-01T11:00:00", "response_time_s": None},
            {"role": "agent", "content": "您好，非常抱歉给您带来不便，请您告诉我具体是什么问题？", "sent_at": "2024-06-01T11:01:30", "response_time_s": 90},
            {"role": "customer", "content": "屏幕有坏点，根本不能用！", "sent_at": "2024-06-01T11:02:00", "response_time_s": None},
            {"role": "agent", "content": "理解您的心情，已经为您申请7天无理由退款，退款已提交，1-3个工作日到账。感谢您的耐心，祝您生活愉快！", "sent_at": "2024-06-01T11:03:00", "response_time_s": 60},
        ],
    },
    {
        "session_id": "S003", "agent_id": "A002", "agent_name": "小明",
        "customer_id": "C003", "channel": "phone",
        "started_at": "2024-06-02T14:00:00", "ended_at": "2024-06-02T14:10:00",
        "status": "closed", "tags": ["分期", "购买意向"],
        "messages": [
            {"role": "customer", "content": "你好，我朋友也想买手机，我帮他问一下，支持分期付款吗？", "sent_at": "2024-06-02T14:00:00", "response_time_s": None},
            {"role": "agent", "content": "支持分期，可以选12期/24期，首付最低0元，月供很低的。", "sent_at": "2024-06-02T14:01:00", "response_time_s": 60},
            {"role": "customer", "content": "那多少钱一个月？我朋友准备买小米14 ultra", "sent_at": "2024-06-02T14:02:00", "response_time_s": None},
            {"role": "agent", "content": "小米14 Ultra 12期月供大约350元，活动期间还有优惠价。", "sent_at": "2024-06-02T14:03:30", "response_time_s": 90},
            {"role": "customer", "content": "好的，我再买一个给家人用，有团购吗？", "sent_at": "2024-06-02T14:05:00", "response_time_s": None},
            {"role": "agent", "content": "两台以上可以申请团购价，再优惠300元。要帮您申请吗？感谢您的咨询，再见！", "sent_at": "2024-06-02T14:05:30", "response_time_s": 30},
        ],
    },
    {
        "session_id": "S004", "agent_id": "A002", "agent_name": "小明",
        "customer_id": "C004", "channel": "chat",
        "started_at": "2024-06-03T09:00:00", "ended_at": "2024-06-03T09:30:00",
        "status": "closed", "tags": ["差评", "流失风险"],
        "messages": [
            {"role": "customer", "content": "这手机太贵了，不值这个价，我去别家买！", "sent_at": "2024-06-03T09:00:00", "response_time_s": None},
            {"role": "agent", "content": "我帮你查一下有没有优惠", "sent_at": "2024-06-03T09:02:00", "response_time_s": 120},
            {"role": "customer", "content": "你们服务太差了，给差评！", "sent_at": "2024-06-03T09:10:00", "response_time_s": None},
            {"role": "agent", "content": "不支持再降价了。", "sent_at": "2024-06-03T09:12:00", "response_time_s": 120},
        ],
    },
    {
        "session_id": "S005", "agent_id": "A003", "agent_name": "小李",
        "customer_id": "C005", "channel": "chat",
        "started_at": "2024-06-03T15:00:00", "ended_at": "2024-06-03T15:25:00",
        "status": "closed", "tags": ["回购", "高价值"],
        "messages": [
            {"role": "customer", "content": "我之前在你们这里买过手机，用得很好，想再买一个pro版升级一下", "sent_at": "2024-06-03T15:00:00", "response_time_s": None},
            {"role": "agent", "content": "您好，欢迎再次光临！感谢您一直以来的支持。", "sent_at": "2024-06-03T15:00:05", "response_time_s": 5},
            {"role": "customer", "content": "有没有更好的高端旗舰推荐，预算可以多一点", "sent_at": "2024-06-03T15:01:00", "response_time_s": None},
            {"role": "agent", "content": "完全理解您想升级的心情！我为您推荐华为Mate60 RS非凡大师版，顶配版，非常适合您的需求。", "sent_at": "2024-06-03T15:01:10", "response_time_s": 10},
            {"role": "customer", "content": "好，我下单，另外充电器和手机壳也一起要", "sent_at": "2024-06-03T15:05:00", "response_time_s": None},
            {"role": "agent", "content": "已经为您加入购物车，配件一并操作成功，订单已生成。感谢您的信任，祝您使用愉快！", "sent_at": "2024-06-03T15:05:20", "response_time_s": 20},
        ],
    },
]


async def seed():
    await init_db()
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        for conv in SAMPLE_CONVERSATIONS:
            conv_id = str(uuid.uuid4())
            await db.execute(
                """INSERT INTO conversations
                   (id, session_id, agent_id, agent_name, customer_id, channel,
                    started_at, ended_at, status, tags)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    conv_id, conv["session_id"], conv["agent_id"], conv["agent_name"],
                    conv["customer_id"], conv["channel"], conv["started_at"],
                    conv["ended_at"], conv["status"],
                    json.dumps(conv["tags"], ensure_ascii=False),
                ),
            )
            for msg in conv["messages"]:
                await db.execute(
                    """INSERT INTO messages (id, conversation_id, role, content, sent_at, response_time_s)
                       VALUES (?,?,?,?,?,?)""",
                    (str(uuid.uuid4()), conv_id, msg["role"], msg["content"],
                     msg["sent_at"], msg.get("response_time_s")),
                )

            # 执行分析
            messages = [{"role": m["role"], "content": m["content"],
                         "sent_at": m["sent_at"], "response_time_s": m.get("response_time_s")}
                        for m in conv["messages"]]

            signals = mine_opportunities(messages)
            for sig in signals:
                await db.execute(
                    """INSERT INTO opportunity_results
                       (id, conversation_id, opportunity_type, confidence, signals, product_hints, priority)
                       VALUES (?,?,?,?,?,?,?)""",
                    (
                        str(uuid.uuid4()), conv_id, sig.opportunity_type, sig.raw_score,
                        json.dumps(sig.matched_keywords, ensure_ascii=False),
                        json.dumps(sig.product_hints, ensure_ascii=False),
                        priority_from_score(sig.raw_score),
                    ),
                )

            qs = inspect_quality(messages)
            await db.execute(
                """INSERT INTO quality_results
                   (id, conversation_id, total_score,
                    response_time_score, resolution_score, attitude_score,
                    compliance_score, empathy_score,
                    first_response_s, avg_response_s, message_count,
                    violations, highlights, grade)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    str(uuid.uuid4()), conv_id, qs.total_score,
                    qs.response_time_score + qs.first_response_score,
                    qs.resolution_score, qs.attitude_score,
                    qs.compliance_score, qs.empathy_score,
                    qs.first_response_s, qs.avg_response_s, qs.message_count,
                    json.dumps(qs.violations, ensure_ascii=False),
                    json.dumps(qs.highlights, ensure_ascii=False),
                    qs.grade,
                ),
            )
            print(f"  [{conv['session_id']}] 质检: {qs.total_score:.0f}分({qs.grade}) | 商机: {len(signals)} 个")

        # 默认告警规则
        for rule in [
            ("质检分过低告警", "quality_score_below", "质检总分 < 60", 60),
            ("高价值商机提醒", "high_opportunity", "置信度 >= 0.75", 0.75),
            ("流失风险告警", "churn_risk", "流失风险置信度 >= 0.6", 0.6),
        ]:
            await db.execute(
                "INSERT INTO alert_rules (id, name, rule_type, condition, threshold) VALUES (?,?,?,?,?)",
                (str(uuid.uuid4()),) + rule,
            )

        await db.commit()
        print("\n✓ 示例数据写入完成，可启动服务查看效果。")


if __name__ == "__main__":
    asyncio.run(seed())
