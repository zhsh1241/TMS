from __future__ import annotations

from gtms_backbone import RoutingCandidate, RoutingCandidateStatus, RoutingConstraintSummary, RoutingDynamicSnapshot, RoutingOrderSnapshot

from .explainer import explain_candidate


def validate_candidates(
    candidates: list[RoutingCandidate],
    order_snapshots: list[RoutingOrderSnapshot],
    dynamic_snapshot: RoutingDynamicSnapshot,
) -> list[RoutingCandidate]:
    order_map = {order.order_id: order for order in order_snapshots}
    for candidate in candidates:
        issues: list[str] = []
        route_compatible = True
        supplier_compatible = True
        capacity_feasible = True
        on_time_feasible = True
        supplier_leg_counts: dict[str, int] = {}

        for leg in candidate.legs:
            leg_orders = [order_map[order_id] for order_id in leg.merged_order_ids if order_id in order_map]
            if len(leg_orders) != len(leg.merged_order_ids):
                issues.append(f'leg {leg.leg_id} has unknown orders')
                on_time_feasible = False
                route_compatible = False
                supplier_compatible = False
                continue
            if any(order.route_id != leg.route_id for order in leg_orders):
                route_compatible = False
                issues.append(f'leg {leg.leg_id} mixes different routes')
            if any(order.supplier_id != leg.supplier_id for order in leg_orders):
                supplier_compatible = False
                issues.append(f'leg {leg.leg_id} mixes different suppliers')
            if leg.capacity_used > leg.capacity_limit:
                capacity_feasible = False
                issues.append(f'leg {leg.leg_id} exceeds vehicle capacity')
            due_at = min(order.due_at for order in leg_orders)
            if leg.projected_arrival_at > due_at:
                on_time_feasible = False
                issues.append(f'leg {leg.leg_id} misses earliest due time')
            supplier_leg_counts[leg.supplier_id] = supplier_leg_counts.get(leg.supplier_id, 0) + 1

        for supplier_id, leg_count in supplier_leg_counts.items():
            allowed = dynamic_snapshot.carrier_available_capacity.get(supplier_id, 0)
            if leg_count > allowed:
                capacity_feasible = False
                issues.append(f'supplier {supplier_id} capacity exhausted ({leg_count}>{allowed})')

        constraint_summary = RoutingConstraintSummary(
            on_time_feasible=on_time_feasible,
            capacity_feasible=capacity_feasible,
            route_compatible=route_compatible,
            supplier_compatible=supplier_compatible,
            issues=tuple(issues),
        )
        candidate.constraint_summary = constraint_summary
        candidate.status = (
            RoutingCandidateStatus.VALID
            if all((on_time_feasible, capacity_feasible, route_compatible, supplier_compatible))
            else RoutingCandidateStatus.INVALID
        )
        candidate.on_time_score = 1.0 if on_time_feasible else 0.0
        candidate.explanation_summary = explain_candidate(candidate, constraint_summary)
    return candidates
