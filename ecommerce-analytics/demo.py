"""
演示脚本：一键导入样本数据 + 触发分析 + 查看结果
运行前确保服务已启动：uvicorn app.main:app --reload
"""
import sys
import json
import httpx
from datetime import datetime, timedelta

BASE = "http://localhost:8000/api/v1"

SAMPLE_SESSIONS = [
    {
        "id": "demo-001",
        "platform": "taobao",
        "shop_id": "shop-888",
        "customer_id": "cust-001",
        "agent_id": "agent-A",
        "agent_name": "小王",
        "started_at": (datetime.now() - timedelta(hours=2)).isoformat(),
        "ended_at": (datetime.now() - timedelta(hours=1, minutes=50)).isoformat(),
        "status": "closed",
        "category": "售前咨询",
        "product_ids": ["iPhone15Pro", "MagSafe充电器"],
        "messages": [
            {"role": "agent",    "content": "您好，欢迎光临本店，请问有什么可以帮到您？", "sent_at": (datetime.now() - timedelta(hours=2)).isoformat(), "response_seconds": None},
            {"role": "customer", "content": "你好，请问iPhone 15 Pro 256G 现在还有货吗？", "sent_at": (datetime.now() - timedelta(hours=2, minutes=-1)).isoformat()},
            {"role": "agent",    "content": "您好，黑色钛金和白色钛金都有现货，今日下单明天就能发货哦！", "sent_at": (datetime.now() - timedelta(hours=1, minutes=58)).isoformat(), "response_seconds": 45},
            {"role": "customer", "content": "好的，价格是多少？有活动吗？", "sent_at": (datetime.now() - timedelta(hours=1, minutes=57)).isoformat()},
            {"role": "agent",    "content": "现在活动价8999元，比官网便宜200元，还送原装MagSafe充电器一个，非常划算！", "sent_at": (datetime.now() - timedelta(hours=1, minutes=56)).isoformat(), "response_seconds": 30},
            {"role": "customer", "content": "那我要黑色的，怎么买？", "sent_at": (datetime.now() - timedelta(hours=1, minutes=55)).isoformat()},
            {"role": "agent",    "content": "直接点击页面上的购买按钮，选256G黑色，下单即可！有任何问题随时联系我们。", "sent_at": (datetime.now() - timedelta(hours=1, minutes=54)).isoformat(), "response_seconds": 25},
            {"role": "customer", "content": "好的，谢谢！", "sent_at": (datetime.now() - timedelta(hours=1, minutes=53)).isoformat()},
        ],
    },
    {
        "id": "demo-002",
        "platform": "jd",
        "shop_id": "shop-888",
        "customer_id": "cust-002",
        "agent_id": "agent-B",
        "agent_name": "小李",
        "started_at": (datetime.now() - timedelta(hours=3)).isoformat(),
        "ended_at": (datetime.now() - timedelta(hours=2, minutes=45)).isoformat(),
        "status": "closed",
        "category": "售后投诉",
        "product_ids": ["Samsung_S24Ultra"],
        "messages": [
            {"role": "customer", "content": "你们卖的手机是假货！屏幕颜色不对，这是骗人的！我要投诉！", "sent_at": (datetime.now() - timedelta(hours=3)).isoformat()},
            {"role": "agent",    "content": "您好，非常抱歉给您带来了不好的体验，请您描述一下具体问题，我帮您处理。", "sent_at": (datetime.now() - timedelta(hours=2, minutes=57)).isoformat(), "response_seconds": 180},
            {"role": "customer", "content": "屏幕显示颜色偏黄，和官方宣传图完全不一样，我要退货退款！", "sent_at": (datetime.now() - timedelta(hours=2, minutes=55)).isoformat()},
            {"role": "agent",    "content": "已帮您提交退款申请，我们承诺7天无理由退货，请您按流程退回商品，收到后24小时内原路退款。", "sent_at": (datetime.now() - timedelta(hours=2, minutes=52)).isoformat(), "response_seconds": 120},
            {"role": "customer", "content": "好吧，那我先退货看看。", "sent_at": (datetime.now() - timedelta(hours=2, minutes=50)).isoformat()},
        ],
    },
    {
        "id": "demo-003",
        "platform": "douyin",
        "shop_id": "shop-888",
        "customer_id": "cust-003",
        "agent_id": "agent-A",
        "agent_name": "小王",
        "started_at": (datetime.now() - timedelta(hours=1)).isoformat(),
        "ended_at": (datetime.now() - timedelta(minutes=50)).isoformat(),
        "status": "closed",
        "category": "询价比价",
        "product_ids": ["Xiaomi14Ultra"],
        "messages": [
            {"role": "agent",    "content": "您好！欢迎来到我们直播间，请问想了解哪款产品？", "sent_at": (datetime.now() - timedelta(hours=1)).isoformat(), "response_seconds": None},
            {"role": "customer", "content": "小米14 Ultra 现在多少钱，比京东便宜吗？", "sent_at": (datetime.now() - timedelta(minutes=59)).isoformat()},
            {"role": "agent",    "content": "我们直播间专属价5999，比京东低300，还有额外赠品！", "sent_at": (datetime.now() - timedelta(minutes=58)).isoformat(), "response_seconds": 20},
            {"role": "customer", "content": "赠品是什么？", "sent_at": (datetime.now() - timedelta(minutes=57)).isoformat()},
            {"role": "agent",    "content": "送小米手环8、手机壳、碎屏险一年，总价值超过500元！", "sent_at": (datetime.now() - timedelta(minutes=56)).isoformat(), "response_seconds": 15},
            {"role": "customer", "content": "嗯，我考虑一下，等会儿再看看", "sent_at": (datetime.now() - timedelta(minutes=55)).isoformat()},
        ],
    },
]


def run():
    print("=" * 60)
    print("  电商客服分析平台 — 演示脚本")
    print("=" * 60)

    # 1. 导入会话
    print("\n[1/4] 导入样本会话...")
    resp = httpx.post(f"{BASE}/chats/import", json={"sessions": SAMPLE_SESSIONS, "auto_analyze": False}, timeout=30)
    resp.raise_for_status()
    imp = resp.json()
    print(f"  导入结果: 成功={imp['imported']}, 跳过={imp['skipped']}, 失败={imp['failed']}")

    # 2. 逐个分析商机
    print("\n[2/4] 执行商机挖掘...")
    for s in SAMPLE_SESSIONS:
        resp = httpx.post(f"{BASE}/opportunities/analyze/{s['id']}", timeout=60)
        if resp.status_code == 200:
            opp = resp.json()
            print(f"  [{s['id']}] 有商机={opp['has_opportunity']} | 线索级别={opp['lead_level']} | 优先级={opp['follow_up_priority']}")
            if opp['follow_up_action']:
                print(f"    跟进建议: {opp['follow_up_action']}")
        else:
            print(f"  [{s['id']}] 分析失败: {resp.text[:100]}")

    # 3. 逐个质检
    print("\n[3/4] 执行质检分析...")
    for s in SAMPLE_SESSIONS:
        resp = httpx.post(f"{BASE}/quality/inspect/{s['id']}", timeout=60)
        if resp.status_code == 200:
            qi = resp.json()
            print(f"  [{s['id']}] 总分={qi['total_score']} | 等级={qi['grade']} | 通过={qi['is_passed']}")
            if qi['deductions']:
                print(f"    扣分项: {[d['reason'] for d in qi['deductions']]}")
        else:
            print(f"  [{s['id']}] 质检失败: {resp.text[:100]}")

    # 4. 查看看板
    print("\n[4/4] 数据看板概览...")
    resp = httpx.get(f"{BASE}/analytics/dashboard?shop_id=shop-888", timeout=30)
    if resp.status_code == 200:
        dash = resp.json()
        print(f"  会话总数: {dash['total_sessions']} | 已分析: {dash['analyzed_sessions']}")
        if dash.get("opportunity_stats"):
            o = dash["opportunity_stats"]
            print(f"  商机: 热线索={o['hot_leads']} 温线索={o['warm_leads']} 冷线索={o['cold_leads']} 商机率={o['opportunity_rate']:.0%}")
        if dash.get("quality_stats"):
            q = dash["quality_stats"]
            print(f"  质检: 平均分={q['avg_score']} 通过率={q['pass_rate']:.0%} 等级分布={q['grade_distribution']}")
        if dash.get("agent_rankings"):
            print("  客服排行:")
            for r in dash["agent_rankings"]:
                print(f"    {r['agent_name']}({r['agent_id']}): 均分={r['avg_score']} 通过率={r['pass_rate']:.0%} 商机率={r['opportunity_rate']:.0%}")

    print("\n演示完成！访问 http://localhost:8000/docs 查看完整 API 文档。")


if __name__ == "__main__":
    try:
        run()
    except httpx.ConnectError:
        print("\n错误：无法连接服务。请先启动：uvicorn app.main:app --reload")
        sys.exit(1)
