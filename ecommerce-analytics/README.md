# 电商客服 AI 分析平台

面向电商客服运营的 B 端分析系统，提供**商机挖掘**和**质检分析**两大核心能力，支持接入淘宝、京东、拼多多、抖音等平台的客服会话数据。

---

## 系统架构

```
客服系统 → POST /api/v1/conversations → 后台异步分析
                                           ├── 商机挖掘（规则引擎 + Claude AI）
                                           └── 质检分析（规则打分 + Claude AI）
                                                      ↓
                              GET /api/v1/opportunities  商机列表
                              GET /api/v1/quality        质检结果
                              GET /api/v1/reports/dashboard   运营看板
                              GET /api/v1/reports/agents      客服排行
```

---

## 功能说明

### 📈 商机挖掘

| 字段 | 说明 |
|------|------|
| `intent_level` | 购买意向：`high` 强意向 / `medium` 中等 / `low` 浏览 / `none` 无意向 |
| `conversion_prob` | 成单概率 0-1（规则初判 + AI 综合评估） |
| `interested_products` | 感兴趣的商品列表（名称、型号、价格区间） |
| `price_range` | 客户预算区间（如 "3000-5000元"） |
| `budget_sensitive` | 是否价格敏感 |
| `competitor_mentions` | 提及的竞品品牌 |
| `follow_up_priority` | 跟进优先级 1-5（5=今日立即跟进） |
| `follow_up_action` | AI 生成的具体跟进建议 |
| `customer_tags` | 客户画像标签（价格敏感、换机需求、学生党等） |
| `key_quotes` | 关键原话摘录 |
| `summary` | 商机摘要（50字以内） |

### 🔍 质检分析（满分 100）

| 维度 | 满分 | 判定方式 |
|------|------|----------|
| 响应及时性 | 20 | 规则（平均/最大响应时长 vs 阈值） |
| 服务态度 | 25 | Claude AI 评分 |
| 专业能力 | 25 | Claude AI 评分 |
| 话术合规 | 20 | 违禁词检测 + 必要话术核查 + AI 补充 |
| 问题解决率 | 10 | 规则 + AI |

质检结论：
- `pass`：总分 ≥ 60 且无违禁词
- `fail`：总分 < 42 或违禁词 ≥ 2
- `review`：需人工复核

### 📊 报表看板

- **综合看板** `/api/v1/reports/dashboard`：会话量、商机漏斗、质检通过率、每日趋势
- **客服排行** `/api/v1/reports/agents`：均分、通过率、响应时长、高意向商机比例

---

## 快速启动

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置（可选，不配置则退回纯规则模式）
echo "ANTHROPIC_API_KEY=sk-ant-xxx" > .env

# 3. 启动服务
uvicorn main:app --reload

# 4. 访问文档
open http://localhost:8000/docs
```

## 接入示例

```bash
curl -X POST http://localhost:8000/api/v1/conversations \
  -H "Content-Type: application/json" \
  -d '{
    "external_id": "conv-001",
    "shop_id": "shop-001",
    "agent_id": "A01",
    "agent_name": "小美",
    "customer_name": "张先生",
    "platform": "淘宝",
    "messages": [
      {"role": "customer", "content": "想买小米14 Pro，有货吗？", "sent_at": "2024-01-15T10:00:00"},
      {"role": "agent", "content": "您好！有现货，今天下单可当日发货。", "sent_at": "2024-01-15T10:00:40"}
    ]
  }'
```

## 运行集成测试

```bash
uvicorn main:app --port 8000 &
python tests/test_api.py
# 或指定地址
API_BASE_URL=http://your-host:8000 python tests/test_api.py
```

---

## 目录结构

```
ecommerce-analytics/
├── main.py                     # FastAPI 应用入口
├── requirements.txt
├── config/settings.py          # 配置（违禁词/阈值/API Key）
├── models/database.py          # SQLAlchemy 数据模型
├── schemas/                    # Pydantic 请求/响应模型
│   ├── conversation.py
│   └── analysis.py
├── services/
│   ├── opportunity_mining.py   # 商机挖掘（规则 + AI）
│   ├── quality_inspection.py   # 质检分析（规则 + AI）
│   └── analytics.py            # 报表统计
├── api/routes/
│   ├── conversations.py        # 会话上传与查询
│   ├── opportunities.py        # 商机查询
│   ├── quality.py              # 质检查询
│   └── reports.py              # 报表看板
└── tests/
    ├── test_api.py             # 集成测试
    └── fixtures/sample_conversations.json
```
