import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.api.v1 import chats, opportunities, quality, analytics

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(
    title=settings.APP_NAME,
    description="""
## 电商客服分析平台 — B端系统 API

### 两大核心能力

#### 商机挖掘
- 从客服对话中自动识别购买意向、增购/复购机会
- 对买家进行热/温/冷线索分级
- 输出跟进优先级与推荐动作

#### 质检分析
- 五维度自动评分：服务态度、响应及时性、专业能力、流程规范、问题解决率
- 敏感词检测、违规内容告警
- 客服排行榜与改进建议

### 接入方式
1. `POST /api/v1/chats/import` — 批量导入原始聊天记录
2. `POST /api/v1/opportunities/batch-analyze` — 触发商机分析
3. `POST /api/v1/quality/batch-inspect` — 触发质检分析
4. `GET /api/v1/analytics/dashboard` — 查看数据看板
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    init_db()
    logging.getLogger(__name__).info("Database initialized. App ready.")


app.include_router(chats.router, prefix=settings.API_V1_PREFIX)
app.include_router(opportunities.router, prefix=settings.API_V1_PREFIX)
app.include_router(quality.router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics.router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["系统"])
def health():
    return {"status": "ok", "version": "1.0.0"}
