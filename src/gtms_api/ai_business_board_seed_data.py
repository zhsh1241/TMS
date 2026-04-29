from __future__ import annotations

from copy import deepcopy
from typing import Any

from .ai_prediction_seed_data import DEFAULT_PERIOD, PERIODS, PLANTS


DATASET_VERSION = "2026-04-19-ai-business-board-v1"

DOMAIN_DEFINITIONS = [
    {
        "value": "cost-insight",
        "label": "运输成本洞察",
        "description": "围绕工厂运输成本、线路结构和趋势波动生成业务看板。",
        "agentKey": "insight",
        "defaultPlantId": "PLANT-001",
    },
    {
        "value": "exception-alerts",
        "label": "异常预警",
        "description": "围绕异常运单、偏离风险和重点线路生成业务看板。",
        "agentKey": "alert",
        "defaultPlantId": "PLANT-002",
    },
    {
        "value": "carrier-performance",
        "label": "承运商绩效",
        "description": "围绕承运商排名、KPI 和拖累线路生成业务看板。",
        "agentKey": "carrier-performance",
        "defaultPlantId": "PLANT-005",
    },
]

STARTER_PROMPTS_BY_DOMAIN = {
    "cost-insight": [
        "帮我看 3 月上海工厂的运输成本异常，并做一个便于管理层查看的看板。",
        "生成一个突出高成本线路和趋势变化的业务看板。",
        "把当前工厂的成本、装载率和核心解释整理成一个总览页。",
    ],
    "exception-alerts": [
        "生成一个当前工厂高风险异常运单看板，突出最需要优先处理的异常。",
        "帮我做一个异常偏离业务板，包含重点线路、异常金额和解释。",
        "把当前异常按优先级、承运商和发货日期整理成业务看板。",
    ],
    "carrier-performance": [
        "生成一个承运商绩效看板，突出评分、异常率和关键拖累线路。",
        "帮我做一个承运商 KPI 复盘页，便于业务负责人快速查看。",
        "围绕当前工厂承运商表现做一个管理看板，突出 TOP 风险点。",
    ],
}


def build_ai_business_board_workspace() -> dict[str, Any]:
    return {
        "datasetVersion": DATASET_VERSION,
        "defaultPeriod": DEFAULT_PERIOD,
        "defaultDomain": DOMAIN_DEFINITIONS[0]["value"],
        "page": {
            "title": "AI对话驱动业务看板",
            "subtitle": "在明确范围内生成并迭代 GTMS 业务看板。",
        },
        "filterOptions": {
            "periods": list(PERIODS),
            "plants": deepcopy(PLANTS),
            "domains": [
                {
                    "value": item["value"],
                    "label": item["label"],
                    "description": item["description"],
                }
                for item in DOMAIN_DEFINITIONS
            ],
        },
        "domains": deepcopy(DOMAIN_DEFINITIONS),
        "starterPromptsByDomain": deepcopy(STARTER_PROMPTS_BY_DOMAIN),
    }


def needs_ai_business_board_workspace_refresh(workspace: dict[str, Any]) -> bool:
    if not workspace:
        return True
    if workspace.get("datasetVersion") != DATASET_VERSION:
        return True
    if workspace.get("defaultPeriod") != DEFAULT_PERIOD:
        return True
    if workspace.get("defaultDomain") != DOMAIN_DEFINITIONS[0]["value"]:
        return True
    filter_options = workspace.get("filterOptions", {})
    if len(filter_options.get("periods", [])) < len(PERIODS):
        return True
    if len(filter_options.get("plants", [])) < len(PLANTS):
        return True
    if len(filter_options.get("domains", [])) != len(DOMAIN_DEFINITIONS):
        return True
    prompts = workspace.get("starterPromptsByDomain", {})
    if any(not prompts.get(item["value"]) for item in DOMAIN_DEFINITIONS):
        return True
    return False
