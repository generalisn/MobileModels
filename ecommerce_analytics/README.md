# 电商客服智能分析平台

面向电商客服运营的 B 端系统，提供**商机挖掘**和**质检分析**两大核心能力。

## 系统架构

```
ecommerce_analytics/
├── main.py                        # FastAPI 入口
├── database.py                    # SQLite 初始化（5 张核心表）
├── models.py                      # Pydantic 数据模型
├── routers/
│   ├── conversations.py           # 会话导入 & 查询
│   ├── analysis.py                # 商机挖掘 & 质检评分
│   ├── reports.py                 # 看板 & 报表
│   └── alerts.py                  # 告警规则 & 事件
├── services/
│   ├── opportunity_miner.py       # 商机检测引擎
│   └── quality_inspector.py       # 质检评分引擎
├── static/index.html              # 前端运营看板
├── seed_data.py                   # 示例数据生成
└── requirements.txt
```

## 快速启动

```bash
cd ecommerce_analytics
pip install -r requirements.txt

# 可选：生成示例数据
python seed_data.py

# 启动服务
uvicorn main:app --reload --port 8000
```

访问：
- **运营看板**：http://localhost:8000
- **API 文档**：http://localhost:8000/docs

## 核心能力

### 商机挖掘（6 个维度）

| 类型 | 说明 | 优先级判定 |
|------|------|-----------|
| purchase_intent | 购买意向 | 置信度 ≥ 0.75 → 高 |
| upsell | 向上销售 | 置信度 0.5-0.75 → 中 |
| cross_sell | 交叉销售 | 置信度 < 0.5 → 低 |
| churn_risk | 流失风险（负向） | — |
| reactivation | 沉睡用户激活 | — |
| referral | 转介绍机会 | — |

### 质检评分（满分 100）

| 维度 | 满分 | 说明 |
|------|------|------|
| 首响时长 | 20 | ≤10s 满分，>120s 扣至 3 分 |
| 平均响应 | 15 | ≤15s 满分，>90s 4 分 |
| 问题解决 | 25 | 检测解决关键词及客户复诉 |
| 服务态度 | 20 | 开场/结束语合规，无不当用语 |
| 话术合规 | 10 | 承诺是否跟进落实 |
| 情感关怀 | 10 | 同理心词语使用频率 |

等级：**A**（≥90）**B**（≥75）**C**（≥60）**D**（<60）

### 告警规则

支持三类规则：
- `quality_score_below`：质检分低于阈值触发告警
- `high_opportunity`：高置信度商机提醒
- `churn_risk`：流失风险实时预警

## 主要 API

```
POST /conversations/batch          批量导入会话
POST /analysis/batch               批量执行商机+质检分析
POST /analysis/opportunities/{id}  单条商机挖掘
POST /analysis/quality/{id}        单条质检评分
GET  /reports/dashboard            运营看板 KPI
GET  /reports/quality/summary      质检汇总报表
GET  /reports/agents/{agent_id}    客服绩效报表
POST /alerts/events/evaluate       触发告警规则评估
```
