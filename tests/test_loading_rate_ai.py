from __future__ import annotations

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
SRC_ROOT = os.path.join(PROJECT_ROOT, 'src')
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

from gtms_backbone import RoutingOrderSnapshot
from gtms_loading_ai import build_loading_rate_ai_result, evaluate_loading_rate_samples
from gtms_loading_ai.config import (
    get_ai_service_config_status,
    load_ai_service_config,
    load_loading_rate_ai_config,
    validate_ai_service_deployment,
)


class LoadingRateAiTests(unittest.TestCase):
    def _missing_config_path(self) -> str:
        return os.path.join(PROJECT_ROOT, 'tests', 'missing-loading-rate-ai-config-do-not-create.json')

    def _write_config(self) -> str:
        config_path = os.path.join(PROJECT_ROOT, 'tests', 'fixtures-loading-rate-ai-config.json')
        with open(config_path, 'w', encoding='utf-8') as handle:
            handle.write('{"endpoint":"https://example.internal","api_key":"secret","deployment":"gpt-5.4_yfi"}')
        return config_path

    def _generic_config_path(self) -> str:
        return os.path.join(PROJECT_ROOT, 'config', 'ai-service.local.json')

    def _snapshot(self) -> RoutingOrderSnapshot:
        now = datetime.now(tz=timezone.utc)
        return RoutingOrderSnapshot(
            order_id='ORD-LR-001',
            trip_no='TRIP-LR-001',
            route_id='ROUTE-LR',
            supplier_id='SUP-LR',
            plant_id='PLANT-LR',
            business_unit='BU-LR',
            requested_currency='USD',
            planned_quantity=100,
            pickup_at=now,
            due_at=now + timedelta(hours=24),
            from_city='Shanghai',
            to_city='Detroit',
            direction='Outbound',
            trailer_type='53ft',
            carrier_id='SUP-LR',
        )

    def test_high_confidence_image_returns_percentage_confidence_and_evidence(self) -> None:
        result = build_loading_rate_ai_result(
            image_data_url='data:image/png;base64,' + ('high-confidence' * 120).encode('utf-8').hex(),
            filename='high.png',
            order_snapshot=self._snapshot(),
            config_path=self._missing_config_path(),
        )
        self.assertEqual(result['status'], 'recognized')
        self.assertIsInstance(result['percentage'], int)
        self.assertGreaterEqual(result['confidence'], 0.8)
        self.assertIn('visualEvidence', result)

    def test_low_confidence_image_abstains(self) -> None:
        result = build_loading_rate_ai_result(
            image_data_url='data:image/png;base64,' + ('low' * 4).encode('utf-8').hex(),
            filename='low.png',
            order_snapshot=self._snapshot(),
            config_path=self._missing_config_path(),
        )
        self.assertEqual(result['status'], 'manual_review_required')
        self.assertIsNone(result['percentage'])
        self.assertLess(result['confidence'], 0.8)
        self.assertIn('manualReviewReason', result)

    def test_evaluation_reports_high_confidence_coverage(self) -> None:
        report = evaluate_loading_rate_samples([
            {'recognized': True, 'confidence': 0.91, 'absent': False},
            {'recognized': True, 'confidence': 0.87, 'absent': False},
            {'recognized': False, 'confidence': 0.42, 'absent': True},
        ])
        self.assertIn('highConfidenceCoverage', report)
        self.assertIn('targetThreshold', report)

    def test_load_loading_rate_ai_config_reads_minimum_fields(self) -> None:
        config_path = self._write_config()
        try:
            config = load_loading_rate_ai_config(config_path)
        finally:
            os.remove(config_path)
        self.assertEqual(config['endpoint'], 'https://example.internal')
        self.assertEqual(config['api_key'], 'secret')
        self.assertEqual(config['deployment'], 'gpt-5.4_yfi')

    def test_shared_ai_service_config_alias_reads_same_fields(self) -> None:
        config_path = self._write_config()
        try:
            config = load_ai_service_config(config_path)
        finally:
            os.remove(config_path)
        self.assertEqual(config['endpoint'], 'https://example.internal')
        self.assertEqual(config['api_key'], 'secret')
        self.assertEqual(config['deployment'], 'gpt-5.4_yfi')

    def test_shared_ai_service_config_prefers_generic_local_filename(self) -> None:
        generic_path = self._generic_config_path()
        backup = None
        if os.path.exists(generic_path):
            with open(generic_path, 'r', encoding='utf-8') as handle:
                backup = handle.read()
        Path(generic_path).parent.mkdir(parents=True, exist_ok=True)
        with open(generic_path, 'w', encoding='utf-8') as handle:
            handle.write('{"endpoint":"https://generic.internal","api_key":"generic-secret","deployment":"gpt-5.4-generic"}')
        try:
            config = load_ai_service_config()
        finally:
            if backup is None:
                os.remove(generic_path)
            else:
                with open(generic_path, 'w', encoding='utf-8') as handle:
                    handle.write(backup)
        self.assertEqual(config['endpoint'], 'https://generic.internal')
        self.assertEqual(config['api_key'], 'generic-secret')
        self.assertEqual(config['deployment'], 'gpt-5.4-generic')

    def test_validate_ai_service_deployment_rejects_non_yfi_deployment(self) -> None:
        config_path = os.path.join(PROJECT_ROOT, 'tests', 'fixtures-loading-rate-ai-invalid-config.json')
        with open(config_path, 'w', encoding='utf-8') as handle:
            handle.write('{"endpoint":"https://example.internal","api_key":"secret","deployment":"gpt-5.4"}')
        try:
            with self.assertRaisesRegex(ValueError, 'gpt-5.4_yfi'):
                validate_ai_service_deployment(config_path)
            status = get_ai_service_config_status(config_path)
        finally:
            os.remove(config_path)
        self.assertEqual(status['deployment'], 'gpt-5.4')
        self.assertFalse(status['validDeployment'])

    def test_azure_fake_client_recognized_path_preserves_contract(self) -> None:
        config_path = self._write_config()
        fake_client = lambda **_: {
            'percentage': 73,
            'confidence': 0.91,
            'visualEvidence': {'summary': 'azure fake recognized', 'previewDataUrl': 'data:image/png;base64,abc', 'overlayBoxes': []},
            'provider': 'azure-gpt-5.4',
            'modelVersion': 'gpt-5.4_yfi',
        }
        try:
            result = build_loading_rate_ai_result(
                image_data_url='data:image/png;base64,abcd',
                filename='azure-high.png',
                order_snapshot=self._snapshot(),
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)
        self.assertEqual(result['status'], 'recognized')
        self.assertEqual(result['percentage'], 73)
        self.assertEqual(result['provider'], 'azure-gpt-5.4')
        self.assertEqual(result['modelVersion'], 'gpt-5.4_yfi')
        self.assertIn('visualEvidence', result)

    def test_azure_fake_client_low_confidence_abstains(self) -> None:
        config_path = self._write_config()
        fake_client = lambda **_: {
            'percentage': 73,
            'confidence': 0.41,
            'visualEvidence': {'summary': 'azure fake low confidence', 'previewDataUrl': 'data:image/png;base64,abc', 'overlayBoxes': []},
            'provider': 'azure-gpt-5.4',
            'modelVersion': 'gpt-5.4_yfi',
        }
        try:
            result = build_loading_rate_ai_result(
                image_data_url='data:image/png;base64,abcd',
                filename='azure-low.png',
                order_snapshot=self._snapshot(),
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)
        self.assertEqual(result['status'], 'manual_review_required')
        self.assertIsNone(result['percentage'])
        self.assertEqual(result['provider'], 'azure-gpt-5.4')
        self.assertIn('manualReviewReason', result)


if __name__ == '__main__':
    unittest.main()
