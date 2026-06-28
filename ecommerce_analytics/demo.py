"""
演示脚本：导入3条样本会话并执行商机挖掘 + 质检分析。

用法：
  1. 启动服务：uvicorn main:app --reload --port 8000
  2. 运行本脚本：python demo.py
"""
import json
from datetime import datetime, timedelta
import httpx

BASE_URL = "http://localhost:8765/api/v1"

SAMPLE_CONVERSATIONS = [
    {
        "conversation_id": "conv-001",
        "platform": "taobao",
        "customer_id": "cust-001",
        "customer_name": "张三",
        "agent_id": "agent-A01",
        "agent_name": "小美",
        "product_category": "手机",
        "start_time": (datetime.now() - timedelta(hours=2)).isoformat(),
        "end_time": (datetime.now() - timedelta(hours=1, minutes=45)).isoformat(),
        "messages": [
            {
                "sender_type": "customer",
                "content": "您好，我想问一下华为Mate60 Pro现在有货吗？",
                "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
            },
            {
                "sender_type": "agent",
                "content": "您好！华为Mate60 Pro目前有现货，256GB版本售价6999元，512GB版本7999元，请问您需要哪个版本呢？",
                "timestamp": (datetime.now() - timedelta(hours=1, minutes=59)).isoformat(),
            },
            {
                "sender_type": "customer",
                "content": "我现在用的是华为P30，想换一个，512GB的有黑色吗？我预算在8000以内",
                "timestamp": (datetime.now() - timedelta(hours=1, minutes=58)).isoformat(),
            },
            {
                "sender_type": "agent",
                "content": "512GB黑色版本有现货！而且今天参加以旧换新活动，您的P30可以折抵800-1200元，实付低至6800元左右，非常划算！需要我给您详细报价吗？",
                "timestamp": (datetime.now() - timedelta(hours=1, minutes=57)).isoformat(),
            },
            {
                "sender_type": "customer",
                "content": "哇这么优惠！那配件需要另外购买吗？耳机和充电器有没有套餐？",
                "timestamp": (datetime.now() - timedelta(hours=1, minutes=56)).isoformat(),
            },
            {
                "sender_type": "agent",
                "content": "有的，我们有手机+FreeBuds Pro 3耳机的套餐，立省300元，充电器如果您需要66W超级快充也可以一并加购享九折优惠，感谢您的支持！",
                "timestamp": (datetime.now() - timedelta(hours=1, minutes=55)).isoformat(),
            },
            {
                "sender_type": "customer",
                "content": "好的，我再考虑一下，今天内能下单吗？",
                "timestamp": (datetime.now() - timedelta(hours=1, minutes=54)).isoformat(),
            },
            {
                "sender_type": "agent",
                "content": "今天24:00前下单都可以享受以旧换新折扣，套餐优惠也有效！需要我帮您预留一台吗？",
                "timestamp": (datetime.now() - timedelta(hours=1, minutes=53, seconds=30)).isoformat(),
            },
        ],
    },
    {
        "conversation_id": "conv-002",
        "platform": "jd",
        "customer_id": "cust-002",
        "customer_name": "李四",
        "agent_id": "agent-A02",
        "agent_name": "小强",
        "product_category": "手机配件",
        "start_time": (datetime.now() - timedelta(hours=5)).isoformat(),
        "end_time": (datetime.now() - timedelta(hours=4, minutes=30)).isoformat(),
        "messages": [
            {
                "sender_type": "customer",
                "content": "我上周买的手机壳怎么3天就裂了！",
                "timestamp": (datetime.now() - timedelta(hours=5)).isoformat(),
            },
            {
                "sender_type": "agent",
                "content": "您好，不知道，随便退吧。",
                "timestamp": (datetime.now() - timedelta(hours=4, minutes=58)).isoformat(),
            },
            {
                "sender_type": "customer",
                "content": "这服务态度什么意思？我要投诉！退款流程是怎样的？",
                "timestamp": (datetime.now() - timedelta(hours=4, minutes=57)).isoformat(),
            },
            {
                "sender_type": "agent",
                "content": "申请退款就行了，你自己看页面操作。",
                "timestamp": (datetime.now() - timedelta(hours=4, minutes=55)).isoformat(),
            },
            {
                "sender_type": "customer",
                "content": "你们客服态度太差了！我要差评！",
                "timestamp": (datetime.now() - timedelta(hours=4, minutes=54)).isoformat(),
            },
            {
                "sender_type": "agent",
                "content": "……",
                "timestamp": (datetime.now() - timedelta(hours=4, minutes=50)).isoformat(),
            },
        ],
    },
    {
        "conversation_id": "conv-003",
        "platform": "self_owned",
        "customer_id": "cust-003",
        "customer_name": "王五",
        "agent_id": "agent-A01",
        "agent_name": "小美",
        "product_category": "手机",
        "start_time": (datetime.now() - timedelta(hours=1)).isoformat(),
        "end_time": (datetime.now() - timedelta(minutes=45)).isoformat(),
        "messages": [
            {
                "sender_type": "customer",
                "content": "您好，请问小米14 Ultra和iPhone 15 Pro Max哪个拍照更好？",
                "timestamp": (datetime.now() - timedelta(hours=1)).isoformat(),
            },
            {
                "sender_type": "agent",
                "content": "您好！感谢您的咨询～两款手机都是旗舰机型。小米14 Ultra搭载徕卡影像系统，在夜景和专业摄影方面表现出色；iPhone 15 Pro Max则在视频拍摄和系统生态上有优势。请问您主要用来拍什么类型的照片呢？",
                "timestamp": (datetime.now() - timedelta(minutes=59, seconds=30)).isoformat(),
            },
            {
                "sender_type": "customer",
                "content": "主要拍孩子和旅游风景，不太会后期",
                "timestamp": (datetime.now() - timedelta(minutes=58)).isoformat(),
            },
            {
                "sender_type": "agent",
                "content": "那我推荐您考虑iPhone 15 Pro Max，直出效果很自然，视频防抖也很强，拍孩子不容易模糊。如果您更在意性价比，小米14 Ultra也是非常棒的选择，价格大约便宜2000元左右。",
                "timestamp": (datetime.now() - timedelta(minutes=57, seconds=15)).isoformat(),
            },
            {
                "sender_type": "customer",
                "content": "嗯嗯，我再看看，谢谢你的解答！",
                "timestamp": (datetime.now() - timedelta(minutes=56)).isoformat(),
            },
            {
                "sender_type": "agent",
                "content": "不客气！如果您有任何其他问题随时联系我们，祝您购物愉快！",
                "timestamp": (datetime.now() - timedelta(minutes=55, seconds=30)).isoformat(),
            },
        ],
    },
]


def print_section(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def main():
    client = httpx.Client(base_url=BASE_URL, timeout=30)

    print_section("步骤 1：导入样本会话")
    conv_ids = []
    for conv in SAMPLE_CONVERSATIONS:
        resp = client.post("/conversations/", json=conv)
        if resp.status_code in (200, 201):
            data = resp.json()
            conv_ids.append(data["conversation_id"])
            print(f"  ✓ 导入成功: {data['conversation_id']} ({data['message_count']} 条消息)")
        else:
            print(f"  ✗ 导入失败 {conv['conversation_id']}: {resp.text}")

    print_section("步骤 2：执行商机挖掘分析")
    for cid in conv_ids:
        resp = client.post(f"/analysis/opportunity/{cid}")
        if resp.status_code == 200:
            d = resp.json()
            print(f"\n  会话: {cid}")
            print(f"  商机类型: {d['opportunity_type']}  评分: {d['opportunity_score']}/100  紧迫度: {d['urgency_level']}")
            print(f"  摘要: {d['summary']}")
            print(f"  关键信号: {'; '.join(d['key_signals'][:2])}")
            if d["follow_up_required"]:
                print(f"  ★ 需要跟进！截止: {d['follow_up_deadline']}")
        else:
            print(f"  ✗ {cid}: {resp.text}")

    print_section("步骤 3：执行质检分析")
    for cid in conv_ids:
        resp = client.post(f"/analysis/quality/{cid}")
        if resp.status_code == 200:
            d = resp.json()
            scores = d["scores"]
            print(f"\n  会话: {cid}  客服: {d['agent_id']}")
            print(f"  综合评分: {d['total_score']}/100  等级: {d['grade']}")
            print(f"  分项: 响应{scores['response_time']} | 态度{scores['attitude']} | 专业{scores['professionalism']} | 合规{scores['compliance']} | 解决{scores['resolution']}")
            print(f"  客户情感: {d['customer_sentiment']}  问题解决: {'是' if d['is_resolved'] else '否'}")
            if d["violations"]:
                print(f"  ⚠ 违规({len(d['violations'])}条): {d['violations'][0]['description']}")
            if d["forbidden_words_found"]:
                print(f"  ⚠ 禁用词: {', '.join(d['forbidden_words_found'])}")
        else:
            print(f"  ✗ {cid}: {resp.text}")

    print_section("步骤 4：查看数据看板")
    resp = client.get("/dashboard/overview")
    if resp.status_code == 200:
        d = resp.json()
        opp = d["opportunity"]
        qc = d["quality"]
        print(f"\n  【商机统计】")
        print(f"  总会话: {opp['total']}  高价值商机: {opp['high_value_count']}  需跟进: {opp['follow_up_required']}")
        print(f"  类型分布: {json.dumps(opp['by_type'], ensure_ascii=False)}")
        print(f"\n  【质检统计】")
        print(f"  已质检: {qc['total_inspected']}  平均分: {qc['avg_total_score']}")
        print(f"  解决率: {qc['resolution_rate']}%  差评率: {qc['negative_sentiment_rate']}%")
        print(f"  等级分布: {json.dumps(qc['grade_distribution'], ensure_ascii=False)}")

    resp = client.get("/dashboard/agents")
    if resp.status_code == 200:
        d = resp.json()
        print(f"\n  【客服排行榜】")
        for i, agent in enumerate(d["leaderboard"], 1):
            print(f"  {i}. {agent['agent_id']}  均分:{agent['avg_score']}  解决率:{agent['resolution_rate']}%")

    print(f"\n{'='*60}")
    print("  演示完成！访问 http://localhost:8000/docs 查看完整 API 文档")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
