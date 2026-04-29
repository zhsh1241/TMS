from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from gtms_backbone import RoutingCandidate, RoutingCandidateStatus, RoutingConstraintSummary, RoutingDynamicSnapshot, RoutingLeg, RoutingOrderSnapshot

from .adapters import DEFAULT_VEHICLE_CAPACITY, estimate_transit_hours


class StubAiRoutingPlanner:
    def __init__(self, *, provider: str = 'ai-routing-stub', model_version: str = 'ai-routing-stub-v1', prompt_version: str = 'routing-prompt-v1') -> None:
        self.provider = provider
        self.model_version = model_version
        self.prompt_version = prompt_version

    def _pick_vehicle_type(self, total_quantity: int, dynamic_snapshot: RoutingDynamicSnapshot) -> tuple[str, int]:
        capacities = dynamic_snapshot.vehicle_capacity_by_type or DEFAULT_VEHICLE_CAPACITY
        for vehicle_type, capacity in sorted(capacities.items(), key=lambda item: item[1]):
            if total_quantity <= capacity:
                return vehicle_type, capacity
        vehicle_type, capacity = max(capacities.items(), key=lambda item: item[1])
        return vehicle_type, capacity

    def _build_leg(self, leg_id: str, orders: list[RoutingOrderSnapshot], dynamic_snapshot: RoutingDynamicSnapshot, *, strategy: str) -> RoutingLeg:
        total_quantity = sum(order.planned_quantity for order in orders)
        vehicle_type, capacity_limit = self._pick_vehicle_type(total_quantity, dynamic_snapshot)
        route_hours = max(estimate_transit_hours(order) for order in orders)
        departure = min(order.pickup_at for order in orders)
        coordination_hours = 1.0 if strategy == 'route_merge' else 2.5 if strategy == 'supplier_merge' else 3.0
        stop_penalty = max(0, len(orders) - 1) * (0.5 if strategy == 'route_merge' else 1.75)
        arrival = departure + timedelta(hours=route_hours * dynamic_snapshot.traffic_index + coordination_hours + stop_penalty)
        cost_multiplier = 0.84 if strategy == 'route_merge' and len(orders) > 1 else 0.93 if strategy == 'supplier_merge' and len(orders) > 1 else 1.0
        projected_total_cost = round((total_quantity * 2.05 + route_hours * 10.5) * dynamic_snapshot.traffic_index * cost_multiplier, 2)
        stops = []
        for order in orders:
            origin = order.from_city or order.route_id
            destination = order.to_city or order.route_id
            if origin not in stops:
                stops.append(origin)
            if destination not in stops:
                stops.append(destination)
        return RoutingLeg(
            leg_id=leg_id,
            merged_order_ids=tuple(order.order_id for order in orders),
            route_id=orders[0].route_id,
            supplier_id=orders[0].supplier_id,
            vehicle_type=vehicle_type,
            stop_sequence=tuple(stops),
            projected_departure_at=departure,
            projected_arrival_at=arrival,
            projected_total_cost=projected_total_cost,
            capacity_used=total_quantity,
            capacity_limit=capacity_limit,
        )

    def _build_candidate(self, candidate_id: str, groups: list[list[RoutingOrderSnapshot]], dynamic_snapshot: RoutingDynamicSnapshot, *, strategy: str) -> RoutingCandidate:
        legs = [self._build_leg(f'{candidate_id}-LEG-{index}', group, dynamic_snapshot, strategy=strategy) for index, group in enumerate(groups, start=1)]
        total_cost = round(sum(leg.projected_total_cost for leg in legs), 2)
        total_quantity = max(1, sum(leg.capacity_used for leg in legs))
        utilization = round(sum(leg.capacity_used / max(leg.capacity_limit, 1) for leg in legs) / max(len(legs), 1), 4)
        return RoutingCandidate(
            candidate_id=candidate_id,
            status=RoutingCandidateStatus.VALID,
            legs=legs,
            projected_total_cost=total_cost,
            projected_unit_cost=round(total_cost / total_quantity, 4),
            utilization_score=utilization,
            on_time_score=0.0,
            constraint_summary=RoutingConstraintSummary(True, True, True, True, ()),
            explanation_summary='',
            generated_by=f'{self.provider}:{strategy}',
            metadata={'strategy': strategy, 'legCount': len(legs)},
        )

    def generate(self, order_snapshots: list[RoutingOrderSnapshot], dynamic_snapshot: RoutingDynamicSnapshot) -> list[RoutingCandidate]:
        if not order_snapshots:
            return []
        by_route: dict[tuple[str, str, str], list[RoutingOrderSnapshot]] = defaultdict(list)
        by_supplier: dict[str, list[RoutingOrderSnapshot]] = defaultdict(list)
        for order in sorted(order_snapshots, key=lambda item: (item.pickup_at, item.order_id)):
            by_route[(order.route_id, order.supplier_id, order.direction)].append(order)
            by_supplier[order.supplier_id].append(order)
        route_groups = list(by_route.values())
        supplier_groups = list(by_supplier.values())
        direct_groups = [[order] for order in sorted(order_snapshots, key=lambda item: item.order_id)]
        return [
            self._build_candidate('REC-ROUTE', route_groups, dynamic_snapshot, strategy='route_merge'),
            self._build_candidate('REC-SUPPLIER', supplier_groups, dynamic_snapshot, strategy='supplier_merge'),
            self._build_candidate('REC-DIRECT', direct_groups, dynamic_snapshot, strategy='direct_shipments'),
        ]
