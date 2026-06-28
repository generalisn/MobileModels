import sys
import os

# 确保本包路径在模块搜索路径首位
sys.path.insert(0, os.path.dirname(__file__))

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.settings import settings
from models.database import init_db
from api.routes.conversations import router as conv_router
from api.routes.opportunities import router as opp_router
from api.routes.quality import router as qc_router
from api.routes.reports import router as report_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description="""
## 电商客服 AI 分析平台

为电商客服运营提供两大核心能力：

### 📈 商机挖掘
- 购买意向识别（高/中/低/无）
- 成单概率预测（0-100%）
- 感兴趣商品及预算提取
- 竞品提及检测
- 跟进优先级排序与行动建议
- 客户画像标签

### 🔍 质检分析
- 响应及时性评分（20分）
- 服务态度评分（25分）
- 专业能力评分（25分）
- 话术合规评分（20分）：违禁词检测 + 必要话术核查
- 问题解决率评分（10分）
- 综合质检结论：通过 / 不通过 / 待人工复核

### 📊 报表看板
- 综合运营看板（商机漏斗 + 质检趋势）
- 客服绩效排行榜
    """,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = "/api/v1"
app.include_router(conv_router, prefix=API_PREFIX)
app.include_router(opp_router, prefix=API_PREFIX)
app.include_router(qc_router, prefix=API_PREFIX)
app.include_router(report_router, prefix=API_PREFIX)


@app.get("/health", tags=["系统"])
async def health():
    return {"status": "ok", "version": settings.app_version}
