from models.analysis import (
    OpportunityAnalysis, QualityAnalysis,
    OpportunitySummary, QualitySummary, OpportunityTag, QualityLevel,
)
from config import settings


def summarize_opportunities(results: list[OpportunityAnalysis]) -> OpportunitySummary:
    if not results:
        return OpportunitySummary(
            total_sessions=0, hot_count=0, warm_count=0,
            cold_count=0, lost_count=0, avg_priority=0.0, avg_purchase_intent=0.0,
        )
    tag_counts = {t: 0 for t in OpportunityTag}
    for r in results:
        tag_counts[r.tag] += 1

    return OpportunitySummary(
        total_sessions=len(results),
        hot_count=tag_counts[OpportunityTag.hot],
        warm_count=tag_counts[OpportunityTag.warm],
        cold_count=tag_counts[OpportunityTag.cold],
        lost_count=tag_counts[OpportunityTag.lost],
        avg_priority=round(sum(r.follow_up_priority for r in results) / len(results), 2),
        avg_purchase_intent=round(
            sum(r.purchase_intent.score for r in results) / len(results), 2
        ),
    )


def summarize_quality(results: list[QualityAnalysis]) -> QualitySummary:
    if not results:
        return QualitySummary(
            total_sessions=0, avg_overall_score=0.0, pass_rate=0.0,
            prohibited_word_rate=0.0, avg_satisfaction_prediction=0.0,
            level_distribution={},
        )
    level_dist = {level.value: 0 for level in QualityLevel}
    for r in results:
        level_dist[r.quality_level.value] += 1

    pass_count = sum(
        1 for r in results if r.overall_score >= settings.quality_pass_score
    )
    prohibited_count = sum(1 for r in results if r.prohibited_words.detected)

    return QualitySummary(
        total_sessions=len(results),
        avg_overall_score=round(
            sum(r.overall_score for r in results) / len(results), 2
        ),
        pass_rate=round(pass_count / len(results), 4),
        prohibited_word_rate=round(prohibited_count / len(results), 4),
        avg_satisfaction_prediction=round(
            sum(r.satisfaction_prediction.predicted_score for r in results) / len(results), 2
        ),
        level_distribution=level_dist,
    )
