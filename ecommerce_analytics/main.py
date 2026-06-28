from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import init_db
from api.conversations import router as conversations_router
from api.analysis import router as analysis_router
from api.dashboard import router as dashboard_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="电商客服智能分析系统",
    description="""
## 核心能力

### 商机挖掘 (Opportunity Mining)
- 识别购买意向、升级换购、交叉销售、复购、投诉转化等商机类型
- 商机评分 (0-100) 与紧迫度分级
- 提炼关键信号、推荐跟进动作

### 质检分析 (Quality Inspection)
- 五维评分：响应时效 / 服务态度 / 专业能力 / 合规规范 / 问题解决
- 自动识别禁用词、违规行为
- 客户情感分析、问题解决率统计
- A/B/C/D 等级评定

### 数据看板 (Analytics Dashboard)
- 商机类型分布、高价值商机统计
- 质检分项均分、评级分布
- 客服绩效排行榜
- 质检评分趋势
""",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(conversations_router, prefix="/api/v1")
app.include_router(analysis_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")


@app.get("/", tags=["系统"])
async def root():
    return {
        "name": "电商客服智能分析系统",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running",
    }


@app.get("/health", tags=["系统"])
async def health():
    return {"status": "ok"}
