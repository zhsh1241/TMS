from __future__ import annotations

from gtms_backbone import RoutingCandidate, RoutingConstraintSummary


def explain_candidate(candidate: RoutingCandidate, constraint_summary: RoutingConstraintSummary) -> str:
    issue_text = '；'.join(constraint_summary.issues) if constraint_summary.issues else '全部硬约束通过'
    merged_orders = sum(len(leg.merged_order_ids) for leg in candidate.legs)
    return (
        f"方案 {candidate.candidate_id} 包含 {len(candidate.legs)} 个运输段，覆盖 {merged_orders} 个运单；"
        f"时效={constraint_summary.on_time_feasible}，容量={constraint_summary.capacity_feasible}，"
        f"路线兼容={constraint_summary.route_compatible}，供应商兼容={constraint_summary.supplier_compatible}；"
        f"说明：{issue_text}"
    )
