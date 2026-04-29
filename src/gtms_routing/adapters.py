from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from gtms_backbone import RoutingDynamicSnapshot, RoutingOrderSnapshot

DEFAULT_VEHICLE_CAPACITY = {
    '20ft': 500,
    '40ft': 900,
    '48ft': 1200,
    '53ft': 1500,
}


def estimate_transit_hours(order: RoutingOrderSnapshot) -> float:
    route = order.route_id.upper()
    if 'SHA' in route:
        return 84.0
    if 'MEX' in route and 'DET' in route:
        return 38.0
    if 'MEX' in route and 'HOU' in route:
        return 28.0
    if 'DET' in route and 'MTR' in route:
        return 24.0
    if order.direction.lower() == 'inbound':
        return 42.0
    return 30.0


def build_dynamic_snapshot(
    payload: dict[str, Any] | None,
    order_snapshots: list[RoutingOrderSnapshot],
    *,
    now: datetime | None = None,
) -> RoutingDynamicSnapshot:
    payload = payload or {}
    observed_at = now or datetime.now(tz=timezone.utc)
    traffic_index = float(payload.get('trafficIndex', 1.08))
    vehicle_capacity_by_type = {**DEFAULT_VEHICLE_CAPACITY, **{str(k): int(v) for k, v in payload.get('vehicleCapacityByType', {}).items()}}
    carrier_available_capacity = {
        order.supplier_id: 2 for order in order_snapshots
    }
    carrier_available_capacity.update({str(k): int(v) for k, v in payload.get('carrierAvailableCapacity', {}).items()})
    gps_position_by_carrier = {
        order.carrier_id: f'{order.from_city}->{order.to_city}' for order in order_snapshots
    }
    gps_position_by_carrier.update({str(k): str(v) for k, v in payload.get('gpsPositionByCarrier', {}).items()})
    on_time_risk_by_order = {
        order.order_id: round(min(0.95, max(0.05, (traffic_index - 0.9) / 2.5)), 2)
        for order in order_snapshots
    }
    on_time_risk_by_order.update({str(k): float(v) for k, v in payload.get('onTimeRiskByOrder', {}).items()})
    notes = tuple(str(item) for item in payload.get('notes', []))
    snapshot_id = str(payload.get('snapshotId') or f'dyn-{observed_at.strftime("%Y%m%d%H%M%S")}')
    return RoutingDynamicSnapshot(
        snapshot_id=snapshot_id,
        observed_at=observed_at,
        traffic_index=traffic_index,
        vehicle_capacity_by_type=vehicle_capacity_by_type,
        carrier_available_capacity=carrier_available_capacity,
        gps_position_by_carrier=gps_position_by_carrier,
        on_time_risk_by_order=on_time_risk_by_order,
        notes=notes,
    )


def build_order_baseline_summary(
    order_snapshots: list[RoutingOrderSnapshot],
    dynamic_snapshot: RoutingDynamicSnapshot,
) -> dict[str, Any]:
    if not order_snapshots:
        return {
            'totalOrders': 0,
            'baselineOnTimeRate': 0.0,
            'baselineTotalCost': 0.0,
            'baselineUnitCost': 0.0,
            'baselineUtilization': 0.0,
        }

    total_cost = 0.0
    on_time_hits = 0
    utilization_scores: list[float] = []
    total_qty = 0
    for order in order_snapshots:
        capacity = dynamic_snapshot.vehicle_capacity_by_type.get(order.trailer_type, DEFAULT_VEHICLE_CAPACITY['53ft'])
        total_qty += order.planned_quantity
        route_hours = estimate_transit_hours(order)
        arrival = order.pickup_at + timedelta(hours=route_hours * dynamic_snapshot.traffic_index + 3.0)
        if arrival <= order.due_at:
            on_time_hits += 1
        leg_cost = round(order.planned_quantity * 2.1 + route_hours * 11.5 * dynamic_snapshot.traffic_index, 2)
        total_cost += leg_cost
        utilization_scores.append(min(1.0, order.planned_quantity / max(capacity, 1)))

    return {
        'totalOrders': len(order_snapshots),
        'baselineOnTimeRate': round(on_time_hits / len(order_snapshots), 4),
        'baselineTotalCost': round(total_cost, 2),
        'baselineUnitCost': round(total_cost / max(total_qty, 1), 4),
        'baselineUtilization': round(sum(utilization_scores) / len(utilization_scores), 4),
    }
