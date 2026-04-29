from __future__ import annotations

from gtms_backbone import RoutingCandidate


def rank_candidates(candidates: list[RoutingCandidate]) -> list[RoutingCandidate]:
    return sorted(
        candidates,
        key=lambda candidate: (
            0 if candidate.status.value == 'valid' else 1,
            0 if candidate.constraint_summary.on_time_feasible else 1,
            candidate.projected_unit_cost,
            -candidate.utilization_score,
            candidate.candidate_id,
        ),
    )
