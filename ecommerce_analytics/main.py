"""
电商客服分析平台
提供商机挖掘与质检分析两大核心能力，面向电商运营团队的 B 端 REST API。
"""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database.db import init_db
from api import sessions as sessions_router
from api import analysis as analysis_router
from api import reports as reports_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description="""
## 电商客服分析平台

面向电商运营团队，对客服会话记录进行 AI 驱动的深度分析，提供两大核心能力：

### 🎯 商机挖掘
- **购买意向评分**：识别高/中/低意向客户，分层运营
- **产品兴趣识别**：提取客户感兴趣的商品及关注点
- **客户画像标签**：价格敏感/比价型/冲动消费/高净值等
- **向上销售机会**：推荐更高客单价商品的时机与理由
- **交叉销售机会**：关联商品推荐
- **决策障碍分析**：找出阻碍成单的核心原因
- **跟进动作建议**：优先级 + 最佳跟进时机

### 🔍 质检分析
- **综合评分（A-E）**：加权计算质检总分
- **首响时长检测**：达标率监控（目标 ≤ 60 秒）
- **解决率分析**：已解决/部分解决/未解决三态
- **服务态度评分**：基于对话语气、耐心度、专业度
- **合规话术检测**：识别诱导好评、虚假承诺等违规行为
- **情绪曲线分析**：逐轮追踪客户情绪变化，定位服务转折点
- **风险标记**：投诉风险、差评风险实时预警

### 📊 运营看板
- 总览指标、商机漏斗、质检分布、客服绩效排名
""",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await init_db()
    logging.getLogger(__name__).info("数据库初始化完成")


app.include_router(sessions_router.router)
app.include_router(analysis_router.router)
app.include_router(reports_router.router)


@app.get("/health", tags=["系统"])
async def health():
    return {"status": "ok", "version": settings.app_version}
