from __future__ import annotations

from copy import deepcopy
import json
import os
from typing import Any


DEFAULT_STATE: dict[str, Any] = {
    "app_info": {
        "name": "GTMS运输管理系统",
        "subtitle": "运输管理与结算协同平台",
        "description": "为物流企业提供运单管理、运输结算、审批协同与基础配置能力。",
    },
    "contracts": [],
    "suppliers": [],
    "user_profiles": [],
    "order_extras": {},
    "language_entries": [],
    "ai_tasks": [],
    "ai_prediction_workspace": {},
    "ai_prediction_telemetry": [],
    "ai_prediction_history": {},
    "ai_business_board_workspace": {},
    "ai_business_board_sessions": {},
    "ai_business_board_telemetry": [],
}


class SupplementalStateStore:
    """Durable JSON-backed state for prototype-only domains not covered by BackboneService."""

    def __init__(self, path: str | None = None) -> None:
        self.path = os.path.abspath(path) if path else None
        self.data = deepcopy(DEFAULT_STATE)
        if self.path:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            if os.path.exists(self.path):
                with open(self.path, "r", encoding="utf-8") as handle:
                    raw = json.load(handle)
                self.data = self._merge_defaults(raw)

    def _merge_defaults(self, raw: dict[str, Any]) -> dict[str, Any]:
        merged = deepcopy(DEFAULT_STATE)
        for key, value in raw.items():
            merged[key] = value
        return merged

    def save(self) -> None:
        if not self.path:
            return
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(self.data, handle, ensure_ascii=False, indent=2)

    def ensure_defaults(self, defaults: dict[str, Any]) -> None:
        updated = False
        for key, value in defaults.items():
            current = self.data.get(key)
            if current in (None, [], {}, ""):
                self.data[key] = deepcopy(value)
                updated = True
        if updated:
            self.save()

    def get_contracts(self) -> list[dict[str, Any]]:
        return deepcopy(self.data["contracts"])

    def get_suppliers(self) -> list[dict[str, Any]]:
        return deepcopy(self.data["suppliers"])

    def get_user_profiles(self) -> list[dict[str, Any]]:
        return deepcopy(self.data["user_profiles"])

    def get_language_entries(self) -> list[dict[str, Any]]:
        return deepcopy(self.data["language_entries"])

    def get_ai_tasks(self) -> list[dict[str, Any]]:
        return deepcopy(self.data["ai_tasks"])

    def get_ai_prediction_workspace(self) -> dict[str, Any]:
        return deepcopy(self.data["ai_prediction_workspace"])

    def get_ai_prediction_telemetry(self) -> list[dict[str, Any]]:
        return deepcopy(self.data["ai_prediction_telemetry"])

    def get_ai_prediction_history(self, user_id: str, agent_key: str) -> list[dict[str, Any]]:
        history = self.data.get("ai_prediction_history", {})
        return deepcopy(history.get(user_id, {}).get(agent_key, []))

    def get_ai_business_board_workspace(self) -> dict[str, Any]:
        return deepcopy(self.data["ai_business_board_workspace"])

    def get_ai_business_board_telemetry(self) -> list[dict[str, Any]]:
        return deepcopy(self.data["ai_business_board_telemetry"])

    def get_ai_business_board_sessions(self) -> dict[str, dict[str, Any]]:
        return deepcopy(self.data["ai_business_board_sessions"])

    def get_ai_business_board_session(self, session_id: str) -> dict[str, Any] | None:
        sessions = self.data.get("ai_business_board_sessions", {})
        session = sessions.get(session_id)
        return deepcopy(session) if session else None

    def find_latest_ai_business_board_session(self, user_id: str, filters: dict[str, Any] | None = None) -> dict[str, Any] | None:
        sessions = list(self.data.get("ai_business_board_sessions", {}).values())
        matching = [item for item in sessions if item.get("userId") == user_id]
        if filters:
            matching = [
                item
                for item in matching
                if all(
                    not filters.get(key) or str((item.get("filters") or {}).get(key) or "") == str(filters.get(key) or "")
                    for key in ("period", "plantId", "domain")
                )
            ]
        if not matching:
            return None
        matching.sort(key=lambda item: str(item.get("updatedAt") or item.get("createdAt") or ""))
        return deepcopy(matching[-1])

    def get_order_extra(self, order_id: str) -> dict[str, Any]:
        return deepcopy(self.data["order_extras"].get(order_id, {}))

    def set_order_extra(self, order_id: str, payload: dict[str, Any]) -> None:
        self.data.setdefault("order_extras", {})[order_id] = deepcopy(payload)
        self.save()

    def upsert_language_entries(self, entries: list[dict[str, Any]]) -> None:
        self.data["language_entries"] = deepcopy(entries)
        self.save()

    def upsert_ai_tasks(self, tasks: list[dict[str, Any]]) -> None:
        self.data["ai_tasks"] = deepcopy(tasks)
        self.save()

    def upsert_ai_prediction_workspace(self, workspace: dict[str, Any]) -> None:
        self.data["ai_prediction_workspace"] = deepcopy(workspace)
        self.save()

    def upsert_ai_business_board_workspace(self, workspace: dict[str, Any]) -> None:
        self.data["ai_business_board_workspace"] = deepcopy(workspace)
        self.save()

    def append_ai_prediction_telemetry(self, item: dict[str, Any], *, max_items: int = 200) -> None:
        items = self.data.setdefault("ai_prediction_telemetry", [])
        items.append(deepcopy(item))
        if len(items) > max_items:
            del items[:-max_items]
        self.save()

    def append_ai_business_board_telemetry(self, item: dict[str, Any], *, max_items: int = 200) -> None:
        items = self.data.setdefault("ai_business_board_telemetry", [])
        items.append(deepcopy(item))
        if len(items) > max_items:
            del items[:-max_items]
        self.save()

    def append_ai_prediction_history(
        self,
        *,
        user_id: str,
        agent_key: str,
        entries: list[dict[str, Any]],
        max_items: int = 100,
    ) -> None:
        history = self.data.setdefault("ai_prediction_history", {})
        user_history = history.setdefault(user_id, {})
        items = user_history.setdefault(agent_key, [])
        items.extend(deepcopy(entries))
        if len(items) > max_items:
            del items[:-max_items]
        self.save()

    def upsert_ai_business_board_session(self, session: dict[str, Any], *, max_items: int = 100) -> None:
        sessions = self.data.setdefault("ai_business_board_sessions", {})
        session_id = str(session.get("sessionId") or "")
        if not session_id:
            raise ValueError("sessionId is required for AI business board sessions")
        sessions[session_id] = deepcopy(session)
        if len(sessions) > max_items:
            oldest = sorted(
                sessions.values(),
                key=lambda item: str(item.get("updatedAt") or item.get("createdAt") or ""),
            )
            for item in oldest[:-max_items]:
                sessions.pop(str(item.get("sessionId") or ""), None)
        self.save()

    def upsert_user_profiles(self, profiles: list[dict[str, Any]]) -> None:
        self.data["user_profiles"] = deepcopy(profiles)
        self.save()

    def upsert_contracts(self, contracts: list[dict[str, Any]]) -> None:
        self.data["contracts"] = deepcopy(contracts)
        self.save()

    def upsert_suppliers(self, suppliers: list[dict[str, Any]]) -> None:
        self.data["suppliers"] = deepcopy(suppliers)
        self.save()
