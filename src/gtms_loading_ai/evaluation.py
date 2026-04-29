from __future__ import annotations

from typing import Any


def evaluate_loading_rate_samples(samples: list[dict[str, Any]], *, threshold: float = 0.8) -> dict[str, Any]:
    total = len(samples)
    if total == 0:
        return {
            'totalSamples': 0,
            'highConfidenceCoverage': 0.0,
            'abstainRate': 0.0,
            'targetThreshold': threshold,
            'passesPilotGate': False,
        }
    high_conf = sum(1 for item in samples if item.get('recognized') and float(item.get('confidence', 0)) >= threshold)
    abstain = sum(1 for item in samples if item.get('absent'))
    coverage = round(high_conf / total, 4)
    return {
        'totalSamples': total,
        'highConfidenceCoverage': coverage,
        'abstainRate': round(abstain / total, 4),
        'targetThreshold': threshold,
        'passesPilotGate': coverage >= threshold,
    }
