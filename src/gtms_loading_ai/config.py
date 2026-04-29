from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_TEMPLATE_PATH = ROOT_DIR / 'config' / 'ai-service.template.json'
DEFAULT_LOCAL_PATH = ROOT_DIR / 'config' / 'ai-service.local.json'
DEFAULT_LEGACY_LOCAL_PATH = ROOT_DIR / 'config' / 'ai-service.json'
LEGACY_TEMPLATE_PATH = ROOT_DIR / 'config' / 'loading-rate-ai.template.json'
LEGACY_LOCAL_PATH = ROOT_DIR / 'config' / 'loading-rate-ai.local.json'
LEGACY_SHARED_PATH = ROOT_DIR / 'config' / 'loading-rate-ai.json'
REQUIRED_FIELDS = ('endpoint', 'api_key', 'deployment')
EXPECTED_RUNTIME_DEPLOYMENT = 'gpt-5.4_yfi'


def _resolve_config_target(path: str | Path | None = None) -> Path:
    if path:
        return Path(path)
    if DEFAULT_LOCAL_PATH.exists():
        return DEFAULT_LOCAL_PATH
    if DEFAULT_LEGACY_LOCAL_PATH.exists():
        return DEFAULT_LEGACY_LOCAL_PATH
    if LEGACY_LOCAL_PATH.exists():
        return LEGACY_LOCAL_PATH
    return LEGACY_SHARED_PATH


def load_ai_service_config(path: str | Path | None = None) -> dict[str, Any]:
    target = _resolve_config_target(path)
    with target.open('r', encoding='utf-8') as handle:
        payload = json.load(handle)
    missing = [field for field in REQUIRED_FIELDS if not payload.get(field)]
    if missing:
        raise ValueError(f"loading-rate AI config missing required fields: {', '.join(missing)}")
    return {
        'endpoint': str(payload['endpoint']).rstrip('/'),
        'api_key': str(payload['api_key']),
        'deployment': str(payload['deployment']),
    }


def load_loading_rate_ai_config(path: str | Path | None = None) -> dict[str, Any]:
    return load_ai_service_config(path)


def get_ai_service_config_status(path: str | Path | None = None) -> dict[str, Any]:
    target = _resolve_config_target(path)
    payload = load_ai_service_config(path)
    deployment = str(payload['deployment'])
    return {
        'configured': True,
        'configPath': str(target),
        'deployment': deployment,
        'expectedDeployment': EXPECTED_RUNTIME_DEPLOYMENT,
        'validDeployment': deployment == EXPECTED_RUNTIME_DEPLOYMENT,
    }


def validate_ai_service_deployment(path: str | Path | None = None) -> dict[str, Any]:
    status = get_ai_service_config_status(path)
    if not status['validDeployment']:
        raise ValueError(
            f"AI deployment must be {EXPECTED_RUNTIME_DEPLOYMENT}, got {status['deployment']} from {status['configPath']}"
        )
    return status


def ai_service_config_exists(path: str | Path | None = None) -> bool:
    if path:
        return Path(path).exists()
    return (
        DEFAULT_LOCAL_PATH.exists()
        or DEFAULT_LEGACY_LOCAL_PATH.exists()
        or LEGACY_LOCAL_PATH.exists()
        or LEGACY_SHARED_PATH.exists()
    )


def local_config_exists(path: str | Path | None = None) -> bool:
    return ai_service_config_exists(path)
