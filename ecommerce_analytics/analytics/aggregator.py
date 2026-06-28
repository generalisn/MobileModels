"""数据聚合器：坐席绩效、店铺概览、商机漏斗"""

from __future__ import annotations
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from ..models.opportunity import Opportunity, OpportunityLevel, IntentType
from ..models.quality import QualityReport, ViolationType


def aggregate_shop_overview(
    reports: List[QualityReport],
    opportunities: List[Opportunity],
    period_days: int = 7,
) -> Dict:
    """
    店铺维度概览报表。
    返回：会话数、均分、违规数、商机数、转化率估算等。
    """
    if not reports and not opportunities:
        return {}

    total_sessions = len(reports)
    avg_quality_score = (
        sum(r.score.total_score for r in reports) / total_sessions
        if total_sessions else 0.0
    )

    grade_dist = Counter(r.score.grade for r in reports)
    violation_types = Counter(
        v.violation_type.value
        for r in reports
        for v in r.violations
    )

    resolved_count = sum(1 for r in reports if r.is_resolved)
    resolution_rate = resolved_count / total_sessions if total_sessions else 0.0

    # 商机漏斗
    opp_by_level = Counter(o.level.value for o in opportunities)
    high_opps = opp_by_level.get(OpportunityLevel.HIGH.value, 0)
    medium_opps = opp_by_level.get(OpportunityLevel.MEDIUM.value, 0)
    low_opps = opp_by_level.get(OpportunityLevel.LOW.value, 0)

    intent_dist = Counter(
        sig.intent_type.value
        for o in opportunities
        for sig in o.intent_signals[:1]  # 主意图
    )

    avg_opp_score = (
        sum(o.score for o in opportunities) / len(opportunities)
        if opportunities else 0.0
    )

    return {
        "period_days": period_days,
        "total_sessions": total_sessions,
        "quality": {
            "avg_score": round(avg_quality_score, 2),
            "grade_distribution": dict(grade_dist),
            "resolved_rate": round(resolution_rate, 4),
            "top_violations": dict(violation_types.most_common(5)),
        },
        "opportunity": {
            "total": len(opportunities),
            "high_value": high_opps,
            "medium_value": medium_opps,
            "low_value": low_opps,
            "avg_score": round(avg_opp_score, 4),
            "intent_distribution": dict(intent_dist.most_common(5)),
        },
    }


def aggregate_agent_performance(
    reports: List[QualityReport],
) -> List[Dict]:
    """
    坐席维度绩效汇总，返回每个坐席的统计结果，按均分降序排列。
    """
    agent_data: Dict[str, List[QualityReport]] = defaultdict(list)
    for r in reports:
        if r.agent_id:
            agent_data[r.agent_id].append(r)

    result = []
    for agent_id, agent_reports in agent_data.items():
        n = len(agent_reports)
        scores = [r.score.total_score for r in agent_reports]
        avg_score = sum(scores) / n
        grades = Counter(r.score.grade for r in agent_reports)

        violation_count = sum(len(r.violations) for r in agent_reports)
        critical_violations = sum(
            1 for r in agent_reports
            for v in r.violations
            if v.severity == "critical"
        )

        resolved = sum(1 for r in agent_reports if r.is_resolved)
        avg_customer_sentiment = sum(
            r.customer_sentiment_avg for r in agent_reports
        ) / n

        result.append({
            "agent_id": agent_id,
            "session_count": n,
            "avg_score": round(avg_score, 2),
            "max_score": round(max(scores), 2),
            "min_score": round(min(scores), 2),
            "grade_distribution": dict(grades),
            "resolution_rate": round(resolved / n, 4),
            "violation_count": violation_count,
            "critical_violation_count": critical_violations,
            "avg_customer_sentiment": round(avg_customer_sentiment, 3),
            "rank_hint": "需关注" if avg_score < 60 or critical_violations > 0 else "正常",
        })

    result.sort(key=lambda x: x["avg_score"], reverse=True)
    for i, item in enumerate(result):
        item["rank"] = i + 1
    return result


def build_trend_report(
    reports: List[QualityReport],
    opportunities: List[Opportunity],
    granularity: str = "day",  # "day" | "week"
) -> Dict[str, List[Dict]]:
    """
    趋势报告：按天/周聚合会话量、均分、商机数。
    """
    def bucket(dt: datetime) -> str:
        if granularity == "week":
            monday = dt - timedelta(days=dt.weekday())
            return monday.strftime("%Y-%m-%d")
        return dt.strftime("%Y-%m-%d")

    quality_by_bucket: Dict[str, List[float]] = defaultdict(list)
    for r in reports:
        key = bucket(r.inspected_at)
        quality_by_bucket[key].append(r.score.total_score)

    opp_by_bucket: Dict[str, int] = Counter(
        bucket(o.detected_at) for o in opportunities
    )

    all_keys = sorted(
        set(quality_by_bucket.keys()) | set(opp_by_bucket.keys())
    )

    quality_trend = []
    opp_trend = []
    for key in all_keys:
        scores = quality_by_bucket.get(key, [])
        quality_trend.append({
            "date": key,
            "session_count": len(scores),
            "avg_score": round(sum(scores) / len(scores), 2) if scores else None,
        })
        opp_trend.append({
            "date": key,
            "opportunity_count": opp_by_bucket.get(key, 0),
        })

    return {
        "quality_trend": quality_trend,
        "opportunity_trend": opp_trend,
    }
