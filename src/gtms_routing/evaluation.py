from __future__ import annotations

from gtms_backbone import RoutingRecommendation, RoutingCandidateStatus, RoutingDynamicSnapshot, RoutingOrderSnapshot

from .adapters import build_order_baseline_summary
from .scorer import rank_candidates


def build_shadow_report(
    order_snapshots: list[RoutingOrderSnapshot],
    dynamic_snapshot: RoutingDynamicSnapshot,
    recommendation: RoutingRecommendation,
) -> dict:
    baseline = recommendation.baseline_summary or build_order_baseline_summary(order_snapshots, dynamic_snapshot)
    ranked = rank_candidates(list(recommendation.candidates))
    best_valid = next((candidate for candidate in ranked if candidate.status is RoutingCandidateStatus.VALID), None)
    recommendation_on_time_rate = 1.0 if best_valid and best_valid.constraint_summary.on_time_feasible else 0.0
    recommendation_total_cost = best_valid.projected_total_cost if best_valid else 0.0
    recommendation_unit_cost = best_valid.projected_unit_cost if best_valid else 0.0
    recommendation_utilization = best_valid.utilization_score if best_valid else 0.0
    on_time_improved = recommendation_on_time_rate > float(baseline.get('baselineOnTimeRate', 0.0))
    cost_improved = recommendation_unit_cost <= float(baseline.get('baselineUnitCost', 0.0))
    return {
        'recommendationId': recommendation.recommendation_id,
        'baseline': baseline,
        'recommendation': {
            'candidateId': best_valid.candidate_id if best_valid else None,
            'status': best_valid.status.value if best_valid else 'none',
            'onTimeRate': round(recommendation_on_time_rate, 4),
            'totalCost': round(recommendation_total_cost, 2),
            'unitCost': round(recommendation_unit_cost, 4),
            'utilization': round(recommendation_utilization, 4),
        },
        'comparison': {
            'onTimeImproved': on_time_improved,
            'costImproved': cost_improved,
            'success': on_time_improved and cost_improved,
        },
    }
