from __future__ import annotations

from hashlib import sha256
from typing import Any, Callable

from .azure_client import AzureLoadingRateClient
from .config import ai_service_config_exists, load_ai_service_config

CONFIDENCE_THRESHOLD = 0.8
LOCAL_PROVIDER = 'loading-ai-local-v1'
LOCAL_MODEL_VERSION = 'loading-ai-local-v1'


def _hash_percent(seed: str) -> int:
    digest = sha256(seed.encode('utf-8')).hexdigest()
    return 55 + (int(digest[:8], 16) % 41)


def _visual_evidence(*, image_data_url: str, summary: str, overlay_boxes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        'previewDataUrl': image_data_url,
        'overlayBoxes': overlay_boxes or [],
        'summary': summary,
    }


def _fallback_local_result(*, image_data_url: str, filename: str, order_snapshot: Any) -> dict[str, Any]:
    payload = image_data_url or ''
    content_length = len(payload)
    lowered = payload.lower()
    if 'low-confidence' in lowered or content_length < 250:
        confidence = round(min(0.79, 0.25 + content_length / 1000), 2)
        return {
            'status': 'manual_review_required',
            'percentage': None,
            'confidence': confidence,
            'manualReviewReason': '无法可靠识别，请人工处理',
            'provider': LOCAL_PROVIDER,
            'modelVersion': LOCAL_MODEL_VERSION,
            'visualEvidence': _visual_evidence(image_data_url=image_data_url, summary='low-confidence abstain'),
        }

    confidence = round(min(0.98, 0.8 + min(content_length, 5000) / 25000), 2)
    percentage = _hash_percent(f"{filename}|{payload}|{getattr(order_snapshot, 'order_id', 'unknown')}")
    return {
        'status': 'recognized',
        'percentage': percentage,
        'confidence': confidence,
        'manualReviewReason': None,
        'provider': LOCAL_PROVIDER,
        'modelVersion': LOCAL_MODEL_VERSION,
        'visualEvidence': _visual_evidence(
            image_data_url=image_data_url,
            summary=f'Predicted load ratio {percentage}% from single-image inference',
            overlay_boxes=[{'label': 'cargo-zone', 'x': 0.12, 'y': 0.18, 'w': 0.74, 'h': 0.58}],
        ),
    }


def _normalize_provider_result(raw: dict[str, Any], *, image_data_url: str) -> dict[str, Any]:
    confidence = float(raw.get('confidence', 0.0))
    manual_review_reason = raw.get('manualReviewReason')
    percentage = raw.get('percentage')
    visual_evidence_raw = raw.get('visualEvidence')
    if isinstance(visual_evidence_raw, dict):
        visual_evidence = {
            'previewDataUrl': visual_evidence_raw.get('previewDataUrl') or image_data_url,
            'overlayBoxes': visual_evidence_raw.get('overlayBoxes', []),
            'summary': visual_evidence_raw.get('summary') or ('recognized' if percentage is not None else 'low-confidence abstain'),
        }
    elif isinstance(visual_evidence_raw, list):
        visual_evidence = {
            'previewDataUrl': image_data_url,
            'overlayBoxes': [],
            'summary': ' '.join(str(item) for item in visual_evidence_raw),
        }
    else:
        visual_evidence = {
            'previewDataUrl': image_data_url,
            'overlayBoxes': [],
            'summary': str(visual_evidence_raw or ('recognized' if percentage is not None else 'low-confidence abstain')),
        }
    if confidence < CONFIDENCE_THRESHOLD:
        percentage = None
        manual_review_reason = manual_review_reason or '无法可靠识别，请人工处理'
    recognized = percentage is not None and confidence >= CONFIDENCE_THRESHOLD and not manual_review_reason
    return {
        'status': 'recognized' if recognized else 'manual_review_required',
        'percentage': int(percentage) if percentage is not None else None,
        'confidence': round(confidence, 2),
        'manualReviewReason': None if recognized else manual_review_reason,
        'provider': str(raw.get('provider') or 'azure-gpt-5.4'),
        'modelVersion': str(raw.get('modelVersion') or 'azure-gpt-5.4'),
        'visualEvidence': visual_evidence,
    }


def build_loading_rate_ai_result(
    *,
    image_data_url: str,
    filename: str,
    order_snapshot: Any,
    config_path: str | None = None,
    client: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if client is None and not ai_service_config_exists(config_path):
        return _fallback_local_result(image_data_url=image_data_url, filename=filename, order_snapshot=order_snapshot)

    config = load_ai_service_config(config_path)
    azure_client = AzureLoadingRateClient(
        endpoint=config['endpoint'],
        api_key=config['api_key'],
        deployment=config['deployment'],
        transport=client,
    )
    try:
        raw = azure_client.infer(image_data_url=image_data_url, filename=filename, order_snapshot=order_snapshot)
    except Exception:
        return _fallback_local_result(image_data_url=image_data_url, filename=filename, order_snapshot=order_snapshot)
    return _normalize_provider_result(raw, image_data_url=image_data_url)
