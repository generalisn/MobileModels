"""
电商客服智能分析平台 — 主入口
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import conversations, analytics, quality, dashboard

app = FastAPI(
    title="电商客服智能分析平台",
    description=(
        "为电商客服运营提供**商机挖掘**与**质检分析**两大核心能力，"
        "支持单条/批量会话接入、多维度 QA 打分、商机优先级排序与团队绩效看板。"
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(conversations.router)
app.include_router(analytics.router)
app.include_router(quality.router)
app.include_router(dashboard.router)


@app.get("/", tags=["系统"])
def root():
    return {
        "service": "电商客服智能分析平台",
        "version": "1.0.0",
        "modules": {
            "会话管理": "/conversations",
            "商机挖掘": "/analytics",
            "质检分析": "/quality",
            "绩效看板": "/dashboard",
        },
        "docs": "/docs",
    }


@app.get("/health", tags=["系统"])
def health():
    return {"status": "ok"}
