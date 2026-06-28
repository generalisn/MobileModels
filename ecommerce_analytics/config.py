"""系统配置"""

from dataclasses import dataclass, field
from typing import List


@dataclass
class OpportunityConfig:
    # 商机评分权重
    weight_purchase_intent: float = 0.40
    weight_product_interest: float = 0.25
    weight_price_inquiry: float = 0.20
    weight_competitor_mention: float = 0.10
    weight_urgency: float = 0.05

    # 评分阈值
    high_value_threshold: float = 0.75
    medium_value_threshold: float = 0.45

    # 高意向购买关键词
    purchase_keywords: List[str] = field(default_factory=lambda: [
        "想买", "购买", "下单", "买一个", "拍下", "怎么付款", "支付", "订单",
        "加购", "立即购买", "买了", "付了", "成交", "要买", "准备买",
        "能发货吗", "几天到", "快递", "物流", "发到", "寄到",
    ])
    # 比价/竞品关键词
    competitor_keywords: List[str] = field(default_factory=lambda: [
        "其他家", "别家", "比较", "竞品", "对手", "淘宝", "京东", "拼多多",
        "便宜点", "价格差", "哪家好", "更便宜", "打折", "优惠券",
    ])
    # 紧迫性关键词
    urgency_keywords: List[str] = field(default_factory=lambda: [
        "急需", "尽快", "今天", "明天", "马上", "立刻", "快点", "赶时间",
        "最快", "当天", "今晚", "紧急",
    ])
    # 价格敏感关键词
    price_keywords: List[str] = field(default_factory=lambda: [
        "多少钱", "价格", "费用", "收费", "报价", "优惠", "折扣", "满减",
        "活动", "促销", "返现", "红包", "券", "便宜", "贵", "划算",
    ])


@dataclass
class QualityConfig:
    # 违禁词 (合规检查)
    forbidden_words: List[str] = field(default_factory=lambda: [
        "傻瓜", "白痴", "笨蛋", "蠢", "闭嘴", "不管", "随便", "爱咋咋地",
        "投诉不了", "没办法", "不可能", "绝对不", "你自己的问题",
    ])
    # 必要服务用语 (话术检查)
    required_greetings: List[str] = field(default_factory=lambda: [
        "您好", "你好", "欢迎", "感谢", "请问",
    ])
    required_closings: List[str] = field(default_factory=lambda: [
        "感谢您", "谢谢", "满意", "服务", "再见", "拜拜",
    ])
    # 响应时效 (秒)
    first_response_sla: int = 60       # 首次响应 ≤ 60s
    avg_response_sla: int = 120        # 平均响应 ≤ 120s
    resolution_sla: int = 600          # 会话解决 ≤ 10min

    # 情感负向阈值 (客户侧)
    negative_sentiment_threshold: float = -0.3

    # 质检评分满分
    total_score: int = 100
    score_weights: dict = field(default_factory=lambda: {
        "compliance": 30,      # 合规 30分
        "script":     25,      # 话术 25分
        "response":   20,      # 响应时效 20分
        "sentiment":  15,      # 客户情感 15分
        "resolution": 10,      # 问题解决 10分
    })


@dataclass
class AlertConfig:
    # 实时告警规则
    opportunity_alert_threshold: float = 0.80   # 高价值商机实时提醒
    negative_sentiment_alert: float = -0.60     # 客户强烈负面情绪告警
    response_delay_alert: int = 180             # 超时未回复秒数
    forbidden_word_alert: bool = True           # 违禁词即时告警


@dataclass
class SystemConfig:
    opportunity: OpportunityConfig = field(default_factory=OpportunityConfig)
    quality: QualityConfig = field(default_factory=QualityConfig)
    alert: AlertConfig = field(default_factory=AlertConfig)


DEFAULT_CONFIG = SystemConfig()
