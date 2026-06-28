"""
端到端集成测试：上传示例会话 → 等待分析 → 验证商机和质检结果
运行方式：python tests/test_api.py
"""
import asyncio
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import httpx

BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000")
BASE = f"{BASE_URL}/api/v1"

SAMPLE_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "sample_conversations.json")


async def main():
    with open(SAMPLE_PATH, encoding="utf-8") as f:
        samples = json.load(f)

    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30) as client:
        # 健康检查
        r = await client.get("/health")
        assert r.status_code == 200, f"健康检查失败: {r.text}"
        print("✅ 健康检查通过")

        conv_ids = []
        for sample in samples:
            r = await client.post("/api/v1/conversations", json=sample)
            assert r.status_code == 201, f"创建会话失败: {r.text}"
            conv_id = r.json()["id"]
            conv_ids.append(conv_id)
            print(f"✅ 上传会话: {sample['external_id']} → {conv_id}")

        # 等待后台分析完成（纯规则无需 API Key 也能快速完成）
        print("\n⏳ 等待分析任务完成...")
        await asyncio.sleep(3)

        # 验证商机
        for cid in conv_ids:
            r = await client.get(f"/api/v1/opportunities/{cid}")
            if r.status_code == 200:
                opp = r.json()
                print(f"\n📈 商机分析 [{cid[:8]}]")
                print(f"   意向等级: {opp['intent_level']}")
                print(f"   成单概率: {opp['conversion_prob']:.0%}")
                print(f"   跟进优先级: {opp['follow_up_priority']}/5")
                print(f"   竞品提及: {opp['competitor_mentions']}")
                print(f"   客户标签: {opp['customer_tags']}")
                if opp.get("summary"):
                    print(f"   摘要: {opp['summary']}")
            else:
                print(f"⚠️  {cid[:8]} 商机分析尚未完成")

        # 验证质检
        for cid in conv_ids:
            r = await client.get(f"/api/v1/quality/{cid}")
            if r.status_code == 200:
                qc = r.json()
                print(f"\n🔍 质检结果 [{cid[:8]}]")
                print(f"   总分: {qc['total_score']}/100  结论: {qc['result']}")
                print(f"   响应及时: {qc['score_response_time']}/20  "
                      f"态度: {qc['score_attitude']}/25  "
                      f"专业: {qc['score_professionalism']}/25  "
                      f"合规: {qc['score_compliance']}/20  "
                      f"解决: {qc['score_resolution']}/10")
                if qc["forbidden_words_hit"]:
                    print(f"   ⚠️  违禁词命中: {qc['forbidden_words_hit']}")
                if qc["deduction_reasons"]:
                    print(f"   扣分原因: {qc['deduction_reasons']}")
            else:
                print(f"⚠️  {cid[:8]} 质检分析尚未完成")

        # 看板
        r = await client.get("/api/v1/reports/dashboard?days=30")
        assert r.status_code == 200
        dash = r.json()
        print(f"\n📊 运营看板")
        print(f"   会话总量: {dash['total_conversations']}")
        print(f"   高意向商机: {dash['high_intent_count']}")
        print(f"   质检通过: {dash['qc_pass_count']}  不通过: {dash['qc_fail_count']}  待复核: {dash['qc_review_count']}")
        print(f"   平均质检分: {dash['avg_quality_score']}")

        # 客服排行
        r = await client.get("/api/v1/reports/agents?days=30")
        assert r.status_code == 200
        board = r.json()
        print(f"\n🏆 客服排行榜")
        for i, agent in enumerate(board, 1):
            print(f"   #{i} {agent['agent_name'] or agent['agent_id']}  "
                  f"均分:{agent['avg_quality_score']}  "
                  f"通过率:{agent['pass_rate']:.0%}  "
                  f"高意向率:{agent['high_intent_rate']:.0%}")

        print("\n✅ 所有测试完成！")


if __name__ == "__main__":
    asyncio.run(main())
