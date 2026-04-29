from __future__ import annotations

import json
from typing import Any, Callable
from urllib import request


class AzureLoadingRateClient:
    def __init__(self, *, endpoint: str, api_key: str, deployment: str, transport: Callable[..., dict[str, Any]] | None = None) -> None:
        self.endpoint = endpoint.rstrip('/')
        self.api_key = api_key
        self.deployment = deployment
        self.transport = transport

    def _responses_url(self) -> str:
        endpoint = self.endpoint.rstrip('/')
        if endpoint.endswith('/v1/responses'):
            return endpoint
        if endpoint.endswith('/v1'):
            return f"{endpoint}/responses"
        return f"{endpoint}/v1/responses"

    def _extract_text(self, raw: dict[str, Any]) -> str:
        candidates: list[str] = []
        if raw.get('output_text'):
            candidates.append(str(raw['output_text']))
        for item in raw.get('output', []) or []:
            for content in item.get('content', []) or []:
                if isinstance(content, dict) and content.get('text'):
                    candidates.append(str(content['text']))
        for text in reversed(candidates):
            stripped = text.strip()
            if stripped.startswith('{') and stripped.endswith('}'):
                return stripped
        return candidates[-1].strip() if candidates else ''

    def infer(self, *, image_data_url: str, filename: str, order_snapshot: Any) -> dict[str, Any]:
        if self.transport is not None:
            return self.transport(
                endpoint=self.endpoint,
                api_key=self.api_key,
                deployment=self.deployment,
                image_data_url=image_data_url,
                filename=filename,
                order_snapshot=order_snapshot,
            )

        url = self._responses_url()
        payload = {
            'model': self.deployment,
            'input': [
                {
                    'role': 'system',
                    'content': [
                        {
                            'type': 'input_text',
                            'text': (
                                'You estimate vehicle loading rate from a single image. '
                                'Return strict JSON with keys: percentage, confidence, visualEvidence, manualReviewReason, provider, modelVersion. '
                                'visualEvidence must contain summary and overlayBoxes. '
                                'If confidence < 0.8, set percentage to null and manualReviewReason to a short reason.'
                                '证据请使用中文输出'
                            ),
                        }
                    ],
                },
                {
                    'role': 'user',
                    'content': [
                        {'type': 'input_text', 'text': f"filename={filename}; order_id={getattr(order_snapshot, 'order_id', 'unknown')}"},
                        {'type': 'input_image', 'image_url': image_data_url},
                    ],
                },
            ],
        }
        req = request.Request(
            url,
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {self.api_key}',
            },
            method='POST',
        )
        with request.urlopen(req, timeout=60) as response:
            raw = json.loads(response.read().decode('utf-8'))
        text = self._extract_text(raw)
        return json.loads(text)
