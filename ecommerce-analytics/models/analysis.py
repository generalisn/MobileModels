from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


# ─── Business Opportunity Mining ────────────────────────────────────────────

class OpportunityTag(str, Enum):
    hot = "HOT"       # 强烈购买意向，48小时内跟进
    warm = "WARM"     # 有兴趣但未决策，一周内跟进
    cold = "COLD"     # 兴趣较弱，常规维护
    lost = "LOST"     # 已流失或明确拒绝


class PurchaseIntent(BaseModel):
    score: float = Field(..., ge=0, le=10, description="购买意向分 0-10")
    signals: list[str] = Field(default_factory=list, description="识别到的购买意向信号")
    main_concern: str = Field("", description="客户主要顾虑")


class ProductDemand(BaseModel):
    mentioned_products: list[str] = Field(default_factory=list, description="提及的商品/型号")
    preferred_features: list[str] = Field(default_factory=list, description="偏好功能/属性")
    use_scenario: str = Field("", description="使用场景描述")


class PriceSensitivity(BaseModel):
    level: str = Field("", description="价格敏感度: high/medium/low")
    budget_range: str = Field("", description="预算区间（如有提及）")
    price_signals: list[str] = Field(default_factory=list, description="价格相关语句")


class OpportunityAnalysis(BaseModel):
    session_id: str
    tag: OpportunityTag
    follow_up_priority: float = Field(..., ge=1, le=10, description="跟进优先级 1-10")
    purchase_intent: PurchaseIntent
    product_demand: ProductDemand
    price_sensitivity: PriceSensitivity
    recommended_action: str = Field("", description="建议跟进动作")
    key_insights: list[str] = Field(default_factory=list, description="关键洞察摘要")
    analyzed_at: datetime = Field(default_factory=datetime.utcnow)


# ─── Quality Inspection ─────────────────────────────────────────────────────

class QualityLevel(str, Enum):
    excellent = "优秀"    # ≥90
    good = "良好"         # 75-89
    pass_ = "合格"        # 60-74
    fail = "不合格"       # <60


class AttitudeScore(BaseModel):
    score: float = Field(..., ge=0, le=100, description="服务态度综合评分")
    politeness: float = Field(..., ge=0, le=100, description="礼貌用语使用")
    empathy: float = Field(..., ge=0, le=100, description="同理心表达")
    patience: float = Field(..., ge=0, le=100, description="耐心程度")
    issues: list[str] = Field(default_factory=list, description="发现的态度问题")


class ResponseSpeedAnalysis(BaseModel):
    avg_response_seconds: float | None = Field(None, description="平均回复时长（秒）")
    max_response_seconds: float | None = Field(None, description="最长回复等待（秒）")
    slow_responses: int = Field(0, description="超时回复次数（>60s）")
    speed_score: float = Field(..., ge=0, le=100, description="响应速度评分")
    note: str = Field("", description="说明")


class ComplianceCheck(BaseModel):
    script_compliance_rate: float = Field(..., ge=0, le=1, description="话术合规率")
    opening_greeting: bool = Field(False, description="开场问候语符合规范")
    closing_farewell: bool = Field(False, description="结束语符合规范")
    solution_provided: bool = Field(False, description="是否提供解决方案")
    violations: list[str] = Field(default_factory=list, description="违规话术列表")


class ProhibitedWordDetection(BaseModel):
    detected: bool = Field(False, description="是否检测到违禁词")
    words_found: list[str] = Field(default_factory=list, description="发现的违禁词")
    occurrences: int = Field(0, description="违禁词出现次数")
    severity: str = Field("none", description="严重程度: none/low/medium/high")


class ResolutionAnalysis(BaseModel):
    issue_identified: bool = Field(False, description="是否识别到客户问题")
    issue_resolved: bool = Field(False, description="问题是否得到解决")
    resolution_summary: str = Field("", description="解决方案摘要")
    escalation_needed: bool = Field(False, description="是否需要升级处理")


class SatisfactionPrediction(BaseModel):
    predicted_score: float = Field(..., ge=1, le=5, description="预测满意度 1-5星")
    confidence: float = Field(..., ge=0, le=1, description="预测置信度")
    risk_factors: list[str] = Field(default_factory=list, description="满意度风险因素")
    positive_factors: list[str] = Field(default_factory=list, description="满意度正向因素")


class QualityAnalysis(BaseModel):
    session_id: str
    overall_score: float = Field(..., ge=0, le=100, description="质检综合评分")
    quality_level: QualityLevel
    attitude_score: AttitudeScore
    response_speed: ResponseSpeedAnalysis
    compliance: ComplianceCheck
    prohibited_words: ProhibitedWordDetection
    resolution: ResolutionAnalysis
    satisfaction_prediction: SatisfactionPrediction
    improvement_suggestions: list[str] = Field(default_factory=list, description="改进建议")
    analyzed_at: datetime = Field(default_factory=datetime.utcnow)


# ─── Combined & Batch Results ────────────────────────────────────────────────

class FullAnalysisResult(BaseModel):
    session_id: str
    opportunity: OpportunityAnalysis | None = None
    quality: QualityAnalysis | None = None


class BatchAnalysisResult(BaseModel):
    total: int
    succeeded: int
    failed: int
    results: list[FullAnalysisResult]
    failed_sessions: list[dict] = Field(default_factory=list)


# ─── Analytics / Dashboard ──────────────────────────────────────────────────

class OpportunitySummary(BaseModel):
    total_sessions: int
    hot_count: int
    warm_count: int
    cold_count: int
    lost_count: int
    avg_priority: float
    avg_purchase_intent: float


class QualitySummary(BaseModel):
    total_sessions: int
    avg_overall_score: float
    pass_rate: float
    prohibited_word_rate: float
    avg_satisfaction_prediction: float
    level_distribution: dict[str, int]
