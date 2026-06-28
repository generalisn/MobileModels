from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from database import init_db
from routers import conversations, analysis, reports, alerts


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="电商客服智能分析平台",
    description="""
## 系统能力

### 商机挖掘
- 购买意向检测、向上销售/交叉销售信号识别
- 流失风险预警、沉睡用户激活、转介绍机会
- 多维度置信度评分，按优先级（高/中/低）分级

### 质检分析
- 首响时长、平均响应时长评分
- 问题解决率检测
- 服务态度（开场/结束语合规）
- 话术合规（承诺落实检查）
- 情感关怀指数
- 综合评级（A/B/C/D）

### 数据报表
- 运营看板 KPI、客服绩效排行榜
- 商机类型分布、质检等级分布、违规热点
- 日趋势图、单客服绩效报表

### 告警管理
- 自定义告警规则（质检分过低、高价值商机、流失风险）
- 告警事件列表，支持处理/关闭
    """,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(conversations.router)
app.include_router(analysis.router)
app.include_router(reports.router)
app.include_router(alerts.router)

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse("static/index.html")


@app.get("/health", tags=["系统"])
async def health():
    return {"status": "ok", "version": "1.0.0"}
