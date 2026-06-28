"""FastAPI 应用入口"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .routes.sessions import router as sessions_router
from .routes.analytics import router as analytics_router

app = FastAPI(
    title="电商客服智能分析系统",
    description=(
        "面向电商运营的 B 端系统：\n"
        "- **商机挖掘**：意图识别、商机评分、竞品分析、关键词提取\n"
        "- **质检分析**：合规检查、话术评分、响应时效、情感分析、坐席绩效\n"
        "- **分析看板**：店铺概览、趋势报告、告警引擎"
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.include_router(sessions_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"success": False, "error": str(exc)},
    )


@app.get("/", tags=["系统"])
def health_check():
    return {"status": "ok", "service": "ecommerce-analytics", "version": "1.0.0"}


@app.get("/api/v1/capabilities", tags=["系统"], summary="系统能力说明")
def capabilities():
    """返回系统支持的完整能力清单"""
    return {
        "商机挖掘": {
            "意图分类": [
                "purchase (明确购买)",
                "price_inquiry (价格咨询)",
                "product_inquiry (商品咨询)",
                "comparison (比价竞品)",
                "cart_recovery (购物车恢复)",
                "upsell (追加销售)",
                "reorder (复购信号)",
                "complaint (投诉)",
            ],
            "评分维度": ["购买意向(40%)", "商品兴趣(25%)", "价格询问(20%)", "竞品提及(10%)", "紧迫性(5%)"],
            "输出": ["商机等级 HIGH/MEDIUM/LOW", "商机评分 0-1", "感兴趣商品", "竞品提及", "热词", "跟进建议"],
        },
        "质检分析": {
            "合规检查(30分)": ["违禁词检测", "不礼貌语气检测"],
            "话术评分(25分)": ["开场白/结束语覆盖", "场景化话术命中率(退款/物流/投诉/换货等)"],
            "响应时效(20分)": ["首次响应时长", "平均响应时长", "超时次数"],
            "客户情感(15分)": ["逐条消息情感打分", "情感趋势", "情感触发词"],
            "解决率(10分)": ["问题是否解决", "解决方式识别"],
        },
        "告警引擎": {
            "CRITICAL": ["违禁词使用"],
            "HIGH": ["客户强烈负面情绪", "严重合规违规", "高价值商机"],
            "MEDIUM": ["质检评分 < 60"],
        },
        "分析报表": [
            "店铺概览（均分/违规分布/商机漏斗）",
            "坐席绩效排行",
            "按天/周趋势报告",
            "买家热词分析",
        ],
        "接口": {
            "POST /api/v1/sessions/analyze": "单会话实时分析",
            "POST /api/v1/sessions/batch-analyze": "批量会话分析",
            "GET  /api/v1/analytics/shop-overview": "店铺概览",
            "GET  /api/v1/analytics/agent-performance": "坐席绩效",
            "GET  /api/v1/analytics/trend": "趋势报告",
            "GET  /api/v1/analytics/hot-keywords": "热词分析",
        },
    }
