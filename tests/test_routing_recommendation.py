from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest

from fastapi.testclient import TestClient

PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
SRC_ROOT = os.path.join(PROJECT_ROOT, 'src')
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

from gtms_api.app import ApiEnvironment, build_app
from gtms_routing import (
    StubAiRoutingPlanner,
    build_dynamic_snapshot,
    build_order_baseline_summary,
    build_shadow_report,
    rank_candidates,
    validate_candidates,
)
from gtms_backbone import RoutingCandidate, RoutingCandidateStatus, RoutingConstraintSummary, RoutingDecisionAction


class RoutingRecommendationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tempdir.name, 'gtms-routing.db')
        self.state_path = os.path.join(self.tempdir.name, 'gtms-routing-state.json')
        self.env = ApiEnvironment(db_path=self.db_path, state_path=self.state_path)
        self.app = build_app(db_path=self.db_path, state_path=self.state_path, client_dir=os.path.join(PROJECT_ROOT, 'client'))
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def _route_merge_order_ids(self) -> list[str]:
        grouped: dict[tuple[str, str], list[str]] = {}
        for order_id in self.env.service.orders:
            item = self.env.serialize_order(order_id)
            key = (item['snapshot']['route_id'], item['supplierId'])
            grouped.setdefault(key, []).append(order_id)
        for order_ids in grouped.values():
            if len(order_ids) >= 2:
                return order_ids[:2]
        return list(self.env.service.orders)[:2]

    def _build_recommendation(self):
        order_ids = self._route_merge_order_ids()
        snapshots = self.env.build_routing_order_snapshots(order_ids)
        dynamic_snapshot = build_dynamic_snapshot({}, snapshots)
        baseline_summary = build_order_baseline_summary(snapshots, dynamic_snapshot)
        planner = StubAiRoutingPlanner()
        candidates = rank_candidates(validate_candidates(planner.generate(snapshots, dynamic_snapshot), snapshots, dynamic_snapshot))
        recommendation = self.env.service.request_routing_recommendation(
            self.env.user_context('planner-1'),
            order_snapshots=snapshots,
            dynamic_snapshot=dynamic_snapshot,
            candidates=candidates,
            ai_provider=planner.provider,
            model_version=planner.model_version,
            prompt_version=planner.prompt_version,
            baseline_summary=baseline_summary,
        )
        return recommendation, snapshots, dynamic_snapshot

    def test_routing_recommendation_persists_across_restart(self) -> None:
        recommendation, _, _ = self._build_recommendation()
        restarted = ApiEnvironment(db_path=self.db_path, state_path=self.state_path)
        self.assertIn(recommendation.recommendation_id, restarted.service.routing_recommendations)
        restored = restarted.service.routing_recommendations[recommendation.recommendation_id]
        self.assertEqual(restored.ai_provider, 'ai-routing-stub')
        self.assertGreaterEqual(len(restored.candidates), 1)

    def test_validator_blocks_infeasible_plans_when_capacity_is_too_low(self) -> None:
        order_ids = self._route_merge_order_ids()
        snapshots = self.env.build_routing_order_snapshots(order_ids)
        dynamic_snapshot = build_dynamic_snapshot({'vehicleCapacityByType': {'53ft': 100, '48ft': 100, '40ft': 100, '20ft': 100}}, snapshots)
        planner = StubAiRoutingPlanner()
        candidates = validate_candidates(planner.generate(snapshots, dynamic_snapshot), snapshots, dynamic_snapshot)
        self.assertTrue(all(candidate.status is RoutingCandidateStatus.INVALID for candidate in candidates))
        self.assertTrue(any('capacity' in ' '.join(candidate.constraint_summary.issues) for candidate in candidates))

    def test_ranking_prefers_valid_candidate_over_cheaper_invalid_candidate(self) -> None:
        expensive_valid = RoutingCandidate(
            candidate_id='VALID',
            status=RoutingCandidateStatus.VALID,
            projected_total_cost=1000.0,
            projected_unit_cost=2.0,
            utilization_score=0.7,
            on_time_score=1.0,
            constraint_summary=RoutingConstraintSummary(True, True, True, True, ()),
            explanation_summary='valid',
            generated_by='test',
        )
        cheap_invalid = RoutingCandidate(
            candidate_id='INVALID',
            status=RoutingCandidateStatus.INVALID,
            projected_total_cost=100.0,
            projected_unit_cost=0.2,
            utilization_score=0.9,
            on_time_score=0.0,
            constraint_summary=RoutingConstraintSummary(False, True, True, True, ('late',)),
            explanation_summary='invalid',
            generated_by='test',
        )
        ranked = rank_candidates([cheap_invalid, expensive_valid])
        self.assertEqual(ranked[0].candidate_id, 'VALID')

    def test_routing_decision_creates_audit_trail(self) -> None:
        recommendation, _, _ = self._build_recommendation()
        valid_candidate = next(candidate for candidate in recommendation.candidates if candidate.status is RoutingCandidateStatus.VALID)
        updated = self.env.service.decide_routing_recommendation(
            self.env.user_context('planner-1'),
            recommendation.recommendation_id,
            action=RoutingDecisionAction.ACCEPT,
            selected_candidate_id=valid_candidate.candidate_id,
            note='ship with merged route',
        )
        self.assertEqual(updated.selected_candidate_id, valid_candidate.candidate_id)
        self.assertEqual(updated.decisions[-1].action, RoutingDecisionAction.ACCEPT)
        self.assertTrue(any(event.entity_type == 'routing_recommendation' and event.action == 'accept' for event in self.env.service.audit_log))
        self.assertIsNotNone(getattr(updated, 'execution_document_id', None))
        self.assertIn(updated.execution_document_id, self.env.service.execution_documents)

    def test_health_check_flags_missing_selected_candidate(self) -> None:
        recommendation, _, _ = self._build_recommendation()
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                'UPDATE routing_recommendations SET selected_candidate_id = ? WHERE recommendation_id = ?',
                ('MISSING-CANDIDATE', recommendation.recommendation_id),
            )
            connection.commit()
        restarted = ApiEnvironment(db_path=self.db_path, state_path=self.state_path)
        report = restarted.service.verify_persistence_health()
        self.assertTrue(any(finding['code'] == 'ROUTING_SELECTED_CANDIDATE_MISSING' for finding in report['findings']))

    def test_accept_is_idempotent_for_same_recommendation_and_candidate(self) -> None:
        recommendation, _, _ = self._build_recommendation()
        valid_candidate = next(candidate for candidate in recommendation.candidates if candidate.status is RoutingCandidateStatus.VALID)
        first = self.env.service.decide_routing_recommendation(
            self.env.user_context('planner-1'),
            recommendation.recommendation_id,
            action=RoutingDecisionAction.ACCEPT,
            selected_candidate_id=valid_candidate.candidate_id,
            note='first accept',
        )
        second = self.env.service.decide_routing_recommendation(
            self.env.user_context('planner-1'),
            recommendation.recommendation_id,
            action=RoutingDecisionAction.ACCEPT,
            selected_candidate_id=valid_candidate.candidate_id,
            note='second accept',
        )
        self.assertEqual(first.execution_document_id, second.execution_document_id)
        self.assertEqual(len(self.env.service.execution_documents), 1)

    def test_execution_document_persists_across_restart(self) -> None:
        recommendation, _, _ = self._build_recommendation()
        valid_candidate = next(candidate for candidate in recommendation.candidates if candidate.status is RoutingCandidateStatus.VALID)
        updated = self.env.service.decide_routing_recommendation(
            self.env.user_context('planner-1'),
            recommendation.recommendation_id,
            action=RoutingDecisionAction.ACCEPT,
            selected_candidate_id=valid_candidate.candidate_id,
            note='persist execution document',
        )
        restarted = ApiEnvironment(db_path=self.db_path, state_path=self.state_path)
        self.assertIn(updated.execution_document_id, restarted.service.execution_documents)
        restored = restarted.service.execution_documents[updated.execution_document_id]
        self.assertEqual(restored.recommendation_id, recommendation.recommendation_id)
        self.assertEqual({link.order_id for link in restored.order_links}, set(recommendation.order_ids))

    def test_shadow_report_and_api_round_trip(self) -> None:
        order_ids = self._route_merge_order_ids()
        created = self.client.post(
            '/api/routing/recommendations',
            headers={'X-GTMS-User': 'planner-1'},
            json={'orderIds': order_ids, 'dynamicSnapshot': {'trafficIndex': 1.02}},
        )
        self.assertEqual(created.status_code, 200)
        payload = created.json()['item']
        self.assertIn('shadowReport', payload)
        self.assertIn('comparison', payload['shadowReport'])
        self.assertGreaterEqual(len(payload['candidates']), 1)

        valid_candidate = next(candidate for candidate in payload['candidates'] if candidate['status'] == 'valid')
        decided = self.client.post(
            f"/api/routing/recommendations/{payload['recommendationId']}/decision",
            headers={'X-GTMS-User': 'planner-1'},
            json={'action': 'accept', 'selectedCandidateId': valid_candidate['candidateId'], 'note': 'manual accept'},
        )
        self.assertEqual(decided.status_code, 200)
        self.assertEqual(decided.json()['item']['selectedCandidateId'], valid_candidate['candidateId'])
        self.assertTrue(decided.json()['item'].get('executionDocumentId'))

        audit = self.client.get(f"/api/routing/recommendations/{payload['recommendationId']}/audit")
        self.assertEqual(audit.status_code, 200)
        self.assertTrue(any(entry['action'] == 'accept' for entry in audit.json()['audit']))


if __name__ == '__main__':
    unittest.main()
