from __future__ import annotations

from copy import deepcopy
import json
from typing import Any, Callable
from urllib.parse import urlparse

from .ai_prediction import AiPredictionClient
from .config import ai_service_config_exists, load_ai_service_config


LOCAL_PROVIDER = "ai-business-board-local-v1"
LOCAL_MODEL_VERSION = "ai-business-board-local-v1"
SUPPORTED_MODULE_TYPES = ("metric_group", "table", "chart", "ai_summary", "insight_list")
REQUIRED_MODULE_TYPES = ("metric_group", "table", "chart", "ai_summary")
SUPPORTED_CANVAS_VARIANTS = ("two-column", "single-column")
SUPPORTED_DENSITIES = ("comfortable", "compact")
SUPPORTED_VISUAL_PRIORITIES = ("hero", "primary", "secondary")
SUPPORTED_RENDER_VARIANTS = ("default", "spotlight", "compact", "dense")
SUPPORTED_SECTION_ZONES = ("hero", "main", "support")
SUPPORTED_SECTION_EMPHASIS = ("high", "medium", "low")

TEMPLATE_REGISTRY = {
    "executive-overview": {
        "label": "管理总览模板",
        "selectionReason": "适合管理层、汇报、总览类需求。",
        "layout": {"canvasVariant": "two-column", "density": "comfortable"},
        "sections": [
            {"group": "总览", "zone": "hero", "order": 1, "columnSpan": 2, "emphasis": "high", "aboveFold": True, "defaultCollapsed": False},
            {"group": "趋势与结构", "zone": "main", "order": 2, "columnSpan": 2, "emphasis": "high", "aboveFold": True, "defaultCollapsed": False},
            {"group": "重点结论", "zone": "main", "order": 3, "columnSpan": 1, "emphasis": "medium", "aboveFold": False, "defaultCollapsed": False},
            {"group": "解释", "zone": "main", "order": 4, "columnSpan": 1, "emphasis": "medium", "aboveFold": False, "defaultCollapsed": False},
            {"group": "明细", "zone": "support", "order": 5, "columnSpan": 2, "emphasis": "low", "aboveFold": False, "defaultCollapsed": True},
        ],
        "moduleDefaults": {
            "metric_group": {"group": "总览", "visualPriority": "hero", "renderVariant": "spotlight", "description": "先快速回答管理层最关心的核心指标变化。", "defaultCollapsed": False, "badge": "Overview", "order": 1, "title": "关键指标总览"},
            "ai_summary": {"group": "解释", "visualPriority": "primary", "renderVariant": "default", "description": "用自然语言整合指标、定位和趋势依据。", "defaultCollapsed": False, "badge": "Summary", "order": 2, "title": "管理摘要"},
            "chart": {"group": "趋势与结构", "visualPriority": "primary", "renderVariant": "default", "description": "同时解释趋势变化与结构分布。", "defaultCollapsed": False, "badge": "Trend", "order": 3, "title": "趋势与结构图"},
            "insight_list": {"group": "重点结论", "visualPriority": "secondary", "renderVariant": "compact", "description": "提炼适合快速扫读的重点判断。", "defaultCollapsed": False, "badge": "Insight", "order": 4, "title": "重点结论"},
            "table": {"group": "明细", "visualPriority": "secondary", "renderVariant": "dense", "description": "保留关键对象明细，供下钻追问。", "defaultCollapsed": True, "badge": "Detail", "order": 5, "title": "支撑明细"},
        },
    },
    "anomaly-investigation": {
        "label": "异常分析模板",
        "selectionReason": "适合异常、风险、原因排查类需求。",
        "layout": {"canvasVariant": "two-column", "density": "comfortable"},
        "sections": [
            {"group": "风险总览", "zone": "hero", "order": 1, "columnSpan": 2, "emphasis": "high", "aboveFold": True, "defaultCollapsed": False},
            {"group": "异常定位", "zone": "main", "order": 2, "columnSpan": 2, "emphasis": "high", "aboveFold": True, "defaultCollapsed": False},
            {"group": "原因解释", "zone": "main", "order": 3, "columnSpan": 1, "emphasis": "medium", "aboveFold": False, "defaultCollapsed": False},
            {"group": "支撑明细", "zone": "support", "order": 4, "columnSpan": 2, "emphasis": "low", "aboveFold": False, "defaultCollapsed": False},
        ],
        "moduleDefaults": {
            "metric_group": {"group": "风险总览", "visualPriority": "hero", "renderVariant": "spotlight", "description": "先看风险规模与异常严重度。", "defaultCollapsed": False, "badge": "Risk", "order": 1, "title": "风险指标总览"},
            "table": {"group": "异常定位", "visualPriority": "primary", "renderVariant": "dense", "description": "先定位异常对象，再决定下钻方向。", "defaultCollapsed": False, "badge": "Locate", "order": 2, "title": "异常对象定位"},
            "chart": {"group": "异常定位", "visualPriority": "primary", "renderVariant": "default", "description": "通过趋势/偏离图判断异常是否持续。", "defaultCollapsed": False, "badge": "Deviation", "order": 3, "title": "异常偏离趋势"},
            "ai_summary": {"group": "原因解释", "visualPriority": "primary", "renderVariant": "default", "description": "解释异常的主要原因链。", "defaultCollapsed": False, "badge": "Cause", "order": 4, "title": "异常原因解释"},
            "insight_list": {"group": "支撑明细", "visualPriority": "secondary", "renderVariant": "compact", "description": "补充重点提示与处理建议。", "defaultCollapsed": True, "badge": "Hints", "order": 5, "title": "排查提示"},
        },
    },
    "comparison-board": {
        "label": "对比分析模板",
        "selectionReason": "适合工厂/时间/对象对比类需求。",
        "layout": {"canvasVariant": "two-column", "density": "compact"},
        "sections": [
            {"group": "对比总览", "zone": "hero", "order": 1, "columnSpan": 2, "emphasis": "high", "aboveFold": True, "defaultCollapsed": False},
            {"group": "对比趋势", "zone": "main", "order": 2, "columnSpan": 2, "emphasis": "high", "aboveFold": True, "defaultCollapsed": False},
            {"group": "差异解释", "zone": "main", "order": 3, "columnSpan": 1, "emphasis": "medium", "aboveFold": False, "defaultCollapsed": False},
            {"group": "对比明细", "zone": "support", "order": 4, "columnSpan": 2, "emphasis": "low", "aboveFold": False, "defaultCollapsed": True},
        ],
        "moduleDefaults": {
            "metric_group": {"group": "对比总览", "visualPriority": "hero", "renderVariant": "spotlight", "description": "快速看到对比差异最大的指标。", "defaultCollapsed": False, "badge": "Compare", "order": 1, "title": "对比指标总览"},
            "chart": {"group": "对比趋势", "visualPriority": "primary", "renderVariant": "default", "description": "优先展示趋势与差异曲线。", "defaultCollapsed": False, "badge": "Trend", "order": 2, "title": "对比趋势图"},
            "ai_summary": {"group": "差异解释", "visualPriority": "primary", "renderVariant": "default", "description": "解释为什么会出现差异。", "defaultCollapsed": False, "badge": "Gap", "order": 3, "title": "差异解释"},
            "table": {"group": "对比明细", "visualPriority": "secondary", "renderVariant": "dense", "description": "保留对比支撑明细。", "defaultCollapsed": True, "badge": "Detail", "order": 4, "title": "对比明细"},
            "insight_list": {"group": "差异解释", "visualPriority": "secondary", "renderVariant": "compact", "description": "提炼差异要点。", "defaultCollapsed": False, "badge": "Key", "order": 5, "title": "差异要点"},
        },
    },
    "detail-drilldown": {
        "label": "明细钻取模板",
        "selectionReason": "适合某条线路/某个对象的下钻分析。",
        "layout": {"canvasVariant": "single-column", "density": "compact"},
        "sections": [
            {"group": "对象总览", "zone": "hero", "order": 1, "columnSpan": 2, "emphasis": "high", "aboveFold": True, "defaultCollapsed": False},
            {"group": "对象明细", "zone": "main", "order": 2, "columnSpan": 2, "emphasis": "high", "aboveFold": True, "defaultCollapsed": False},
            {"group": "趋势解释", "zone": "main", "order": 3, "columnSpan": 2, "emphasis": "medium", "aboveFold": False, "defaultCollapsed": False},
            {"group": "补充提示", "zone": "support", "order": 4, "columnSpan": 2, "emphasis": "low", "aboveFold": False, "defaultCollapsed": True},
        ],
        "moduleDefaults": {
            "metric_group": {"group": "对象总览", "visualPriority": "hero", "renderVariant": "spotlight", "description": "先确认当前对象核心状态。", "defaultCollapsed": False, "badge": "Focus", "order": 1, "title": "对象总览"},
            "table": {"group": "对象明细", "visualPriority": "primary", "renderVariant": "dense", "description": "详细查看对象明细。", "defaultCollapsed": False, "badge": "Rows", "order": 2, "title": "对象明细"},
            "chart": {"group": "趋势解释", "visualPriority": "primary", "renderVariant": "default", "description": "用趋势说明当前对象的变化。", "defaultCollapsed": False, "badge": "Trend", "order": 3, "title": "趋势解释"},
            "ai_summary": {"group": "趋势解释", "visualPriority": "primary", "renderVariant": "default", "description": "解释该对象值得关注的原因。", "defaultCollapsed": False, "badge": "Explain", "order": 4, "title": "钻取解释"},
            "insight_list": {"group": "补充提示", "visualPriority": "secondary", "renderVariant": "compact", "description": "补充后续追问与观察提示。", "defaultCollapsed": True, "badge": "Hints", "order": 5, "title": "补充提示"},
        },
    },
}

DOMAIN_REGISTRY = {
    "cost-insight": {
        "agentKey": "insight",
        "label": "运输成本洞察",
        "boardTitle": "运输成本业务看板",
        "scopeNotice": "当前只在已选工厂与时间范围内分析 GTMS 运输成本相关数据。",
    },
    "exception-alerts": {
        "agentKey": "alert",
        "label": "异常预警",
        "boardTitle": "异常风险业务看板",
        "scopeNotice": "当前只在已选工厂与时间范围内分析 GTMS 异常运单与偏离数据。",
    },
    "carrier-performance": {
        "agentKey": "carrier-performance",
        "label": "承运商绩效",
        "boardTitle": "承运商绩效业务看板",
        "scopeNotice": "当前只在已选工厂与时间范围内分析 GTMS 承运商绩效与 KPI 数据。",
    },
}


def build_ai_business_board_result(
    *,
    question: str,
    filters: dict[str, Any],
    board_workspace: dict[str, Any],
    ai_prediction_workspace: dict[str, Any],
    current_session: dict[str, Any] | None = None,
    config_path: str | None = None,
    client: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    fallback = _build_fallback_result(
        question=question,
        filters=filters,
        board_workspace=board_workspace,
        ai_prediction_workspace=ai_prediction_workspace,
        current_session=current_session,
    )
    if fallback["guardrailStatus"] != "passed":
        return fallback
    if client is None and not ai_service_config_exists(config_path):
        return fallback

    domain = str(filters.get("domain") or "")
    domain_meta = DOMAIN_REGISTRY[domain]
    context_payload = _build_llm_context(
        question=question,
        filters=filters,
        domain_meta=domain_meta,
        board_workspace=board_workspace,
        fallback=fallback,
        current_session=current_session,
    )
    try:
        config = load_ai_service_config(config_path)
        ai_client = AiPredictionClient(
            endpoint=config["endpoint"],
            api_key=config["api_key"],
            deployment=config["deployment"],
            transport=client,
        )
        raw = ai_client.query(
            prompt_profile=f"business-board-{domain}",
            skill="board_generation",
            agent_label=str(domain_meta["label"] or domain),
            system_prompt=_board_system_prompt(domain_meta, bool(current_session)),
            question=question,
            context_payload=context_payload,
        )
        return _normalize_board_result(
            raw,
            fallback,
            deployment=config["deployment"],
            endpoint=config["endpoint"],
            question=question,
            current_session=current_session,
        )
    except Exception:
        return fallback


def _build_fallback_result(
    *,
    question: str,
    filters: dict[str, Any],
    board_workspace: dict[str, Any],
    ai_prediction_workspace: dict[str, Any],
    current_session: dict[str, Any] | None,
) -> dict[str, Any]:
    domain = str(filters.get("domain") or "")
    domain_meta = DOMAIN_REGISTRY.get(domain)
    if domain_meta is None:
        raise ValueError(f"unknown AI business board domain: {domain}")

    period = str(filters.get("period") or "")
    plant_id = str(filters.get("plantId") or "")
    plant_meta = _plant_meta(ai_prediction_workspace, plant_id)
    prediction_view = _prediction_view(ai_prediction_workspace, domain_meta["agentKey"], period, plant_id)
    if not prediction_view:
        return _guardrail_result(
            reason="missing_domain_view",
            question=question,
            filters=filters,
            board_workspace=board_workspace,
            ai_prediction_workspace=ai_prediction_workspace,
            current_session=current_session,
        )

    center_pane = prediction_view.get("centerPane", {})
    if not center_pane.get("metricCards") or not center_pane.get("charts"):
        return _guardrail_result(
            reason="missing_visual_evidence",
            question=question,
            filters=filters,
            board_workspace=board_workspace,
            ai_prediction_workspace=ai_prediction_workspace,
            current_session=current_session,
        )

    directives = _question_directives(question)
    template_key, template_reason = _select_template(question, domain)
    data_refs = _data_refs(filters, plant_meta, domain_meta["agentKey"], prediction_view.get("leftPane", {}).get("selectedId"))
    template = deepcopy(prediction_view.get("answerTemplates", {}).get("default", {}))
    prompts = _starter_prompts(board_workspace, domain)
    board = {
        "title": _board_title(period, plant_meta["label"], domain_meta["boardTitle"], directives),
        "summary": _board_summary(template, plant_meta["label"], period, directives, bool(current_session)),
        "layout": {"canvasVariant": "two-column", "density": "comfortable"},
        "template": _template_metadata(template_key, template_reason),
        "scope": {
            "period": period,
            "plantId": plant_id,
            "plantLabel": plant_meta["label"],
            "domain": domain,
            "domainLabel": domain_meta["label"],
        },
        "suggestedQuestions": prompts,
        "modules": [
            _scope_notice_module(filters, plant_meta, domain_meta, data_refs),
            _metric_group_module(center_pane.get("metricCards", []), domain, data_refs),
            _table_module(domain, prediction_view, data_refs, directives["row_limit"]),
            _chart_module(center_pane.get("charts", []), domain, data_refs),
            _insight_list_module(domain, prediction_view, template, data_refs),
            _summary_module(template, prompts, data_refs, directives, bool(current_session)),
        ],
    }
    board = _apply_template_defaults(board, template_key)

    previous_board = deepcopy((current_session or {}).get("board") or {})
    patch_ops = _compute_patch_ops(previous_board, board, question)
    return {
        "board": board,
        "patchOps": patch_ops,
        "assistantMessage": _assistant_message(board, patch_ops, bool(current_session)),
        "source": "fallback",
        "provider": LOCAL_PROVIDER,
        "modelVersion": LOCAL_MODEL_VERSION,
        "guardrailStatus": "passed",
        "guardrailReason": None,
    }


def _board_system_prompt(domain_meta: dict[str, Any], has_previous_session: bool) -> str:
    mode = "incremental update" if has_previous_session else "first board generation"
    return (
        "You are a GTMS business-board planning agent. "
        "Read the supplied structured GTMS context and return strict JSON only. "
        "Do not invent unsupported data fields, modules, or actions. "
        "You may only use module types: metric_group, table, chart, ai_summary, insight_list. "
        "Always preserve the need for scope_notice outside the plan. "
        "Return keys: boardTitle, boardSummary, boardLayout, modulePlan, insightBullets, followupQuestions, tableRowLimit, provider, modelVersion. "
        "boardLayout must be an object with keys: canvasVariant, density, sectionPlan. "
        "canvasVariant must be one of: two-column, single-column. "
        "density must be one of: comfortable, compact. "
        "sectionPlan must be an array of objects with keys: group, zone, order, columnSpan, emphasis, aboveFold, defaultCollapsed. "
        "zone must be one of: hero, main, support. "
        "columnSpan must be 1 or 2. "
        "emphasis must be one of: high, medium, low. "
        "modulePlan must be an array of objects with keys: type, title, whyThisExists, layoutSpan, group, visualPriority, renderVariant, description, defaultCollapsed, badge, order. "
        "layoutSpan must be 1 or 2. "
        "visualPriority must be one of: hero, primary, secondary. "
        "renderVariant must be one of: default, spotlight, compact, dense. "
        "boardTitle and boardSummary must be concise Chinese strings. "
        f"Current business domain: {domain_meta.get('label')}. "
        f"Current generation mode: {mode}. "
        "Do not output HTML, markdown, code fences, or unsupported automation actions."
    )


def _build_llm_context(
    *,
    question: str,
    filters: dict[str, Any],
    domain_meta: dict[str, Any],
    board_workspace: dict[str, Any],
    fallback: dict[str, Any],
    current_session: dict[str, Any] | None,
) -> dict[str, Any]:
    board = fallback["board"]
    return {
        "question": question,
        "filters": filters,
        "domain": {
            "label": domain_meta["label"],
            "agentKey": domain_meta["agentKey"],
            "scopeNotice": domain_meta["scopeNotice"],
        },
        "currentBoardRevision": int((current_session or {}).get("boardRevision") or 0),
        "currentBoardSummary": (current_session or {}).get("board", {}).get("summary") if current_session else None,
        "currentTemplate": deepcopy((current_session or {}).get("board", {}).get("template") or fallback["board"].get("template") or {}),
        "fallbackBoard": {
            "title": board.get("title"),
            "summary": board.get("summary"),
            "layout": deepcopy(board.get("layout") or {}),
            "template": deepcopy(board.get("template") or {}),
            "modules": [
                {
                    "moduleId": item.get("moduleId"),
                    "type": item.get("type"),
                    "title": item.get("title"),
                    "layoutSpan": item.get("layoutSpan"),
                    "whyThisExists": item.get("whyThisExists"),
                    "preview": _module_preview(item),
                }
                for item in board.get("modules", [])
                if item.get("type") != "scope_notice"
            ],
        },
        "templateOptions": _template_options(),
        "starterPrompts": list((board_workspace.get("starterPromptsByDomain") or {}).get(str(filters.get("domain") or ""), [])),
        "lastPatchOps": list((current_session or {}).get("lastPatchOps") or []),
    }


def _module_preview(module: dict[str, Any]) -> dict[str, Any]:
    if module.get("type") == "metric_group":
        return {"items": list(module.get("items", []))[:4]}
    if module.get("type") == "table":
        return {"rows": list(module.get("rows", []))[:3]}
    if module.get("type") == "chart":
        return {"charts": list(module.get("charts", []))[:2]}
    if module.get("type") == "insight_list":
        return {"items": list(module.get("items", []))[:4]}
    if module.get("type") == "ai_summary":
        return {
            "summary": module.get("summary"),
            "sections": list(module.get("sections", []))[:4],
            "suggestedQuestions": list(module.get("suggestedQuestions", []))[:3],
        }
    return {}


def _normalize_board_result(
    raw: dict[str, Any],
    fallback: dict[str, Any],
    *,
    deployment: str | None = None,
    endpoint: str | None = None,
    question: str,
    current_session: dict[str, Any] | None,
) -> dict[str, Any]:
    board = deepcopy(fallback["board"])
    template_key = _normalize_template_key(raw.get("templateKey"), str((fallback["board"].get("template") or {}).get("key") or "executive-overview"))
    template_reason = str(raw.get("templateReason") or (fallback["board"].get("template") or {}).get("reason") or "").strip()
    board["template"] = _template_metadata(template_key, template_reason)
    board = _apply_template_defaults(board, template_key)
    module_lookup = {item["type"]: deepcopy(item) for item in board.get("modules", []) if item.get("type") != "scope_notice"}
    scope_notice = next((deepcopy(item) for item in board.get("modules", []) if item.get("type") == "scope_notice"), None)

    board["title"] = str(raw.get("boardTitle") or board.get("title") or "").strip() or board.get("title") or ""
    board["summary"] = str(raw.get("boardSummary") or board.get("summary") or "").strip() or board.get("summary") or ""
    board["layout"] = _normalize_board_layout(raw.get("boardLayout"), board.get("layout") or {})

    requested_row_limit = _normalize_row_limit(raw.get("tableRowLimit"))
    if requested_row_limit and "table" in module_lookup:
        module_lookup["table"]["rows"] = list(module_lookup["table"].get("rows", []))[:requested_row_limit]

    insight_bullets = _string_list(raw.get("insightBullets"))
    if insight_bullets and "insight_list" in module_lookup:
        module_lookup["insight_list"]["items"] = [
            {"label": f"重点 {index + 1}", "value": value}
            for index, value in enumerate(insight_bullets[:4])
        ]

    followup_questions = _string_list(raw.get("followupQuestions"))
    if followup_questions:
        board["suggestedQuestions"] = followup_questions[:3]
        if "ai_summary" in module_lookup:
            module_lookup["ai_summary"]["suggestedQuestions"] = followup_questions[:3]

    module_plan = raw.get("modulePlan")
    modules = [scope_notice] if scope_notice else []
    used_types: set[str] = set()
    type_counts: dict[str, int] = {}
    if isinstance(module_plan, list):
        for item in module_plan:
            normalized = _apply_module_plan_item(item, module_lookup, type_counts)
            if normalized is None:
                continue
            modules.append(normalized)
            used_types.add(str(normalized.get("type") or ""))

    for required_type in REQUIRED_MODULE_TYPES:
        if required_type not in used_types and required_type in module_lookup:
            modules.append(module_lookup[required_type])
            used_types.add(required_type)
    if "insight_list" in module_lookup and "insight_list" not in used_types:
        modules.append(module_lookup["insight_list"])
        used_types.add("insight_list")

    board["modules"] = modules
    board["layout"]["sections"] = _normalize_section_plan(board["layout"].get("sectionPlan"), modules)
    board["layout"].pop("sectionPlan", None)
    patch_ops = _compute_patch_ops(deepcopy((current_session or {}).get("board") or {}), board, question)
    return {
        "board": board,
        "patchOps": patch_ops,
        "assistantMessage": _assistant_message(board, patch_ops, bool(current_session)),
        "source": "llm",
        "provider": str(_trusted_provider_label(endpoint) or raw.get("provider") or "azure-gpt-5.4"),
        "modelVersion": str(deployment or raw.get("modelVersion") or "azure-gpt-5.4"),
        "guardrailStatus": "passed",
        "guardrailReason": None,
    }


def _apply_module_plan_item(item: Any, module_lookup: dict[str, dict[str, Any]], type_counts: dict[str, int]) -> dict[str, Any] | None:
    if not isinstance(item, dict):
        return None
    module_type = str(item.get("type") or "").strip()
    if module_type not in SUPPORTED_MODULE_TYPES or module_type not in module_lookup:
        return None
    module = deepcopy(module_lookup[module_type])
    type_counts[module_type] = int(type_counts.get(module_type) or 0) + 1
    if type_counts[module_type] > 1:
        module["moduleId"] = f"{module['moduleId']}-{type_counts[module_type]}"
    title = str(item.get("title") or "").strip()
    why_this_exists = str(item.get("whyThisExists") or "").strip()
    layout_span = _normalize_layout_span(item.get("layoutSpan"))
    group = str(item.get("group") or module.get("group") or "").strip()
    description = str(item.get("description") or "").strip()
    badge = str(item.get("badge") or "").strip()
    if title:
        module["title"] = title
    if why_this_exists:
        module["whyThisExists"] = why_this_exists
    module["layoutSpan"] = layout_span
    module["group"] = group or module.get("group") or ""
    module["visualPriority"] = _normalize_visual_priority(item.get("visualPriority"), module.get("visualPriority"))
    module["renderVariant"] = _normalize_render_variant(item.get("renderVariant"), module.get("renderVariant"))
    module["description"] = description or module.get("description") or ""
    module["defaultCollapsed"] = bool(item.get("defaultCollapsed")) if "defaultCollapsed" in item else bool(module.get("defaultCollapsed"))
    module["badge"] = badge or module.get("badge") or ""
    module["order"] = _normalize_section_order(item.get("order"), type_counts[module_type])
    return module


def _normalize_layout_span(value: Any) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = 1
    return 2 if parsed >= 2 else 1


def _normalize_row_limit(value: Any) -> int | None:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return max(1, min(parsed, 5))


def _normalize_board_layout(raw: Any, fallback: dict[str, Any]) -> dict[str, str]:
    fallback_variant = str((fallback or {}).get("canvasVariant") or "two-column")
    fallback_density = str((fallback or {}).get("density") or "comfortable")
    fallback_sections = deepcopy((fallback or {}).get("sections") or [])
    if not isinstance(raw, dict):
        return {"canvasVariant": fallback_variant, "density": fallback_density, "sections": fallback_sections}
    variant = str(raw.get("canvasVariant") or fallback_variant)
    density = str(raw.get("density") or fallback_density)
    return {
        "canvasVariant": variant if variant in SUPPORTED_CANVAS_VARIANTS else fallback_variant,
        "density": density if density in SUPPORTED_DENSITIES else fallback_density,
        "sectionPlan": deepcopy(raw.get("sectionPlan") or fallback_sections),
    }


def _normalize_template_key(value: Any, fallback: str) -> str:
    raw = str(value or fallback or "executive-overview").strip()
    return raw if raw in TEMPLATE_REGISTRY else fallback


def _template_metadata(template_key: str, reason: str) -> dict[str, str]:
    template = TEMPLATE_REGISTRY[template_key]
    return {
        "key": template_key,
        "label": str(template["label"]),
        "reason": reason or str(template["selectionReason"]),
    }


def _template_options() -> list[dict[str, Any]]:
    return [
        {
            "key": key,
            "label": value["label"],
            "selectionReason": value["selectionReason"],
        }
        for key, value in TEMPLATE_REGISTRY.items()
    ]


def _select_template(question: str, domain: str) -> tuple[str, str]:
    text = str(question or "")
    lowered = text.lower()
    if any(token in text for token in ("对比", "比较", "同比", "环比", "vs", "VS")):
        return "comparison-board", "问题强调对比/差异，优先采用对比分析模板。"
    if any(token in text for token in ("明细", "钻取", "下钻", "某条线路", "某个承运商", "某个对象", "具体看")):
        return "detail-drilldown", "问题强调具体对象或明细下钻，优先采用明细钻取模板。"
    if any(token in text for token in ("管理层", "汇报", "总览", "经营")):
        return "executive-overview", "问题强调管理层阅读与总览表达，优先采用管理总览模板。"
    if domain == "exception-alerts" or any(token in lowered for token in ("异常", "风险", "偏离", "告警")):
        return "anomaly-investigation", "问题强调异常与风险定位，优先采用异常分析模板。"
    return "executive-overview", "默认采用管理总览模板，以保证首屏可读性和稳定性。"


def _apply_template_defaults(board: dict[str, Any], template_key: str) -> dict[str, Any]:
    template = TEMPLATE_REGISTRY[template_key]
    board["layout"] = {
        "canvasVariant": str(template["layout"]["canvasVariant"]),
        "density": str(template["layout"]["density"]),
        "sections": deepcopy(template["sections"]),
    }
    modules = []
    for module in board.get("modules", []):
        updated = deepcopy(module)
        if updated.get("type") != "scope_notice":
            defaults = template["moduleDefaults"].get(str(updated.get("type") or ""), {})
            for key, value in defaults.items():
                updated[key] = deepcopy(value)
        modules.append(updated)
    board["modules"] = modules
    return board


def _normalize_section_plan(raw: Any, modules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    available_groups = [str(item.get("group") or "看板模块") for item in modules if item.get("type") != "scope_notice"]
    if not available_groups:
        return []
    fallback = _default_section_plan(modules)
    if not isinstance(raw, list):
        return fallback
    normalized: list[dict[str, Any]] = []
    used_groups: set[str] = set()
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            continue
        group = str(item.get("group") or "").strip()
        if not group or group in used_groups or group not in available_groups:
            continue
        used_groups.add(group)
        normalized.append(
            {
                "group": group,
                "zone": _normalize_section_zone(item.get("zone")),
                "order": _normalize_section_order(item.get("order"), index),
                "columnSpan": _normalize_layout_span(item.get("columnSpan")),
                "emphasis": _normalize_section_emphasis(item.get("emphasis")),
                "aboveFold": bool(item.get("aboveFold")),
                "defaultCollapsed": bool(item.get("defaultCollapsed")),
            }
        )
    for item in fallback:
        if item["group"] not in used_groups:
            normalized.append(item)
    normalized.sort(key=lambda item: (item.get("order") or 99, item.get("group") or ""))
    return normalized


def _default_section_plan(modules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups = []
    seen: set[str] = set()
    for module in modules:
        if module.get("type") == "scope_notice":
            continue
        group = str(module.get("group") or "看板模块")
        if group in seen:
            continue
        seen.add(group)
        zone = "main"
        emphasis = "medium"
        column_span = 2
        lowered = group.lower()
        if "overview" in lowered or "总览" in group:
            zone = "hero"
            emphasis = "high"
        elif "detail" in lowered or "明细" in group:
            zone = "support"
            emphasis = "low"
        elif "解释" in group or "summary" in lowered:
            zone = "main"
            emphasis = "medium"
        groups.append(
            {
                "group": group,
                "zone": zone,
                "order": len(groups) + 1,
                "columnSpan": column_span,
                "emphasis": emphasis,
                "aboveFold": zone == "hero",
                "defaultCollapsed": zone == "support",
            }
        )
    return groups


def _normalize_section_zone(value: Any) -> str:
    raw = str(value or "main").strip()
    return raw if raw in SUPPORTED_SECTION_ZONES else "main"


def _normalize_section_emphasis(value: Any) -> str:
    raw = str(value or "medium").strip()
    return raw if raw in SUPPORTED_SECTION_EMPHASIS else "medium"


def _normalize_section_order(value: Any, fallback: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return fallback
    return max(1, min(parsed, 20))


def _normalize_visual_priority(value: Any, fallback: Any) -> str:
    raw = str(value or fallback or "primary").strip()
    return raw if raw in SUPPORTED_VISUAL_PRIORITIES else "primary"


def _normalize_render_variant(value: Any, fallback: Any) -> str:
    raw = str(value or fallback or "default").strip()
    return raw if raw in SUPPORTED_RENDER_VARIANTS else "default"


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _trusted_provider_label(endpoint: str | None) -> str | None:
    if not endpoint:
        return None
    parsed = urlparse(str(endpoint))
    return parsed.netloc or parsed.path or None


def _question_directives(question: str) -> dict[str, Any]:
    raw = str(question or "")
    lowered = raw.lower()
    row_limit = 4
    if any(token in raw for token in ("TOP2", "top2", "前2", "两条", "2条")) or "top 2" in lowered:
        row_limit = 2
    elif any(token in raw for token in ("TOP3", "top3", "前三", "3条")) or "top 3" in lowered:
        row_limit = 3
    return {
        "manager_view": any(token in raw for token in ("管理层", "汇报", "总览")),
        "row_limit": row_limit,
        "focus_routes": any(token in raw for token in ("线路", "top", "TOP", "路由")),
    }


def _plant_meta(ai_prediction_workspace: dict[str, Any], plant_id: str) -> dict[str, str]:
    plant = next((item for item in ai_prediction_workspace.get("plants", []) if item.get("value") == plant_id), None)
    if plant:
        return {"value": str(plant.get("value") or plant_id), "label": str(plant.get("label") or plant_id)}
    return {"value": plant_id, "label": plant_id or "当前工厂"}


def _prediction_view(ai_prediction_workspace: dict[str, Any], agent_key: str, period: str, plant_id: str) -> dict[str, Any]:
    period_bundle = (ai_prediction_workspace.get("periodData") or {}).get(period) or {}
    views_by_agent = (period_bundle.get("viewsByAgent") or {}).get(agent_key) or {}
    return deepcopy(views_by_agent.get(plant_id) or {})


def _starter_prompts(board_workspace: dict[str, Any], domain: str) -> list[str]:
    return list((board_workspace.get("starterPromptsByDomain") or {}).get(domain) or [])


def _data_refs(filters: dict[str, Any], plant_meta: dict[str, str], agent_key: str, selected_record_id: Any) -> list[dict[str, Any]]:
    return [
        {
            "domain": str(filters.get("domain") or ""),
            "agentKey": agent_key,
            "period": str(filters.get("period") or ""),
            "plantId": str(filters.get("plantId") or ""),
            "plantLabel": plant_meta["label"],
            "selectedRecordId": str(selected_record_id or ""),
        }
    ]


def _board_title(period: str, plant_label: str, suffix: str, directives: dict[str, Any]) -> str:
    tail = "管理视图" if directives.get("manager_view") else suffix
    return f"{period} {plant_label} {tail}"


def _board_summary(
    template: dict[str, Any],
    plant_label: str,
    period: str,
    directives: dict[str, Any],
    has_previous_session: bool,
) -> str:
    summary = str(template.get("summary") or f"{period} {plant_label} 已生成业务看板。").strip()
    if directives.get("focus_routes"):
        summary += " 当前追问重点收敛到核心线路和排序结果。"
    if directives.get("manager_view"):
        summary += " 版面已按管理层快速浏览口径组织。"
    if has_previous_session:
        summary = "已在原业务看板基础上增量更新。 " + summary
    return summary


def _scope_notice_module(
    filters: dict[str, Any],
    plant_meta: dict[str, str],
    domain_meta: dict[str, Any],
    data_refs: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "moduleId": "scope-notice",
        "type": "scope_notice",
        "title": "当前筛选范围",
        "layoutSpan": 2,
        "group": "范围约束",
        "visualPriority": "primary",
        "renderVariant": "default",
        "description": "所有结果都只来自当前显式筛选范围。",
        "defaultCollapsed": False,
        "badge": "Scope",
        "order": 1,
        "whyThisExists": "明确本次业务看板仅基于页面显式筛选范围查询 GTMS 内部数据。",
        "dataRefs": deepcopy(data_refs),
        "items": [
            {"label": "时间范围", "value": str(filters.get("period") or "--")},
            {"label": "工厂", "value": plant_meta["label"]},
            {"label": "业务域", "value": str(domain_meta.get("label") or "--")},
        ],
        "notice": str(domain_meta.get("scopeNotice") or ""),
    }


def _metric_group_module(metric_cards: list[dict[str, Any]], domain: str, data_refs: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "moduleId": f"{domain}-metrics",
        "type": "metric_group",
        "title": "关键指标概览",
        "layoutSpan": 2,
        "group": "总览",
        "visualPriority": "hero",
        "renderVariant": "spotlight",
        "description": "先快速回答管理层最关心的核心指标变化。",
        "defaultCollapsed": False,
        "badge": "Overview",
        "order": 1,
        "whyThisExists": "用指标卡快速呈现当前业务域最重要的四个 GTMS 指标。",
        "dataRefs": deepcopy(data_refs),
        "items": [
            {
                "label": str(item.get("label") or "--"),
                "value": str(item.get("value") or "--"),
                "delta": str(item.get("delta") or ""),
            }
            for item in metric_cards[:4]
        ],
    }


def _table_module(domain: str, prediction_view: dict[str, Any], data_refs: list[dict[str, Any]], row_limit: int) -> dict[str, Any]:
    left_items = list(prediction_view.get("leftPane", {}).get("items") or [])
    charts = list(prediction_view.get("centerPane", {}).get("charts") or [])
    if domain == "cost-insight" and len(charts) > 1:
        rows = list((charts[1].get("drawerPayload") or {}).get("detailRows") or [])
        title = "重点线路明细"
    elif domain == "exception-alerts":
        rows = [
            {
                "title": item.get("title"),
                "severity": item.get("severity"),
                "amount": item.get("amount"),
                "carrier": item.get("carrier"),
                "date": item.get("date"),
            }
            for item in left_items
        ]
        title = "重点异常明细"
    else:
        rows = [
            {
                "title": item.get("title"),
                "score": item.get("score"),
                "exceptionRate": item.get("exceptionRate"),
                "billingAccuracy": item.get("billingAccuracy"),
                "onTimeRate": item.get("onTimeRate"),
            }
            for item in left_items
        ]
        title = "承运商表现明细"
    return {
        "moduleId": f"{domain}-table",
        "type": "table",
        "title": title,
        "layoutSpan": 2,
        "group": "明细",
        "visualPriority": "primary",
        "renderVariant": "dense",
        "description": "把关键对象整理成可追问的业务明细。",
        "defaultCollapsed": False,
        "badge": "Detail",
        "order": 1,
        "whyThisExists": "把最关键的业务对象整理成可继续追问的表格视图。",
        "dataRefs": deepcopy(data_refs),
        "rows": rows[: max(1, row_limit)],
    }


def _chart_module(charts: list[dict[str, Any]], domain: str, data_refs: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "moduleId": f"{domain}-chart",
        "type": "chart",
        "title": "趋势与分布图",
        "layoutSpan": 2,
        "group": "趋势与结构",
        "visualPriority": "primary",
        "renderVariant": "default",
        "description": "同时解释趋势变化与结构分布。",
        "defaultCollapsed": False,
        "badge": "Trend",
        "order": 1,
        "whyThisExists": "用图表解释当前业务板的趋势与结构分布。",
        "dataRefs": deepcopy(data_refs),
        "charts": [
            {
                "title": chart.get("title"),
                "type": chart.get("type"),
                "labels": deepcopy(chart.get("labels") or []),
                "series": deepcopy(chart.get("series") or []),
            }
            for chart in charts[:2]
        ],
    }


def _insight_list_module(domain: str, prediction_view: dict[str, Any], template: dict[str, Any], data_refs: list[dict[str, Any]]) -> dict[str, Any]:
    detail_sections = list(prediction_view.get("centerPane", {}).get("detailSections") or [])
    if detail_sections:
        items = [
            {
                "label": item.get("label"),
                "value": item.get("value"),
            }
            for item in detail_sections[0].get("items", [])
        ]
    else:
        items = [{"label": "定位结果", "value": text} for text in list(template.get("locationFindings") or [])[:3]]
    return {
        "moduleId": f"{domain}-insights",
        "type": "insight_list",
        "title": "业务重点提示",
        "layoutSpan": 1,
        "group": "重点结论",
        "visualPriority": "secondary",
        "renderVariant": "compact",
        "description": "提炼适合快速扫读的重点判断。",
        "defaultCollapsed": False,
        "badge": "Insight",
        "order": 1,
        "whyThisExists": "把最值得关注的业务对象和重点结论提炼成可扫读项。",
        "dataRefs": deepcopy(data_refs),
        "items": items[:4],
    }


def _summary_module(
    template: dict[str, Any],
    prompts: list[str],
    data_refs: list[dict[str, Any]],
    directives: dict[str, Any],
    has_previous_session: bool,
) -> dict[str, Any]:
    sections = [
        {"title": "关键指标对比", "items": list(template.get("metricComparisons") or [])[:2]},
        {"title": "异常定位", "items": list(template.get("locationFindings") or [])[:2]},
        {"title": "趋势依据", "items": list(template.get("trendEvidence") or [])[:2]},
        {"title": "原因拆解", "items": list(template.get("causeBreakdown") or [])[:3]},
    ]
    if directives.get("focus_routes"):
        sections[1]["items"] = sections[1]["items"][:2]
    summary = str(template.get("summary") or "已生成业务解释。")
    if has_previous_session:
        summary = "本轮根据追问增量调整了原有看板。 " + summary
    return {
        "moduleId": "ai-summary",
        "type": "ai_summary",
        "title": "AI解释说明",
        "layoutSpan": 1,
        "group": "解释",
        "visualPriority": "primary",
        "renderVariant": "default",
        "description": "用自然语言整合指标、定位和趋势依据。",
        "defaultCollapsed": False,
        "badge": "AI",
        "order": 1,
        "whyThisExists": "将 GTMS 数据依据整理为可解释的结论与后续追问建议。",
        "dataRefs": deepcopy(data_refs),
        "summary": summary,
        "sections": sections,
        "suggestedQuestions": prompts[:3],
    }


def _guardrail_result(
    *,
    reason: str,
    question: str,
    filters: dict[str, Any],
    board_workspace: dict[str, Any],
    ai_prediction_workspace: dict[str, Any],
    current_session: dict[str, Any] | None,
) -> dict[str, Any]:
    domain = str(filters.get("domain") or "")
    domain_meta = DOMAIN_REGISTRY.get(domain, DOMAIN_REGISTRY["cost-insight"])
    plant_meta = _plant_meta(ai_prediction_workspace, str(filters.get("plantId") or ""))
    data_refs = _data_refs(filters, plant_meta, domain_meta["agentKey"], "")
    prompts = _starter_prompts(board_workspace, domain)
    board = {
        "title": f"{filters.get('period') or '--'} {plant_meta['label']} 看板生成受限",
        "summary": "当前证据不足，系统已阻止模型做高风险推断。请先确认筛选范围或补充更明确的问题。",
        "layout": {"canvasVariant": "single-column", "density": "comfortable"},
        "scope": {
            "period": str(filters.get("period") or ""),
            "plantId": str(filters.get("plantId") or ""),
            "plantLabel": plant_meta["label"],
            "domain": domain,
            "domainLabel": str(domain_meta.get("label") or ""),
        },
        "suggestedQuestions": prompts,
        "modules": [
            _scope_notice_module(filters, plant_meta, domain_meta, data_refs),
            {
                "moduleId": "ai-summary",
                "type": "ai_summary",
                "title": "信息不足提示",
                "layoutSpan": 1,
                "group": "解释",
                "visualPriority": "primary",
                "renderVariant": "default",
                "description": "当前不足以可靠生成完整业务看板。",
                "defaultCollapsed": False,
                "badge": "Guardrail",
                "order": 1,
                "whyThisExists": "在证据不足时阻止系统输出看似确定的错误结论。",
                "dataRefs": deepcopy(data_refs),
                "summary": "当前证据不足，系统已阻止高风险推断。",
                "sections": [
                    {"title": "问题", "items": [reason, f"原始问题：{question.strip() or '--'}"]},
                    {"title": "建议", "items": prompts[:2] or ["请补充更明确的工厂、时间范围或业务目标。"]},
                ],
                "suggestedQuestions": prompts[:3],
            },
        ],
    }
    board["layout"]["sections"] = _default_section_plan(board["modules"])
    patch_ops = _compute_patch_ops(deepcopy((current_session or {}).get("board") or {}), board, question)
    return {
        "board": board,
        "patchOps": patch_ops,
        "assistantMessage": "当前证据不足：系统已阻止模型做高风险推断，请补充更多范围条件或业务目标。",
        "source": "guardrail",
        "provider": LOCAL_PROVIDER,
        "modelVersion": LOCAL_MODEL_VERSION,
        "guardrailStatus": "insufficient_context",
        "guardrailReason": reason,
    }


def _compute_patch_ops(previous_board: dict[str, Any], board: dict[str, Any], question: str) -> list[dict[str, Any]]:
    if not previous_board:
        return [
            {"op": "update_board_meta", "reason": "首次生成业务看板"},
            *[
                {"op": "upsert_module", "moduleId": module["moduleId"], "reason": "首次生成模块"}
                for module in board.get("modules", [])
            ],
        ]

    patch_ops: list[dict[str, Any]] = []
    if previous_board.get("title") != board.get("title") or previous_board.get("summary") != board.get("summary"):
        patch_ops.append({"op": "update_board_meta", "reason": "根据追问更新看板标题或解释摘要"})

    previous_modules = {item.get("moduleId"): item for item in previous_board.get("modules", [])}
    next_modules = {item.get("moduleId"): item for item in board.get("modules", [])}
    for module_id, module in next_modules.items():
        prior = previous_modules.get(module_id)
        if prior is None:
            patch_ops.append({"op": "upsert_module", "moduleId": module_id, "reason": "新增业务模块"})
        elif _stable_dump(prior) != _stable_dump(module):
            patch_ops.append({"op": "upsert_module", "moduleId": module_id, "reason": "按追问刷新模块内容"})

    for module_id in previous_modules:
        if module_id not in next_modules:
            patch_ops.append({"op": "remove_module", "moduleId": module_id, "reason": "当前范围已不再需要该模块"})

    if not patch_ops:
        patch_ops.append(
            {
                "op": "append_followup_note",
                "reason": "保留现有结构，仅追加追问说明",
                "note": str(question or "").strip()[:120],
            }
        )
    return patch_ops


def _stable_dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _assistant_message(board: dict[str, Any], patch_ops: list[dict[str, Any]], has_previous_session: bool) -> str:
    if has_previous_session:
        return f"已在原业务看板基础上增量更新，本轮共同步 {len(patch_ops)} 个变更。{board.get('summary') or ''}".strip()
    return f"已生成业务看板，共输出 {len(board.get('modules', []))} 个模块。{board.get('summary') or ''}".strip()
