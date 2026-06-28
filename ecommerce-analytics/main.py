import os
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import JSONResponse

sys.path.insert(0, os.path.dirname(__file__))

from config import settings
from api.sessions import router as sessions_router
from api.analysis import router as analysis_router
from api.reports import router as reports_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not settings.anthropic_api_key:
        print("警告: ANTHROPIC_API_KEY 未设置，AI分析功能将不可用")
    yield


app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description="""
## 电商客服智能分析平台

面向电商客服运营的 B 端分析系统，提供两大核心能力：

### 商机挖掘 (Business Opportunity Mining)
- 购买意向识别与评分（0-10）
- 商品需求与偏好分析
- 价格敏感度分级（high/medium/low）
- 跟进优先级量化（1-10）
- 商机标签自动打标（HOT / WARM / COLD / LOST）

### 质检分析 (Quality Inspection)
- 服务态度综合评分（0-100）
- 响应速度分析与超时统计
- 话术合规检查（开场/结束语、解决方案）
- 违禁词检测与严重性分级
- 问题解决率识别
- 客户满意度预测（1-5星）

> **模型**：Claude Opus 4.8（adaptive thinking + high effort）
    """,
    lifespan=lifespan,
)

app.include_router(sessions_router)
app.include_router(analysis_router)
app.include_router(reports_router)


@app.get("/", tags=["系统"])
def root():
    return {
        "service": settings.app_title,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health", tags=["系统"])
def health():
    return {"status": "ok", "model": settings.model}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
