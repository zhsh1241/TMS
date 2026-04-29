from __future__ import annotations

from dataclasses import fields, is_dataclass
from datetime import datetime
from enum import Enum
import json
import os
import sqlite3
import types
from typing import Any, Union, get_args, get_origin, get_type_hints

from .models import (
    Approval,
    ApprovalAction,
    ApprovalHistoryEntry,
    ApprovalRouteSnapshot,
    ApprovalStatus,
    ApprovalStep,
    AsyncJob,
    AsyncJobStatus,
    AuditEvent,
    ContractReference,
    ContractSupplierSnapshot,
    ExecutionDocument,
    ExecutionDocumentOrderLink,
    ExecutionDocumentStatus,
    ExecutionLeg,
    FileKind,
    FileRecord,
    FileRecordStatus,
    Invoice,
    InvoiceMatch,
    InvoiceStatus,
    LoadingRateRecord,
    LoadingRateHistoryEntry,
    LoadingRateStatus,
    MatchContext,
    Order,
    OrderStatus,
    Role,
    RoutingCandidate,
    RoutingConstraintSummary,
    RoutingDecision,
    RoutingDecisionAction,
    RoutingDynamicSnapshot,
    RoutingLeg,
    RoutingOrderSnapshot,
    RoutingRecommendation,
    RoutingRecommendationStatus,
    SupplierReference,
    ToleranceDecision,
    ToleranceDecisionStatus,
    ToleranceRule,
    ToleranceScope,
    ToleranceType,
    UserContext,
)

_NONE_TYPE = type(None)

_LEGACY_COLLECTION_TYPES: dict[str, type[Any]] = {
    "contracts": ContractReference,
    "suppliers": SupplierReference,
    "tolerance_rules": ToleranceRule,
    "users": UserContext,
}

_ALL_COLLECTIONS = (
    "orders",
    "files",
    "jobs",
    "loading_rates",
    "invoices",
    "approvals",
    "contracts",
    "suppliers",
    "tolerance_rules",
    "users",
    "routing_recommendations",
    "execution_documents",
    "audit_log",
)

CURRENT_SCHEMA_VERSION = 17


def _serialize_value(value: Any) -> Any:
    if is_dataclass(value):
        return {
            field.name: _serialize_value(getattr(value, field.name))
            for field in fields(value)
        }
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, frozenset):
        return [_serialize_value(item) for item in sorted(value)]
    if isinstance(value, tuple):
        return [_serialize_value(item) for item in value]
    if isinstance(value, list):
        return [_serialize_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _serialize_value(item) for key, item in value.items()}
    return value


def _deserialize_value(value: Any, type_hint: Any) -> Any:
    if value is None:
        return None
    if type_hint in {Any, object}:
        return value
    origin = get_origin(type_hint)
    if origin in {Union, types.UnionType}:
        for option in get_args(type_hint):
            if option is _NONE_TYPE:
                continue
            try:
                return _deserialize_value(value, option)
            except (TypeError, ValueError, KeyError):
                continue
        return value
    if origin is list:
        (item_type,) = get_args(type_hint) or (Any,)
        return [_deserialize_value(item, item_type) for item in value]
    if origin is tuple:
        args = get_args(type_hint)
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(_deserialize_value(item, args[0]) for item in value)
        return tuple(
            _deserialize_value(item, item_type)
            for item, item_type in zip(value, args, strict=False)
        )
    if origin is dict:
        _, value_type = get_args(type_hint) or (str, Any)
        return {
            key: _deserialize_value(item, value_type)
            for key, item in value.items()
        }
    if origin is frozenset:
        (item_type,) = get_args(type_hint) or (Any,)
        return frozenset(_deserialize_value(item, item_type) for item in value)
    if isinstance(type_hint, type):
        if issubclass(type_hint, Enum):
            return type_hint(value)
        if type_hint is datetime:
            return datetime.fromisoformat(value)
        if is_dataclass(type_hint):
            hints = get_type_hints(type_hint)
            kwargs = {}
            for field in fields(type_hint):
                if field.name in value:
                    kwargs[field.name] = _deserialize_value(
                        value[field.name],
                        hints.get(field.name, Any),
                    )
            return type_hint(**kwargs)
    return value


def _deserialize_dataclass(value: dict[str, Any], cls: type[Any]) -> Any:
    return _deserialize_value(value, cls)


class SQLiteBackboneStore:
    """SQLite-backed persistence with normalized core workflow tables."""

    def __init__(self, db_path: str) -> None:
        self.db_path = os.path.abspath(db_path)
        self._migration_metadata: dict[str, Any] = {}
        self._last_saved_signatures: dict[str, str] | None = None
        self._legacy_entries_pending_clear = False
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _init_db(self) -> None:
        connection = self._connect()
        try:
            connection.executescript(self._base_schema_sql())
            version = self._detect_schema_version(connection)
            self._migration_metadata = self._load_migration_metadata(connection)
            if 0 < version < CURRENT_SCHEMA_VERSION:
                backup_path = self._create_pre_migration_backup(connection, version)
                self._migration_metadata["last_pre_migration_backup_path"] = backup_path
                self._migration_metadata["last_pre_migration_backup_from_version"] = version
            for next_version in range(version + 1, CURRENT_SCHEMA_VERSION + 1):
                self._apply_migration(connection, next_version)
            connection.commit()
        finally:
            connection.close()

    def _base_schema_sql(self) -> str:
        return """
        CREATE TABLE IF NOT EXISTS state_entries (
            collection TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            payload TEXT NOT NULL,
            PRIMARY KEY (collection, entity_id)
        );

        CREATE TABLE IF NOT EXISTS metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """

    def _detect_schema_version(self, connection: sqlite3.Connection) -> int:
        row = connection.execute(
            "SELECT value FROM metadata WHERE key = 'schema_version'"
        ).fetchone()
        if row is not None:
            return int(row["value"])
        if any(
            self._table_exists(connection, name)
            for name in ("contracts", "suppliers", "tolerance_rules", "users")
        ):
            return 4
        if self._table_exists(connection, "files"):
            return 2
        if any(
            self._table_exists(connection, name)
            for name in ("orders", "approvals", "audit_events")
        ):
            return 1
        return 0

    def _table_exists(self, connection: sqlite3.Connection, table_name: str) -> bool:
        row = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table_name,),
        ).fetchone()
        return row is not None

    def _fetch_rows_if_table_exists(
        self,
        connection: sqlite3.Connection,
        table_name: str,
        query: str,
    ) -> list[sqlite3.Row]:
        if not self._table_exists(connection, table_name):
            return []
        return connection.execute(query).fetchall()

    def _load_migration_metadata(self, connection: sqlite3.Connection) -> dict[str, Any]:
        rows = connection.execute(
            """
            SELECT key, value FROM metadata
            WHERE key IN ('last_pre_migration_backup_path', 'last_pre_migration_backup_from_version')
            """
        ).fetchall()
        return {row["key"]: json.loads(row["value"]) for row in rows}

    def _create_pre_migration_backup(self, connection: sqlite3.Connection, from_version: int) -> str:
        backup_path = self._next_backup_path(from_version)
        backup_connection = sqlite3.connect(backup_path)
        try:
            connection.backup(backup_connection)
            backup_connection.commit()
        finally:
            backup_connection.close()
        return backup_path

    def _next_backup_path(self, from_version: int) -> str:
        base_path = f"{self.db_path}.schema-v{from_version}.pre-migration.bak"
        candidate = base_path
        suffix = 1
        while os.path.exists(candidate):
            candidate = f"{base_path}.{suffix}"
            suffix += 1
        return candidate

    def _apply_migration(self, connection: sqlite3.Connection, version: int) -> None:
        if version == 1:
            connection.executescript(self._migration_v1_sql())
        elif version == 2:
            connection.executescript(self._migration_v2_sql())
        elif version == 3:
            pass
        elif version == 4:
            connection.executescript(self._migration_v4_sql())
            self._backfill_reference_tables_from_state_entries(connection)
        elif version == 5:
            connection.executescript(self._migration_v1_sql())
            connection.executescript(self._migration_v2_sql())
            connection.executescript(self._migration_v5_sql())
        elif version == 6:
            connection.executescript(self._migration_v1_sql())
            connection.executescript(self._migration_v2_sql())
            connection.executescript(self._migration_v5_sql())
            connection.executescript(self._migration_v6_sql())
        elif version == 7:
            connection.executescript(self._migration_v1_sql())
            connection.executescript(self._migration_v2_sql())
            connection.executescript(self._migration_v5_sql())
            connection.executescript(self._migration_v6_sql())
            connection.executescript(self._migration_v7_sql())
        elif version == 8:
            connection.executescript(self._migration_v1_sql())
            connection.executescript(self._migration_v2_sql())
            connection.executescript(self._migration_v5_sql())
            connection.executescript(self._migration_v6_sql())
            connection.executescript(self._migration_v7_sql())
            connection.executescript(self._migration_v8_sql())
        elif version == 9:
            connection.executescript(self._migration_v1_sql())
            connection.executescript(self._migration_v2_sql())
            connection.executescript(self._migration_v5_sql())
            connection.executescript(self._migration_v6_sql())
            connection.executescript(self._migration_v7_sql())
            connection.executescript(self._migration_v8_sql())
            connection.executescript(self._migration_v9_sql())
        elif version == 10:
            connection.executescript(self._migration_v10_sql())
        elif version == 11:
            connection.executescript(self._migration_v11_sql())
        elif version == 12:
            connection.executescript(self._migration_v12_sql())
        elif version == 13:
            connection.executescript(self._migration_v13_sql())
        elif version == 14:
            connection.executescript(self._migration_v14_sql())
        elif version == 15:
            connection.executescript(self._migration_v15_sql())
        elif version == 16:
            connection.executescript(self._migration_v16_sql())
        elif version == 17:
            connection.executescript(self._migration_v17_sql())
        else:
            raise ValueError(f"unsupported schema version {version}")
        connection.execute(
            """
            INSERT INTO metadata (key, value) VALUES ('schema_version', ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (str(version),),
        )
        for key, value in self._migration_metadata.items():
            connection.execute(
                """
                INSERT INTO metadata (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, json.dumps(value)),
            )

    def _migration_v1_sql(self) -> str:
        return """
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            trip_no TEXT NOT NULL,
            plant_id TEXT NOT NULL,
            business_unit TEXT NOT NULL,
            route_id TEXT NOT NULL,
            supplier_id TEXT NOT NULL,
            requested_currency TEXT NOT NULL,
            planned_quantity INTEGER NOT NULL,
            status TEXT NOT NULL,
            audit_version INTEGER NOT NULL,
            snapshot_contract_id TEXT NOT NULL,
            snapshot_contract_version INTEGER NOT NULL,
            snapshot_contract_effective_date TEXT NOT NULL,
            snapshot_supplier_id TEXT NOT NULL,
            snapshot_supplier_version INTEGER NOT NULL,
            snapshot_supplier_effective_date TEXT NOT NULL,
            snapshot_currency_basis TEXT NOT NULL,
            snapshot_rate_basis TEXT NOT NULL,
            snapshot_route_id TEXT NOT NULL,
            snapshot_plant_id TEXT NOT NULL,
            snapshot_business_unit TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS approvals (
            approval_id TEXT PRIMARY KEY,
            invoice_id TEXT NOT NULL,
            status TEXT NOT NULL,
            route_group_key TEXT NOT NULL,
            route_data_scope_basis TEXT NOT NULL,
            route_candidate_approvers TEXT NOT NULL,
            current_step_key TEXT,
            current_step_group_key TEXT,
            current_step_owner_id TEXT,
            current_step_candidate_approvers TEXT,
            current_step_status TEXT,
            current_step_entered_at TEXT,
            current_owner TEXT,
            version INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS approval_history (
            approval_id TEXT NOT NULL,
            sequence_no INTEGER NOT NULL,
            action TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            at TEXT NOT NULL,
            step_key TEXT NOT NULL,
            status_after TEXT NOT NULL,
            from_owner TEXT,
            to_owner TEXT,
            note TEXT,
            PRIMARY KEY (approval_id, sequence_no)
        );

        CREATE TABLE IF NOT EXISTS audit_events (
            event_id TEXT PRIMARY KEY,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            action TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            detail_json TEXT NOT NULL,
            at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_audit_events_entity
            ON audit_events (entity_type, entity_id);
        """

    def _migration_v2_sql(self) -> str:
        return """
        CREATE TABLE IF NOT EXISTS files (
            file_id TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            owner_entity_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            storage_key TEXT NOT NULL,
            status TEXT NOT NULL,
            idempotency_key TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS jobs (
            job_id TEXT PRIMARY KEY,
            file_id TEXT NOT NULL,
            status TEXT NOT NULL,
            provider TEXT NOT NULL,
            callback_key TEXT NOT NULL,
            idempotency_key TEXT,
            last_result_hash TEXT,
            attempt_count INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS loading_rates (
            record_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            file_id TEXT NOT NULL,
            job_id TEXT NOT NULL,
            status TEXT NOT NULL,
            ai_result INTEGER,
            confirmed_result INTEGER,
            confirmed_by TEXT,
            recognized_at TEXT,
            confirmed_at TEXT,
            version INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS loading_rate_history (
            record_id TEXT NOT NULL,
            sequence_no INTEGER NOT NULL,
            action TEXT NOT NULL,
            status TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            at TEXT NOT NULL,
            detail_json TEXT NOT NULL,
            PRIMARY KEY (record_id, sequence_no)
        );

        CREATE TABLE IF NOT EXISTS invoices (
            invoice_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            amount_total REAL NOT NULL,
            currency TEXT NOT NULL,
            file_id TEXT NOT NULL,
            job_id TEXT NOT NULL,
            status TEXT NOT NULL,
            parsed_payload_json TEXT,
            match_json TEXT,
            tolerance_json TEXT,
            version INTEGER NOT NULL
        );
        """

    def _migration_v4_sql(self) -> str:
        return """
        CREATE TABLE IF NOT EXISTS contracts (
            contract_id TEXT PRIMARY KEY,
            version INTEGER NOT NULL,
            route_id TEXT NOT NULL,
            supplier_id TEXT NOT NULL,
            plant_id TEXT NOT NULL,
            business_unit TEXT NOT NULL,
            effective_date TEXT NOT NULL,
            currency_basis TEXT NOT NULL,
            rate_basis TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS suppliers (
            supplier_id TEXT PRIMARY KEY,
            version INTEGER NOT NULL,
            effective_date TEXT NOT NULL,
            quality_status TEXT NOT NULL,
            default_currency TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tolerance_rules (
            rule_id TEXT PRIMARY KEY,
            scope TEXT NOT NULL,
            scope_value TEXT NOT NULL,
            tolerance_type TEXT NOT NULL,
            threshold_value REAL NOT NULL,
            priority INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            role TEXT NOT NULL,
            allowed_plants_json TEXT NOT NULL,
            allowed_suppliers_json TEXT NOT NULL,
            allowed_bu_json TEXT NOT NULL,
            approval_groups_json TEXT NOT NULL
        );
        """

    def _migration_v5_sql(self) -> str:
        return """
        PRAGMA foreign_keys = OFF;

        CREATE TABLE IF NOT EXISTS jobs_next (
            job_id TEXT PRIMARY KEY,
            file_id TEXT NOT NULL REFERENCES files(file_id) ON DELETE CASCADE,
            status TEXT NOT NULL,
            provider TEXT NOT NULL,
            callback_key TEXT NOT NULL,
            idempotency_key TEXT,
            last_result_hash TEXT,
            attempt_count INTEGER NOT NULL
        );
        INSERT INTO jobs_next (
            job_id, file_id, status, provider, callback_key, idempotency_key, last_result_hash, attempt_count
        )
        SELECT job_id, file_id, status, provider, callback_key, idempotency_key, last_result_hash, attempt_count
        FROM jobs;
        DROP TABLE jobs;
        ALTER TABLE jobs_next RENAME TO jobs;

        CREATE TABLE IF NOT EXISTS loading_rates_next (
            record_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
            file_id TEXT NOT NULL REFERENCES files(file_id) ON DELETE CASCADE,
            job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
            status TEXT NOT NULL,
            ai_result INTEGER,
            confirmed_result INTEGER,
            confirmed_by TEXT,
            recognized_at TEXT,
            confirmed_at TEXT,
            version INTEGER NOT NULL
        );
        INSERT INTO loading_rates_next (
            record_id, order_id, file_id, job_id, status, ai_result, confirmed_result, confirmed_by,
            recognized_at, confirmed_at, version
        )
        SELECT record_id, order_id, file_id, job_id, status, ai_result, confirmed_result, confirmed_by,
               recognized_at, confirmed_at, version
        FROM loading_rates;
        DROP TABLE loading_rates;
        ALTER TABLE loading_rates_next RENAME TO loading_rates;

        CREATE TABLE IF NOT EXISTS loading_rate_history_next (
            record_id TEXT NOT NULL REFERENCES loading_rates(record_id) ON DELETE CASCADE,
            sequence_no INTEGER NOT NULL,
            action TEXT NOT NULL,
            status TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            at TEXT NOT NULL,
            detail_json TEXT NOT NULL,
            PRIMARY KEY (record_id, sequence_no)
        );
        INSERT INTO loading_rate_history_next (
            record_id, sequence_no, action, status, actor_id, at, detail_json
        )
        SELECT record_id, sequence_no, action, status, actor_id, at, detail_json
        FROM loading_rate_history;
        DROP TABLE loading_rate_history;
        ALTER TABLE loading_rate_history_next RENAME TO loading_rate_history;

        CREATE TABLE IF NOT EXISTS invoices_next (
            invoice_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
            amount_total REAL NOT NULL,
            currency TEXT NOT NULL,
            file_id TEXT NOT NULL REFERENCES files(file_id) ON DELETE CASCADE,
            job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
            status TEXT NOT NULL,
            parsed_payload_json TEXT,
            match_json TEXT,
            tolerance_json TEXT,
            version INTEGER NOT NULL
        );
        INSERT INTO invoices_next (
            invoice_id, order_id, amount_total, currency, file_id, job_id, status,
            parsed_payload_json, match_json, tolerance_json, version
        )
        SELECT invoice_id, order_id, amount_total, currency, file_id, job_id, status,
               parsed_payload_json, match_json, tolerance_json, version
        FROM invoices;
        DROP TABLE invoices;
        ALTER TABLE invoices_next RENAME TO invoices;

        CREATE TABLE IF NOT EXISTS approvals_next (
            approval_id TEXT PRIMARY KEY,
            invoice_id TEXT NOT NULL REFERENCES invoices(invoice_id) ON DELETE CASCADE,
            status TEXT NOT NULL,
            route_group_key TEXT NOT NULL,
            route_data_scope_basis TEXT NOT NULL,
            route_candidate_approvers TEXT NOT NULL,
            current_step_key TEXT,
            current_step_group_key TEXT,
            current_step_owner_id TEXT,
            current_step_candidate_approvers TEXT,
            current_step_status TEXT,
            current_step_entered_at TEXT,
            current_owner TEXT,
            version INTEGER NOT NULL
        );
        INSERT INTO approvals_next (
            approval_id, invoice_id, status, route_group_key, route_data_scope_basis,
            route_candidate_approvers, current_step_key, current_step_group_key,
            current_step_owner_id, current_step_candidate_approvers, current_step_status,
            current_step_entered_at, current_owner, version
        )
        SELECT approval_id, invoice_id, status, route_group_key, route_data_scope_basis,
               route_candidate_approvers, current_step_key, current_step_group_key,
               current_step_owner_id, current_step_candidate_approvers, current_step_status,
               current_step_entered_at, current_owner, version
        FROM approvals;
        DROP TABLE approvals;
        ALTER TABLE approvals_next RENAME TO approvals;

        CREATE TABLE IF NOT EXISTS approval_history_next (
            approval_id TEXT NOT NULL REFERENCES approvals(approval_id) ON DELETE CASCADE,
            sequence_no INTEGER NOT NULL,
            action TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            at TEXT NOT NULL,
            step_key TEXT NOT NULL,
            status_after TEXT NOT NULL,
            from_owner TEXT,
            to_owner TEXT,
            note TEXT,
            PRIMARY KEY (approval_id, sequence_no)
        );
        INSERT INTO approval_history_next (
            approval_id, sequence_no, action, actor_id, at, step_key, status_after,
            from_owner, to_owner, note
        )
        SELECT approval_id, sequence_no, action, actor_id, at, step_key, status_after,
               from_owner, to_owner, note
        FROM approval_history;
        DROP TABLE approval_history;
        ALTER TABLE approval_history_next RENAME TO approval_history;

        CREATE INDEX IF NOT EXISTS idx_jobs_file_id ON jobs (file_id);
        CREATE INDEX IF NOT EXISTS idx_loading_rates_order_id ON loading_rates (order_id);
        CREATE INDEX IF NOT EXISTS idx_loading_rates_job_id ON loading_rates (job_id);
        CREATE INDEX IF NOT EXISTS idx_invoices_order_id ON invoices (order_id);
        CREATE INDEX IF NOT EXISTS idx_invoices_job_id ON invoices (job_id);
        CREATE INDEX IF NOT EXISTS idx_approvals_invoice_id ON approvals (invoice_id);

        PRAGMA foreign_keys = ON;
        """

    def _migration_v6_sql(self) -> str:
        return """
        PRAGMA foreign_keys = OFF;

        CREATE TABLE IF NOT EXISTS files_next (
            file_id TEXT PRIMARY KEY,
            kind TEXT NOT NULL CHECK (kind IN ('loading_rate', 'invoice')),
            owner_entity_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            storage_key TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('uploaded', 'stored', 'linked', 'archived')),
            idempotency_key TEXT NOT NULL UNIQUE
        );
        INSERT INTO files_next (
            file_id, kind, owner_entity_id, filename, storage_key, status, idempotency_key
        )
        SELECT file_id, kind, owner_entity_id, filename, storage_key, status, idempotency_key
        FROM files;
        DROP TABLE files;
        ALTER TABLE files_next RENAME TO files;

        CREATE TABLE IF NOT EXISTS jobs_next (
            job_id TEXT PRIMARY KEY,
            file_id TEXT NOT NULL REFERENCES files(file_id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK (status IN ('queued', 'processing', 'succeeded', 'failed', 'retried', 'cancelled')),
            provider TEXT NOT NULL,
            callback_key TEXT NOT NULL,
            idempotency_key TEXT,
            last_result_hash TEXT,
            attempt_count INTEGER NOT NULL CHECK (attempt_count >= 1)
        );
        INSERT INTO jobs_next (
            job_id, file_id, status, provider, callback_key, idempotency_key, last_result_hash, attempt_count
        )
        SELECT job_id, file_id, status, provider, callback_key, idempotency_key, last_result_hash, attempt_count
        FROM jobs;
        DROP TABLE jobs;
        ALTER TABLE jobs_next RENAME TO jobs;

        CREATE INDEX IF NOT EXISTS idx_files_idempotency_key ON files (idempotency_key);
        CREATE INDEX IF NOT EXISTS idx_jobs_file_id ON jobs (file_id);

        PRAGMA foreign_keys = ON;
        """

    def _migration_v7_sql(self) -> str:
        return """
        PRAGMA foreign_keys = OFF;

        CREATE TABLE IF NOT EXISTS invoices_next (
            invoice_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
            amount_total REAL NOT NULL CHECK (amount_total >= 0),
            currency TEXT NOT NULL,
            file_id TEXT NOT NULL REFERENCES files(file_id) ON DELETE CASCADE,
            job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK (status IN ('uploaded', 'parsed', 'matched', 'tolerance_checked', 'submitted_for_approval')),
            parsed_payload_json TEXT,
            match_json TEXT,
            tolerance_json TEXT,
            version INTEGER NOT NULL
        );
        INSERT INTO invoices_next (
            invoice_id, order_id, amount_total, currency, file_id, job_id, status,
            parsed_payload_json, match_json, tolerance_json, version
        )
        SELECT invoice_id, order_id, amount_total, currency, file_id, job_id, status,
               parsed_payload_json, match_json, tolerance_json, version
        FROM invoices;
        DROP TABLE invoices;
        ALTER TABLE invoices_next RENAME TO invoices;
        CREATE INDEX IF NOT EXISTS idx_invoices_order_id ON invoices (order_id);
        CREATE INDEX IF NOT EXISTS idx_invoices_job_id ON invoices (job_id);

        DROP TRIGGER IF EXISTS audit_events_no_update;
        DROP TRIGGER IF EXISTS audit_events_no_delete;

        CREATE TRIGGER audit_events_no_update
        BEFORE UPDATE ON audit_events
        BEGIN
            SELECT RAISE(ABORT, 'audit_events is append-only');
        END;

        CREATE TRIGGER audit_events_no_delete
        BEFORE DELETE ON audit_events
        BEGIN
            SELECT RAISE(ABORT, 'audit_events is append-only');
        END;

        PRAGMA foreign_keys = ON;
        """

    def _migration_v8_sql(self) -> str:
        return """
        PRAGMA foreign_keys = OFF;

        CREATE TABLE IF NOT EXISTS orders_next (
            order_id TEXT PRIMARY KEY,
            trip_no TEXT NOT NULL,
            plant_id TEXT NOT NULL,
            business_unit TEXT NOT NULL,
            route_id TEXT NOT NULL,
            supplier_id TEXT NOT NULL,
            requested_currency TEXT NOT NULL,
            planned_quantity INTEGER NOT NULL CHECK (planned_quantity > 0),
            status TEXT NOT NULL CHECK (status IN ('created', 'loading_confirmed', 'invoice_matched', 'approval_ready')),
            audit_version INTEGER NOT NULL CHECK (audit_version >= 1),
            snapshot_contract_id TEXT NOT NULL,
            snapshot_contract_version INTEGER NOT NULL,
            snapshot_contract_effective_date TEXT NOT NULL,
            snapshot_supplier_id TEXT NOT NULL,
            snapshot_supplier_version INTEGER NOT NULL,
            snapshot_supplier_effective_date TEXT NOT NULL,
            snapshot_currency_basis TEXT NOT NULL,
            snapshot_rate_basis TEXT NOT NULL,
            snapshot_route_id TEXT NOT NULL,
            snapshot_plant_id TEXT NOT NULL,
            snapshot_business_unit TEXT NOT NULL
        );
        INSERT INTO orders_next (
            order_id, trip_no, plant_id, business_unit, route_id, supplier_id, requested_currency,
            planned_quantity, status, audit_version, snapshot_contract_id, snapshot_contract_version,
            snapshot_contract_effective_date, snapshot_supplier_id, snapshot_supplier_version,
            snapshot_supplier_effective_date, snapshot_currency_basis, snapshot_rate_basis,
            snapshot_route_id, snapshot_plant_id, snapshot_business_unit
        )
        SELECT order_id, trip_no, plant_id, business_unit, route_id, supplier_id, requested_currency,
               planned_quantity, status, audit_version, snapshot_contract_id, snapshot_contract_version,
               snapshot_contract_effective_date, snapshot_supplier_id, snapshot_supplier_version,
               snapshot_supplier_effective_date, snapshot_currency_basis, snapshot_rate_basis,
               snapshot_route_id, snapshot_plant_id, snapshot_business_unit
        FROM orders;
        DROP TABLE orders;
        ALTER TABLE orders_next RENAME TO orders;

        CREATE TABLE IF NOT EXISTS approvals_next (
            approval_id TEXT PRIMARY KEY,
            invoice_id TEXT NOT NULL REFERENCES invoices(invoice_id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK (status IN ('routed', 'approved', 'rejected', 'transferred')),
            route_group_key TEXT NOT NULL,
            route_data_scope_basis TEXT NOT NULL,
            route_candidate_approvers TEXT NOT NULL,
            current_step_key TEXT,
            current_step_group_key TEXT,
            current_step_owner_id TEXT,
            current_step_candidate_approvers TEXT,
            current_step_status TEXT CHECK (current_step_status IN ('routed', 'approved', 'rejected', 'transferred')),
            current_step_entered_at TEXT,
            current_owner TEXT,
            version INTEGER NOT NULL CHECK (version >= 1)
        );
        INSERT INTO approvals_next (
            approval_id, invoice_id, status, route_group_key, route_data_scope_basis,
            route_candidate_approvers, current_step_key, current_step_group_key, current_step_owner_id,
            current_step_candidate_approvers, current_step_status, current_step_entered_at, current_owner, version
        )
        SELECT approval_id, invoice_id, status, route_group_key, route_data_scope_basis,
               route_candidate_approvers, current_step_key, current_step_group_key, current_step_owner_id,
               current_step_candidate_approvers, current_step_status, current_step_entered_at, current_owner, version
        FROM approvals;
        DROP TABLE approvals;
        ALTER TABLE approvals_next RENAME TO approvals;
        CREATE INDEX IF NOT EXISTS idx_approvals_invoice_id ON approvals (invoice_id);

        CREATE TABLE IF NOT EXISTS tolerance_rules_next (
            rule_id TEXT PRIMARY KEY,
            scope TEXT NOT NULL CHECK (scope IN ('route', 'supplier', 'plant', 'global')),
            scope_value TEXT NOT NULL,
            tolerance_type TEXT NOT NULL CHECK (tolerance_type IN ('percentage', 'fixed')),
            threshold_value REAL NOT NULL CHECK (threshold_value >= 0),
            priority INTEGER NOT NULL CHECK (priority >= 1)
        );
        INSERT INTO tolerance_rules_next (
            rule_id, scope, scope_value, tolerance_type, threshold_value, priority
        )
        SELECT rule_id, scope, scope_value, tolerance_type, threshold_value, priority
        FROM tolerance_rules;
        DROP TABLE tolerance_rules;
        ALTER TABLE tolerance_rules_next RENAME TO tolerance_rules;

        CREATE TABLE IF NOT EXISTS users_next (
            user_id TEXT PRIMARY KEY,
            role TEXT NOT NULL CHECK (role IN ('admin', 'logistics_planner', 'plant_logistics', 'finance', 'procurement')),
            allowed_plants_json TEXT NOT NULL,
            allowed_suppliers_json TEXT NOT NULL,
            allowed_bu_json TEXT NOT NULL,
            approval_groups_json TEXT NOT NULL
        );
        INSERT INTO users_next (
            user_id, role, allowed_plants_json, allowed_suppliers_json, allowed_bu_json, approval_groups_json
        )
        SELECT user_id, role, allowed_plants_json, allowed_suppliers_json, allowed_bu_json, approval_groups_json
        FROM users;
        DROP TABLE users;
        ALTER TABLE users_next RENAME TO users;

        PRAGMA foreign_keys = ON;
        """

    def _migration_v9_sql(self) -> str:
        return """
        PRAGMA foreign_keys = OFF;

        CREATE TABLE IF NOT EXISTS loading_rates_next (
            record_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
            file_id TEXT NOT NULL REFERENCES files(file_id) ON DELETE CASCADE,
            job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK (status IN ('processing', 'recognized', 'confirmed', 'failed')),
            ai_result INTEGER CHECK (ai_result IS NULL OR ai_result >= 0),
            confirmed_result INTEGER CHECK (confirmed_result IS NULL OR confirmed_result >= 0),
            confirmed_by TEXT,
            recognized_at TEXT,
            confirmed_at TEXT,
            version INTEGER NOT NULL CHECK (version >= 1)
        );
        INSERT INTO loading_rates_next (
            record_id, order_id, file_id, job_id, status, ai_result, confirmed_result,
            confirmed_by, recognized_at, confirmed_at, version
        )
        SELECT record_id, order_id, file_id, job_id, status, ai_result, confirmed_result,
               confirmed_by, recognized_at, confirmed_at, version
        FROM loading_rates;
        DROP TABLE loading_rates;
        ALTER TABLE loading_rates_next RENAME TO loading_rates;
        CREATE INDEX IF NOT EXISTS idx_loading_rates_order_id ON loading_rates (order_id);
        CREATE INDEX IF NOT EXISTS idx_loading_rates_job_id ON loading_rates (job_id);

        CREATE TABLE IF NOT EXISTS approval_history_next (
            approval_id TEXT NOT NULL REFERENCES approvals(approval_id) ON DELETE CASCADE,
            sequence_no INTEGER NOT NULL CHECK (sequence_no >= 1),
            action TEXT NOT NULL CHECK (action IN ('approve', 'reject', 'transfer')),
            actor_id TEXT NOT NULL,
            at TEXT NOT NULL,
            step_key TEXT NOT NULL,
            status_after TEXT NOT NULL CHECK (status_after IN ('routed', 'approved', 'rejected', 'transferred')),
            from_owner TEXT,
            to_owner TEXT,
            note TEXT,
            PRIMARY KEY (approval_id, sequence_no)
        );
        INSERT INTO approval_history_next (
            approval_id, sequence_no, action, actor_id, at, step_key, status_after,
            from_owner, to_owner, note
        )
        SELECT approval_id, sequence_no, action, actor_id, at, step_key, status_after,
               from_owner, to_owner, note
        FROM approval_history;
        DROP TABLE approval_history;
        ALTER TABLE approval_history_next RENAME TO approval_history;

        CREATE TABLE IF NOT EXISTS contracts_next (
            contract_id TEXT PRIMARY KEY,
            version INTEGER NOT NULL CHECK (version >= 1),
            route_id TEXT NOT NULL,
            supplier_id TEXT NOT NULL,
            plant_id TEXT NOT NULL,
            business_unit TEXT NOT NULL,
            effective_date TEXT NOT NULL,
            currency_basis TEXT NOT NULL,
            rate_basis TEXT NOT NULL
        );
        INSERT INTO contracts_next (
            contract_id, version, route_id, supplier_id, plant_id, business_unit,
            effective_date, currency_basis, rate_basis
        )
        SELECT contract_id, version, route_id, supplier_id, plant_id, business_unit,
               effective_date, currency_basis, rate_basis
        FROM contracts;
        DROP TABLE contracts;
        ALTER TABLE contracts_next RENAME TO contracts;

        CREATE TABLE IF NOT EXISTS suppliers_next (
            supplier_id TEXT PRIMARY KEY,
            version INTEGER NOT NULL CHECK (version >= 1),
            effective_date TEXT NOT NULL,
            quality_status TEXT NOT NULL,
            default_currency TEXT NOT NULL
        );
        INSERT INTO suppliers_next (
            supplier_id, version, effective_date, quality_status, default_currency
        )
        SELECT supplier_id, version, effective_date, quality_status, default_currency
        FROM suppliers;
        DROP TABLE suppliers;
        ALTER TABLE suppliers_next RENAME TO suppliers;

        PRAGMA foreign_keys = ON;
        """

    def _migration_v10_sql(self) -> str:
        return """
        PRAGMA foreign_keys = OFF;

        CREATE TABLE IF NOT EXISTS contracts_next (
            contract_id TEXT PRIMARY KEY CHECK (length(trim(contract_id)) > 0),
            version INTEGER NOT NULL CHECK (version >= 1),
            route_id TEXT NOT NULL CHECK (length(trim(route_id)) > 0),
            supplier_id TEXT NOT NULL CHECK (length(trim(supplier_id)) > 0),
            plant_id TEXT NOT NULL CHECK (length(trim(plant_id)) > 0),
            business_unit TEXT NOT NULL CHECK (length(trim(business_unit)) > 0),
            effective_date TEXT NOT NULL CHECK (length(trim(effective_date)) > 0),
            currency_basis TEXT NOT NULL CHECK (length(trim(currency_basis)) > 0),
            rate_basis TEXT NOT NULL CHECK (length(trim(rate_basis)) > 0)
        );
        INSERT INTO contracts_next (
            contract_id, version, route_id, supplier_id, plant_id, business_unit,
            effective_date, currency_basis, rate_basis
        )
        SELECT contract_id, version, route_id, supplier_id, plant_id, business_unit,
               effective_date, currency_basis, rate_basis
        FROM contracts;
        DROP TABLE contracts;
        ALTER TABLE contracts_next RENAME TO contracts;

        CREATE TABLE IF NOT EXISTS suppliers_next (
            supplier_id TEXT PRIMARY KEY CHECK (length(trim(supplier_id)) > 0),
            version INTEGER NOT NULL CHECK (version >= 1),
            effective_date TEXT NOT NULL CHECK (length(trim(effective_date)) > 0),
            quality_status TEXT NOT NULL CHECK (length(trim(quality_status)) > 0),
            default_currency TEXT NOT NULL CHECK (length(trim(default_currency)) > 0)
        );
        INSERT INTO suppliers_next (
            supplier_id, version, effective_date, quality_status, default_currency
        )
        SELECT supplier_id, version, effective_date, quality_status, default_currency
        FROM suppliers;
        DROP TABLE suppliers;
        ALTER TABLE suppliers_next RENAME TO suppliers;

        PRAGMA foreign_keys = ON;
        """

    def _migration_v11_sql(self) -> str:
        return """
        DROP INDEX IF EXISTS idx_approvals_invoice_id;
        CREATE UNIQUE INDEX IF NOT EXISTS idx_approvals_invoice_id ON approvals (invoice_id);
        """

    def _migration_v12_sql(self) -> str:
        return """
        DROP INDEX IF EXISTS idx_loading_rates_job_id;
        CREATE UNIQUE INDEX IF NOT EXISTS idx_loading_rates_job_id ON loading_rates (job_id);

        DROP INDEX IF EXISTS idx_invoices_job_id;
        CREATE UNIQUE INDEX IF NOT EXISTS idx_invoices_job_id ON invoices (job_id);
        """

    def _migration_v13_sql(self) -> str:
        return """
        PRAGMA foreign_keys = OFF;

        CREATE TABLE IF NOT EXISTS loading_rate_history_next (
            record_id TEXT NOT NULL REFERENCES loading_rates(record_id) ON DELETE CASCADE,
            sequence_no INTEGER NOT NULL CHECK (sequence_no >= 1),
            action TEXT NOT NULL CHECK (action IN ('processing_started', 'recognized', 'processing_failed', 'confirmed')),
            status TEXT NOT NULL CHECK (status IN ('processing', 'recognized', 'confirmed', 'failed')),
            actor_id TEXT NOT NULL,
            at TEXT NOT NULL,
            detail_json TEXT NOT NULL,
            PRIMARY KEY (record_id, sequence_no)
        );
        INSERT INTO loading_rate_history_next (
            record_id, sequence_no, action, status, actor_id, at, detail_json
        )
        SELECT record_id, sequence_no, action, status, actor_id, at, detail_json
        FROM loading_rate_history;
        DROP TABLE loading_rate_history;
        ALTER TABLE loading_rate_history_next RENAME TO loading_rate_history;

        DROP TRIGGER IF EXISTS loading_rate_history_no_update;
        DROP TRIGGER IF EXISTS loading_rate_history_no_delete;
        DROP TRIGGER IF EXISTS approval_history_no_update;
        DROP TRIGGER IF EXISTS approval_history_no_delete;

        CREATE TRIGGER loading_rate_history_no_update
        BEFORE UPDATE ON loading_rate_history
        BEGIN
            SELECT RAISE(ABORT, 'loading_rate_history is append-only');
        END;

        CREATE TRIGGER loading_rate_history_no_delete
        BEFORE DELETE ON loading_rate_history
        WHEN EXISTS (
            SELECT 1 FROM loading_rates WHERE record_id = OLD.record_id
        )
        BEGIN
            SELECT RAISE(ABORT, 'loading_rate_history is append-only');
        END;

        CREATE TRIGGER approval_history_no_update
        BEFORE UPDATE ON approval_history
        BEGIN
            SELECT RAISE(ABORT, 'approval_history is append-only');
        END;

        CREATE TRIGGER approval_history_no_delete
        BEFORE DELETE ON approval_history
        WHEN EXISTS (
            SELECT 1 FROM approvals WHERE approval_id = OLD.approval_id
        )
        BEGIN
            SELECT RAISE(ABORT, 'approval_history is append-only');
        END;

        PRAGMA foreign_keys = ON;
        """

    def _migration_v14_sql(self) -> str:
        return """
        PRAGMA foreign_keys = OFF;

        DROP TRIGGER IF EXISTS approval_history_no_update;
        DROP TRIGGER IF EXISTS approval_history_no_delete;

        CREATE TABLE IF NOT EXISTS orders_next (
            order_id TEXT PRIMARY KEY CHECK (length(trim(order_id)) > 0),
            trip_no TEXT NOT NULL CHECK (length(trim(trip_no)) > 0),
            plant_id TEXT NOT NULL CHECK (length(trim(plant_id)) > 0),
            business_unit TEXT NOT NULL CHECK (length(trim(business_unit)) > 0),
            route_id TEXT NOT NULL CHECK (length(trim(route_id)) > 0),
            supplier_id TEXT NOT NULL CHECK (length(trim(supplier_id)) > 0),
            requested_currency TEXT NOT NULL CHECK (length(trim(requested_currency)) > 0),
            planned_quantity INTEGER NOT NULL CHECK (planned_quantity > 0),
            status TEXT NOT NULL CHECK (status IN ('created', 'loading_confirmed', 'invoice_matched', 'approval_ready')),
            audit_version INTEGER NOT NULL CHECK (audit_version >= 1),
            snapshot_contract_id TEXT NOT NULL CHECK (length(trim(snapshot_contract_id)) > 0),
            snapshot_contract_version INTEGER NOT NULL CHECK (snapshot_contract_version >= 1),
            snapshot_contract_effective_date TEXT NOT NULL CHECK (length(trim(snapshot_contract_effective_date)) > 0),
            snapshot_supplier_id TEXT NOT NULL CHECK (length(trim(snapshot_supplier_id)) > 0),
            snapshot_supplier_version INTEGER NOT NULL CHECK (snapshot_supplier_version >= 1),
            snapshot_supplier_effective_date TEXT NOT NULL CHECK (length(trim(snapshot_supplier_effective_date)) > 0),
            snapshot_currency_basis TEXT NOT NULL CHECK (length(trim(snapshot_currency_basis)) > 0),
            snapshot_rate_basis TEXT NOT NULL CHECK (length(trim(snapshot_rate_basis)) > 0),
            snapshot_route_id TEXT NOT NULL CHECK (length(trim(snapshot_route_id)) > 0),
            snapshot_plant_id TEXT NOT NULL CHECK (length(trim(snapshot_plant_id)) > 0),
            snapshot_business_unit TEXT NOT NULL CHECK (length(trim(snapshot_business_unit)) > 0)
        );
        INSERT INTO orders_next (
            order_id, trip_no, plant_id, business_unit, route_id, supplier_id, requested_currency,
            planned_quantity, status, audit_version, snapshot_contract_id, snapshot_contract_version,
            snapshot_contract_effective_date, snapshot_supplier_id, snapshot_supplier_version,
            snapshot_supplier_effective_date, snapshot_currency_basis, snapshot_rate_basis,
            snapshot_route_id, snapshot_plant_id, snapshot_business_unit
        )
        SELECT order_id, trip_no, plant_id, business_unit, route_id, supplier_id, requested_currency,
               planned_quantity, status, audit_version, snapshot_contract_id, snapshot_contract_version,
               snapshot_contract_effective_date, snapshot_supplier_id, snapshot_supplier_version,
               snapshot_supplier_effective_date, snapshot_currency_basis, snapshot_rate_basis,
               snapshot_route_id, snapshot_plant_id, snapshot_business_unit
        FROM orders;
        DROP TABLE orders;
        ALTER TABLE orders_next RENAME TO orders;

        CREATE TABLE IF NOT EXISTS files_next (
            file_id TEXT PRIMARY KEY CHECK (length(trim(file_id)) > 0),
            kind TEXT NOT NULL CHECK (kind IN ('loading_rate', 'invoice')),
            owner_entity_id TEXT NOT NULL CHECK (length(trim(owner_entity_id)) > 0),
            filename TEXT NOT NULL CHECK (length(trim(filename)) > 0),
            storage_key TEXT NOT NULL CHECK (length(trim(storage_key)) > 0),
            status TEXT NOT NULL CHECK (status IN ('uploaded', 'stored', 'linked', 'archived')),
            idempotency_key TEXT NOT NULL UNIQUE CHECK (length(trim(idempotency_key)) > 0)
        );
        INSERT INTO files_next (
            file_id, kind, owner_entity_id, filename, storage_key, status, idempotency_key
        )
        SELECT file_id, kind, owner_entity_id, filename, storage_key, status, idempotency_key
        FROM files;
        DROP TABLE files;
        ALTER TABLE files_next RENAME TO files;
        CREATE INDEX IF NOT EXISTS idx_files_idempotency_key ON files (idempotency_key);

        CREATE TABLE IF NOT EXISTS jobs_next (
            job_id TEXT PRIMARY KEY CHECK (length(trim(job_id)) > 0),
            file_id TEXT NOT NULL CHECK (length(trim(file_id)) > 0) REFERENCES files(file_id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK (status IN ('queued', 'processing', 'succeeded', 'failed', 'retried', 'cancelled')),
            provider TEXT NOT NULL CHECK (length(trim(provider)) > 0),
            callback_key TEXT NOT NULL CHECK (length(trim(callback_key)) > 0),
            idempotency_key TEXT CHECK (idempotency_key IS NULL OR length(trim(idempotency_key)) > 0),
            last_result_hash TEXT CHECK (last_result_hash IS NULL OR length(trim(last_result_hash)) > 0),
            attempt_count INTEGER NOT NULL CHECK (attempt_count >= 1)
        );
        INSERT INTO jobs_next (
            job_id, file_id, status, provider, callback_key, idempotency_key, last_result_hash, attempt_count
        )
        SELECT job_id, file_id, status, provider, callback_key, idempotency_key, last_result_hash, attempt_count
        FROM jobs;
        DROP TABLE jobs;
        ALTER TABLE jobs_next RENAME TO jobs;
        CREATE INDEX IF NOT EXISTS idx_jobs_file_id ON jobs (file_id);

        CREATE TABLE IF NOT EXISTS invoices_next (
            invoice_id TEXT PRIMARY KEY CHECK (length(trim(invoice_id)) > 0),
            order_id TEXT NOT NULL CHECK (length(trim(order_id)) > 0) REFERENCES orders(order_id) ON DELETE CASCADE,
            amount_total REAL NOT NULL CHECK (amount_total >= 0),
            currency TEXT NOT NULL CHECK (length(trim(currency)) > 0),
            file_id TEXT NOT NULL CHECK (length(trim(file_id)) > 0) REFERENCES files(file_id) ON DELETE CASCADE,
            job_id TEXT NOT NULL CHECK (length(trim(job_id)) > 0) REFERENCES jobs(job_id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK (status IN ('uploaded', 'parsed', 'matched', 'tolerance_checked', 'submitted_for_approval')),
            parsed_payload_json TEXT CHECK (parsed_payload_json IS NULL OR length(trim(parsed_payload_json)) > 0),
            match_json TEXT CHECK (match_json IS NULL OR length(trim(match_json)) > 0),
            tolerance_json TEXT CHECK (tolerance_json IS NULL OR length(trim(tolerance_json)) > 0),
            version INTEGER NOT NULL CHECK (version >= 1)
        );
        INSERT INTO invoices_next (
            invoice_id, order_id, amount_total, currency, file_id, job_id, status,
            parsed_payload_json, match_json, tolerance_json, version
        )
        SELECT invoice_id, order_id, amount_total, currency, file_id, job_id, status,
               parsed_payload_json, match_json, tolerance_json, version
        FROM invoices;
        DROP TABLE invoices;
        ALTER TABLE invoices_next RENAME TO invoices;
        CREATE INDEX IF NOT EXISTS idx_invoices_order_id ON invoices (order_id);
        DROP INDEX IF EXISTS idx_invoices_job_id;
        CREATE UNIQUE INDEX IF NOT EXISTS idx_invoices_job_id ON invoices (job_id);

        CREATE TABLE IF NOT EXISTS approvals_next (
            approval_id TEXT PRIMARY KEY CHECK (length(trim(approval_id)) > 0),
            invoice_id TEXT NOT NULL CHECK (length(trim(invoice_id)) > 0) REFERENCES invoices(invoice_id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK (status IN ('routed', 'approved', 'rejected', 'transferred')),
            route_group_key TEXT NOT NULL CHECK (length(trim(route_group_key)) > 0),
            route_data_scope_basis TEXT NOT NULL CHECK (length(trim(route_data_scope_basis)) > 0),
            route_candidate_approvers TEXT NOT NULL CHECK (length(trim(route_candidate_approvers)) > 0),
            current_step_key TEXT CHECK (current_step_key IS NULL OR length(trim(current_step_key)) > 0),
            current_step_group_key TEXT CHECK (current_step_group_key IS NULL OR length(trim(current_step_group_key)) > 0),
            current_step_owner_id TEXT CHECK (current_step_owner_id IS NULL OR length(trim(current_step_owner_id)) > 0),
            current_step_candidate_approvers TEXT CHECK (current_step_candidate_approvers IS NULL OR length(trim(current_step_candidate_approvers)) > 0),
            current_step_status TEXT CHECK (current_step_status IN ('routed', 'approved', 'rejected', 'transferred')),
            current_step_entered_at TEXT CHECK (current_step_entered_at IS NULL OR length(trim(current_step_entered_at)) > 0),
            current_owner TEXT CHECK (current_owner IS NULL OR length(trim(current_owner)) > 0),
            version INTEGER NOT NULL CHECK (version >= 1)
        );
        INSERT INTO approvals_next (
            approval_id, invoice_id, status, route_group_key, route_data_scope_basis,
            route_candidate_approvers, current_step_key, current_step_group_key, current_step_owner_id,
            current_step_candidate_approvers, current_step_status, current_step_entered_at, current_owner, version
        )
        SELECT approval_id, invoice_id, status, route_group_key, route_data_scope_basis,
               route_candidate_approvers, current_step_key, current_step_group_key, current_step_owner_id,
               current_step_candidate_approvers, current_step_status, current_step_entered_at, current_owner, version
        FROM approvals;
        DROP TABLE approvals;
        ALTER TABLE approvals_next RENAME TO approvals;
        DROP INDEX IF EXISTS idx_approvals_invoice_id;
        CREATE UNIQUE INDEX IF NOT EXISTS idx_approvals_invoice_id ON approvals (invoice_id);

        CREATE TRIGGER approval_history_no_update
        BEFORE UPDATE ON approval_history
        BEGIN
            SELECT RAISE(ABORT, 'approval_history is append-only');
        END;

        CREATE TRIGGER approval_history_no_delete
        BEFORE DELETE ON approval_history
        WHEN EXISTS (
            SELECT 1 FROM approvals WHERE approval_id = OLD.approval_id
        )
        BEGIN
            SELECT RAISE(ABORT, 'approval_history is append-only');
        END;

        CREATE TABLE IF NOT EXISTS tolerance_rules_next (
            rule_id TEXT PRIMARY KEY CHECK (length(trim(rule_id)) > 0),
            scope TEXT NOT NULL CHECK (scope IN ('route', 'supplier', 'plant', 'global')),
            scope_value TEXT NOT NULL CHECK (length(trim(scope_value)) > 0),
            tolerance_type TEXT NOT NULL CHECK (tolerance_type IN ('percentage', 'fixed')),
            threshold_value REAL NOT NULL CHECK (threshold_value >= 0),
            priority INTEGER NOT NULL CHECK (priority >= 1)
        );
        INSERT INTO tolerance_rules_next (
            rule_id, scope, scope_value, tolerance_type, threshold_value, priority
        )
        SELECT rule_id, scope, scope_value, tolerance_type, threshold_value, priority
        FROM tolerance_rules;
        DROP TABLE tolerance_rules;
        ALTER TABLE tolerance_rules_next RENAME TO tolerance_rules;

        CREATE TABLE IF NOT EXISTS users_next (
            user_id TEXT PRIMARY KEY CHECK (length(trim(user_id)) > 0),
            role TEXT NOT NULL CHECK (role IN ('admin', 'logistics_planner', 'plant_logistics', 'finance', 'procurement')),
            allowed_plants_json TEXT NOT NULL CHECK (length(trim(allowed_plants_json)) > 0),
            allowed_suppliers_json TEXT NOT NULL CHECK (length(trim(allowed_suppliers_json)) > 0),
            allowed_bu_json TEXT NOT NULL CHECK (length(trim(allowed_bu_json)) > 0),
            approval_groups_json TEXT NOT NULL CHECK (length(trim(approval_groups_json)) > 0)
        );
        INSERT INTO users_next (
            user_id, role, allowed_plants_json, allowed_suppliers_json, allowed_bu_json, approval_groups_json
        )
        SELECT user_id, role, allowed_plants_json, allowed_suppliers_json, allowed_bu_json, approval_groups_json
        FROM users;
        DROP TABLE users;
        ALTER TABLE users_next RENAME TO users;

        PRAGMA foreign_keys = ON;
        """

    def _backfill_reference_tables_from_state_entries(self, connection: sqlite3.Connection) -> None:
        ref_specs = (
            ("contracts", ContractReference, self._contract_row, "contract_id"),
            ("suppliers", SupplierReference, self._supplier_row, "supplier_id"),
            ("tolerance_rules", ToleranceRule, self._tolerance_rule_row, "rule_id"),
            ("users", UserContext, self._user_row, "user_id"),
        )
        for collection, cls, row_builder, id_field in ref_specs:
            has_rows = connection.execute(
                f"SELECT COUNT(*) AS count FROM {collection}"
            ).fetchone()["count"]
            if has_rows:
                continue
            rows = connection.execute(
                "SELECT entity_id, payload FROM state_entries WHERE collection = ? ORDER BY entity_id",
                (collection,),
            ).fetchall()
            if not rows:
                continue
            entities = [
                _deserialize_dataclass(json.loads(row["payload"]), cls)
                for row in rows
            ]
            placeholders = {
                "contracts": "(?, ?, ?, ?, ?, ?, ?, ?, ?)",
                "suppliers": "(?, ?, ?, ?, ?)",
                "tolerance_rules": "(?, ?, ?, ?, ?, ?)",
                "users": "(?, ?, ?, ?, ?, ?)",
            }[collection]
            columns = {
                "contracts": "contract_id, version, route_id, supplier_id, plant_id, business_unit, effective_date, currency_basis, rate_basis",
                "suppliers": "supplier_id, version, effective_date, quality_status, default_currency",
                "tolerance_rules": "rule_id, scope, scope_value, tolerance_type, threshold_value, priority",
                "users": "user_id, role, allowed_plants_json, allowed_suppliers_json, allowed_bu_json, approval_groups_json",
            }[collection]
            connection.executemany(
                f"INSERT INTO {collection} ({columns}) VALUES {placeholders}",
                [row_builder(entity) for entity in entities],
            )
            connection.execute(
                "DELETE FROM state_entries WHERE collection = ?",
                (collection,),
            )

    def _migration_v15_sql(self) -> str:
        return """
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS routing_recommendations (
            recommendation_id TEXT PRIMARY KEY CHECK (length(trim(recommendation_id)) > 0),
            batch_key TEXT NOT NULL CHECK (length(trim(batch_key)) > 0),
            status TEXT NOT NULL CHECK (status IN ('ready', 'blocked', 'failed')),
            created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
            created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
            order_ids_json TEXT NOT NULL CHECK (length(trim(order_ids_json)) > 0),
            objective_priority_json TEXT NOT NULL CHECK (length(trim(objective_priority_json)) > 0),
            ai_provider TEXT NOT NULL CHECK (length(trim(ai_provider)) > 0),
            model_version TEXT NOT NULL CHECK (length(trim(model_version)) > 0),
            prompt_version TEXT NOT NULL CHECK (length(trim(prompt_version)) > 0),
            dynamic_snapshot_json TEXT NOT NULL CHECK (length(trim(dynamic_snapshot_json)) > 0),
            baseline_summary_json TEXT NOT NULL CHECK (length(trim(baseline_summary_json)) > 0),
            selected_candidate_id TEXT CHECK (selected_candidate_id IS NULL OR length(trim(selected_candidate_id)) > 0),
            error_message TEXT CHECK (error_message IS NULL OR length(trim(error_message)) > 0)
        );

        CREATE TABLE IF NOT EXISTS routing_recommendation_candidates (
            recommendation_id TEXT NOT NULL CHECK (length(trim(recommendation_id)) > 0)
                REFERENCES routing_recommendations(recommendation_id) ON DELETE CASCADE,
            candidate_id TEXT NOT NULL CHECK (length(trim(candidate_id)) > 0),
            candidate_rank INTEGER NOT NULL CHECK (candidate_rank >= 1),
            status TEXT NOT NULL CHECK (status IN ('valid', 'invalid')),
            on_time_feasible INTEGER NOT NULL CHECK (on_time_feasible IN (0, 1)),
            projected_unit_cost REAL NOT NULL,
            utilization_score REAL NOT NULL,
            payload_json TEXT NOT NULL CHECK (length(trim(payload_json)) > 0),
            PRIMARY KEY (recommendation_id, candidate_id)
        );

        CREATE TABLE IF NOT EXISTS routing_recommendation_decisions (
            recommendation_id TEXT NOT NULL CHECK (length(trim(recommendation_id)) > 0)
                REFERENCES routing_recommendations(recommendation_id) ON DELETE CASCADE,
            sequence_no INTEGER NOT NULL CHECK (sequence_no >= 1),
            action TEXT NOT NULL CHECK (action IN ('accept', 'reject', 'override')),
            actor_id TEXT NOT NULL CHECK (length(trim(actor_id)) > 0),
            at TEXT NOT NULL CHECK (length(trim(at)) > 0),
            selected_candidate_id TEXT CHECK (selected_candidate_id IS NULL OR length(trim(selected_candidate_id)) > 0),
            note TEXT CHECK (note IS NULL OR length(trim(note)) > 0),
            override_payload_json TEXT CHECK (override_payload_json IS NULL OR length(trim(override_payload_json)) > 0),
            PRIMARY KEY (recommendation_id, sequence_no)
        );

        CREATE INDEX IF NOT EXISTS idx_routing_recommendations_created_by
            ON routing_recommendations (created_by);
        CREATE INDEX IF NOT EXISTS idx_routing_candidates_recommendation
            ON routing_recommendation_candidates (recommendation_id, candidate_rank);
        CREATE INDEX IF NOT EXISTS idx_routing_decisions_recommendation
            ON routing_recommendation_decisions (recommendation_id, sequence_no);
        """

    def _migration_v16_sql(self) -> str:
        return """
        PRAGMA foreign_keys = OFF;

        CREATE TABLE IF NOT EXISTS routing_recommendations_next (
            recommendation_id TEXT PRIMARY KEY CHECK (length(trim(recommendation_id)) > 0),
            batch_key TEXT NOT NULL CHECK (length(trim(batch_key)) > 0),
            status TEXT NOT NULL CHECK (status IN ('ready', 'blocked', 'failed')),
            created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
            created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
            order_ids_json TEXT NOT NULL CHECK (length(trim(order_ids_json)) > 0),
            objective_priority_json TEXT NOT NULL CHECK (length(trim(objective_priority_json)) > 0),
            ai_provider TEXT NOT NULL CHECK (length(trim(ai_provider)) > 0),
            model_version TEXT NOT NULL CHECK (length(trim(model_version)) > 0),
            prompt_version TEXT NOT NULL CHECK (length(trim(prompt_version)) > 0),
            dynamic_snapshot_json TEXT NOT NULL CHECK (length(trim(dynamic_snapshot_json)) > 0),
            baseline_summary_json TEXT NOT NULL CHECK (length(trim(baseline_summary_json)) > 0),
            selected_candidate_id TEXT CHECK (selected_candidate_id IS NULL OR length(trim(selected_candidate_id)) > 0),
            execution_document_id TEXT CHECK (execution_document_id IS NULL OR length(trim(execution_document_id)) > 0),
            error_message TEXT CHECK (error_message IS NULL OR length(trim(error_message)) > 0)
        );
        INSERT INTO routing_recommendations_next (
            recommendation_id, batch_key, status, created_at, created_by, order_ids_json,
            objective_priority_json, ai_provider, model_version, prompt_version,
            dynamic_snapshot_json, baseline_summary_json, selected_candidate_id, execution_document_id, error_message
        )
        SELECT recommendation_id, batch_key, status, created_at, created_by, order_ids_json,
               objective_priority_json, ai_provider, model_version, prompt_version,
               dynamic_snapshot_json, baseline_summary_json, selected_candidate_id, NULL, error_message
        FROM routing_recommendations;
        DROP TABLE routing_recommendations;
        ALTER TABLE routing_recommendations_next RENAME TO routing_recommendations;
        CREATE INDEX IF NOT EXISTS idx_routing_recommendations_created_by
            ON routing_recommendations (created_by);

        CREATE TABLE IF NOT EXISTS execution_documents (
            execution_document_id TEXT PRIMARY KEY CHECK (length(trim(execution_document_id)) > 0),
            status TEXT NOT NULL CHECK (status IN ('draft', 'confirmed', 'cancelled')),
            recommendation_id TEXT NOT NULL CHECK (length(trim(recommendation_id)) > 0)
                REFERENCES routing_recommendations(recommendation_id) ON DELETE CASCADE,
            candidate_id TEXT NOT NULL CHECK (length(trim(candidate_id)) > 0),
            created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
            created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
            note TEXT CHECK (note IS NULL OR length(trim(note)) > 0),
            payload_json TEXT NOT NULL CHECK (length(trim(payload_json)) > 0)
        );

        CREATE TABLE IF NOT EXISTS execution_document_orders (
            execution_document_id TEXT NOT NULL CHECK (length(trim(execution_document_id)) > 0)
                REFERENCES execution_documents(execution_document_id) ON DELETE CASCADE,
            order_id TEXT NOT NULL CHECK (length(trim(order_id)) > 0)
                REFERENCES orders(order_id) ON DELETE CASCADE,
            recommendation_id TEXT NOT NULL CHECK (length(trim(recommendation_id)) > 0),
            candidate_id TEXT NOT NULL CHECK (length(trim(candidate_id)) > 0),
            sequence_no INTEGER NOT NULL CHECK (sequence_no >= 1),
            PRIMARY KEY (execution_document_id, order_id)
        );

        CREATE INDEX IF NOT EXISTS idx_execution_documents_recommendation
            ON execution_documents (recommendation_id);
        CREATE INDEX IF NOT EXISTS idx_execution_document_orders_order
            ON execution_document_orders (order_id);

        PRAGMA foreign_keys = ON;
        """

    def _migration_v17_sql(self) -> str:
        return """
        PRAGMA foreign_keys = OFF;

        DROP TRIGGER IF EXISTS loading_rate_history_no_update;
        DROP TRIGGER IF EXISTS loading_rate_history_no_delete;

        CREATE TABLE IF NOT EXISTS loading_rates_next (
            record_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
            file_id TEXT NOT NULL REFERENCES files(file_id) ON DELETE CASCADE,
            job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK (status IN ('processing', 'recognized', 'manual_review_required', 'confirmed', 'failed')),
            ai_result INTEGER CHECK (ai_result IS NULL OR ai_result >= 0),
            ai_confidence REAL,
            visual_evidence_json TEXT CHECK (visual_evidence_json IS NULL OR length(trim(visual_evidence_json)) > 0),
            ai_provider TEXT CHECK (ai_provider IS NULL OR length(trim(ai_provider)) > 0),
            ai_model_version TEXT CHECK (ai_model_version IS NULL OR length(trim(ai_model_version)) > 0),
            manual_review_reason TEXT CHECK (manual_review_reason IS NULL OR length(trim(manual_review_reason)) > 0),
            confirmed_result INTEGER CHECK (confirmed_result IS NULL OR confirmed_result >= 0),
            confirmed_by TEXT CHECK (confirmed_by IS NULL OR length(trim(confirmed_by)) > 0),
            recognized_at TEXT,
            confirmed_at TEXT,
            version INTEGER NOT NULL CHECK (version >= 1)
        );
        INSERT INTO loading_rates_next (
            record_id, order_id, file_id, job_id, status, ai_result, ai_confidence, visual_evidence_json,
            ai_provider, ai_model_version, manual_review_reason, confirmed_result, confirmed_by,
            recognized_at, confirmed_at, version
        )
        SELECT record_id, order_id, file_id, job_id, status, ai_result, NULL, NULL,
               NULL, NULL, NULL, confirmed_result, confirmed_by, recognized_at, confirmed_at, version
        FROM loading_rates;
        DROP TABLE loading_rates;
        ALTER TABLE loading_rates_next RENAME TO loading_rates;
        CREATE INDEX IF NOT EXISTS idx_loading_rates_order_id ON loading_rates (order_id);
        CREATE UNIQUE INDEX IF NOT EXISTS idx_loading_rates_job_id ON loading_rates (job_id);

        CREATE TABLE IF NOT EXISTS loading_rate_history_next (
            record_id TEXT NOT NULL REFERENCES loading_rates(record_id) ON DELETE CASCADE,
            sequence_no INTEGER NOT NULL CHECK (sequence_no >= 1),
            action TEXT NOT NULL CHECK (action IN ('processing_started', 'recognized', 'manual_review_required', 'processing_failed', 'confirmed')),
            status TEXT NOT NULL CHECK (status IN ('processing', 'recognized', 'manual_review_required', 'confirmed', 'failed')),
            actor_id TEXT NOT NULL,
            at TEXT NOT NULL,
            detail_json TEXT NOT NULL,
            PRIMARY KEY (record_id, sequence_no)
        );
        INSERT INTO loading_rate_history_next (
            record_id, sequence_no, action, status, actor_id, at, detail_json
        )
        SELECT record_id, sequence_no, action, status, actor_id, at, detail_json
        FROM loading_rate_history;
        DROP TABLE loading_rate_history;
        ALTER TABLE loading_rate_history_next RENAME TO loading_rate_history;

        DROP TRIGGER IF EXISTS loading_rate_history_no_update;
        DROP TRIGGER IF EXISTS loading_rate_history_no_delete;

        CREATE TRIGGER loading_rate_history_no_update
        BEFORE UPDATE ON loading_rate_history
        WHEN EXISTS (
            SELECT 1 FROM loading_rates WHERE record_id = OLD.record_id
        )
        BEGIN
            SELECT RAISE(ABORT, 'loading_rate_history is append-only');
        END;

        CREATE TRIGGER loading_rate_history_no_delete
        BEFORE DELETE ON loading_rate_history
        WHEN EXISTS (
            SELECT 1 FROM loading_rates WHERE record_id = OLD.record_id
        )
        BEGIN
            SELECT RAISE(ABORT, 'loading_rate_history is append-only');
        END;

        PRAGMA foreign_keys = ON;
        """

    def _build_metadata(self, state: dict[str, Any]) -> dict[str, Any]:
        metadata = {
            "schema_version": CURRENT_SCHEMA_VERSION,
            "id_counter": state["id_counter"],
            "upload_index": {"|".join(key): list(value) for key, value in state["upload_index"].items()},
            "loading_rates_by_job": state["loading_rates_by_job"],
            "invoices_by_job": state["invoices_by_job"],
            "execution_documents_by_order": state["execution_documents_by_order"],
        }
        metadata.update(self._migration_metadata)
        return metadata

    def _state_signature(self, value: Any) -> str:
        return json.dumps(_serialize_value(value), sort_keys=True)

    def _state_signatures(
        self,
        state: dict[str, Any],
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        metadata = metadata or self._build_metadata(state)
        signatures = {"metadata": self._state_signature(metadata)}
        for collection in _ALL_COLLECTIONS:
            signatures[collection] = self._state_signature(state[collection])
        return signatures

    def load_state(self) -> dict[str, Any] | None:
        connection = self._connect()
        try:
            metadata_rows = self._fetch_rows_if_table_exists(
                connection,
                "metadata",
                "SELECT key, value FROM metadata",
            )
            entry_rows = self._fetch_rows_if_table_exists(
                connection,
                "state_entries",
                "SELECT collection, entity_id, payload FROM state_entries ORDER BY collection, entity_id",
            )
            order_rows = self._fetch_rows_if_table_exists(
                connection,
                "orders",
                "SELECT * FROM orders ORDER BY order_id",
            )
            file_rows = self._fetch_rows_if_table_exists(
                connection,
                "files",
                "SELECT * FROM files ORDER BY file_id",
            )
            job_rows = self._fetch_rows_if_table_exists(
                connection,
                "jobs",
                "SELECT * FROM jobs ORDER BY job_id",
            )
            loading_rate_rows = self._fetch_rows_if_table_exists(
                connection,
                "loading_rates",
                "SELECT * FROM loading_rates ORDER BY record_id",
            )
            loading_rate_history_rows = self._fetch_rows_if_table_exists(
                connection,
                "loading_rate_history",
                "SELECT * FROM loading_rate_history ORDER BY record_id, sequence_no",
            )
            invoice_rows = self._fetch_rows_if_table_exists(
                connection,
                "invoices",
                "SELECT * FROM invoices ORDER BY invoice_id",
            )
            contract_rows = self._fetch_rows_if_table_exists(
                connection,
                "contracts",
                "SELECT * FROM contracts ORDER BY contract_id",
            )
            supplier_rows = self._fetch_rows_if_table_exists(
                connection,
                "suppliers",
                "SELECT * FROM suppliers ORDER BY supplier_id",
            )
            tolerance_rule_rows = self._fetch_rows_if_table_exists(
                connection,
                "tolerance_rules",
                "SELECT * FROM tolerance_rules ORDER BY rule_id",
            )
            user_rows = self._fetch_rows_if_table_exists(
                connection,
                "users",
                "SELECT * FROM users ORDER BY user_id",
            )
            approval_rows = self._fetch_rows_if_table_exists(
                connection,
                "approvals",
                "SELECT * FROM approvals ORDER BY approval_id",
            )
            routing_recommendation_rows = self._fetch_rows_if_table_exists(
                connection,
                "routing_recommendations",
                "SELECT * FROM routing_recommendations ORDER BY recommendation_id",
            )
            routing_candidate_rows = self._fetch_rows_if_table_exists(
                connection,
                "routing_recommendation_candidates",
                "SELECT * FROM routing_recommendation_candidates ORDER BY recommendation_id, candidate_rank, candidate_id",
            )
            routing_decision_rows = self._fetch_rows_if_table_exists(
                connection,
                "routing_recommendation_decisions",
                "SELECT * FROM routing_recommendation_decisions ORDER BY recommendation_id, sequence_no",
            )
            execution_document_rows = self._fetch_rows_if_table_exists(
                connection,
                "execution_documents",
                "SELECT * FROM execution_documents ORDER BY execution_document_id",
            )
            execution_document_order_rows = self._fetch_rows_if_table_exists(
                connection,
                "execution_document_orders",
                "SELECT * FROM execution_document_orders ORDER BY execution_document_id, sequence_no, order_id",
            )
            history_rows = self._fetch_rows_if_table_exists(
                connection,
                "approval_history",
                "SELECT * FROM approval_history ORDER BY approval_id, sequence_no",
            )
            audit_rows = self._fetch_rows_if_table_exists(
                connection,
                "audit_events",
                "SELECT * FROM audit_events ORDER BY event_id",
            )
        finally:
            connection.close()

        if (
            not metadata_rows
            and not entry_rows
            and not order_rows
            and not file_rows
            and not job_rows
            and not loading_rate_rows
            and not invoice_rows
            and not contract_rows
            and not supplier_rows
            and not tolerance_rule_rows
            and not user_rows
            and not approval_rows
            and not routing_recommendation_rows
            and not audit_rows
        ):
            return None

        metadata = {row["key"]: json.loads(row["value"]) for row in metadata_rows}
        state: dict[str, Any] = {
            "id_counter": metadata.get("id_counter", 1),
            "upload_index": {
                tuple(key.split("|")): tuple(value)
                for key, value in metadata.get("upload_index", {}).items()
            },
            "loading_rates_by_job": metadata.get("loading_rates_by_job", {}),
            "invoices_by_job": metadata.get("invoices_by_job", {}),
            "execution_documents_by_order": metadata.get("execution_documents_by_order", {}),
        }
        for collection in _ALL_COLLECTIONS:
            state[collection] = {}

        for row in entry_rows:
            collection = row["collection"]
            if collection not in _LEGACY_COLLECTION_TYPES:
                continue
            cls = _LEGACY_COLLECTION_TYPES[collection]
            state[collection][row["entity_id"]] = _deserialize_dataclass(
                json.loads(row["payload"]),
                cls,
            )

        if order_rows:
            for row in order_rows:
                state["orders"][row["order_id"]] = self._row_to_order(row)
        else:
            self._load_legacy_collection(state, entry_rows, "orders", Order)

        if file_rows:
            for row in file_rows:
                state["files"][row["file_id"]] = self._row_to_file(row)
        else:
            self._load_legacy_collection(state, entry_rows, "files", FileRecord)

        if job_rows:
            for row in job_rows:
                state["jobs"][row["job_id"]] = self._row_to_job(row)
        else:
            self._load_legacy_collection(state, entry_rows, "jobs", AsyncJob)

        if loading_rate_rows:
            history_by_record: dict[str, list[sqlite3.Row]] = {}
            for row in loading_rate_history_rows:
                history_by_record.setdefault(row["record_id"], []).append(row)
            for row in loading_rate_rows:
                state["loading_rates"][row["record_id"]] = self._row_to_loading_rate(
                    row,
                    history_by_record.get(row["record_id"], []),
                )
        else:
            self._load_legacy_collection(state, entry_rows, "loading_rates", LoadingRateRecord)

        if invoice_rows:
            for row in invoice_rows:
                state["invoices"][row["invoice_id"]] = self._row_to_invoice(row)
        else:
            self._load_legacy_collection(state, entry_rows, "invoices", Invoice)

        if contract_rows:
            for row in contract_rows:
                state["contracts"][row["contract_id"]] = self._row_to_contract(row)
        else:
            self._load_legacy_collection(state, entry_rows, "contracts", ContractReference)

        if supplier_rows:
            for row in supplier_rows:
                state["suppliers"][row["supplier_id"]] = self._row_to_supplier(row)
        else:
            self._load_legacy_collection(state, entry_rows, "suppliers", SupplierReference)

        if tolerance_rule_rows:
            for row in tolerance_rule_rows:
                state["tolerance_rules"][row["rule_id"]] = self._row_to_tolerance_rule(row)
        else:
            self._load_legacy_collection(state, entry_rows, "tolerance_rules", ToleranceRule)

        if user_rows:
            for row in user_rows:
                state["users"][row["user_id"]] = self._row_to_user(row)
        else:
            self._load_legacy_collection(state, entry_rows, "users", UserContext)

        if approval_rows:
            history_by_approval: dict[str, list[sqlite3.Row]] = {}
            for row in history_rows:
                history_by_approval.setdefault(row["approval_id"], []).append(row)
            for row in approval_rows:
                state["approvals"][row["approval_id"]] = self._row_to_approval(
                    row,
                    history_by_approval.get(row["approval_id"], []),
                )
        else:
            self._load_legacy_collection(state, entry_rows, "approvals", Approval)

        if routing_recommendation_rows:
            candidates_by_recommendation: dict[str, list[sqlite3.Row]] = {}
            for row in routing_candidate_rows:
                candidates_by_recommendation.setdefault(row["recommendation_id"], []).append(row)
            decisions_by_recommendation: dict[str, list[sqlite3.Row]] = {}
            for row in routing_decision_rows:
                decisions_by_recommendation.setdefault(row["recommendation_id"], []).append(row)
            for row in routing_recommendation_rows:
                state["routing_recommendations"][row["recommendation_id"]] = self._row_to_routing_recommendation(
                    row,
                    candidates_by_recommendation.get(row["recommendation_id"], []),
                    decisions_by_recommendation.get(row["recommendation_id"], []),
                )

        if execution_document_rows:
            links_by_document: dict[str, list[sqlite3.Row]] = {}
            for row in execution_document_order_rows:
                links_by_document.setdefault(row["execution_document_id"], []).append(row)
            for row in execution_document_rows:
                state["execution_documents"][row["execution_document_id"]] = self._row_to_execution_document(
                    row,
                    links_by_document.get(row["execution_document_id"], []),
                )

        if audit_rows:
            state["audit_log"] = [self._row_to_audit_event(row) for row in audit_rows]
        else:
            legacy_audit: dict[str, AuditEvent] = {}
            self._load_legacy_collection_into(legacy_audit, entry_rows, "audit_log", AuditEvent)
            state["audit_log"] = list(legacy_audit.values())

        self._legacy_entries_pending_clear = bool(entry_rows)
        self._last_saved_signatures = self._state_signatures(state)
        return state

    def verify_health(self) -> dict[str, Any]:
        issues: list[str] = []
        findings: list[dict[str, Any]] = []
        recommendations: list[str] = []

        def add_finding(
            *,
            code: str,
            severity: str,
            message: str,
            remediation: str,
        ) -> None:
            findings.append(
                {
                    "code": code,
                    "severity": severity,
                    "message": message,
                    "remediation": remediation,
                }
            )
            issues.append(message)
            if remediation not in recommendations:
                recommendations.append(remediation)

        connection = self._connect()
        try:
            existing_tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            required_tables = {
                "metadata",
                "state_entries",
                "orders",
                "files",
                "jobs",
                "loading_rates",
                "loading_rate_history",
                "invoices",
                "approvals",
                "approval_history",
                "audit_events",
                "contracts",
                "suppliers",
                "tolerance_rules",
                "users",
                "routing_recommendations",
                "routing_recommendation_candidates",
                "routing_recommendation_decisions",
                "execution_documents",
                "execution_document_orders",
            }
            missing_tables = sorted(required_tables - existing_tables)
            if missing_tables:
                add_finding(
                    code="MISSING_TABLES",
                    severity="error",
                    message=f"missing required tables: {', '.join(missing_tables)}",
                    remediation="Run the latest schema migrations and restore any missing normalized tables before using this database.",
                )

            metadata_rows = self._fetch_rows_if_table_exists(
                connection,
                "metadata",
                "SELECT key, value FROM metadata",
            )
            metadata = self._load_health_metadata(metadata_rows, add_finding)
            schema_version = metadata.get("schema_version")
            if schema_version != CURRENT_SCHEMA_VERSION:
                add_finding(
                    code="SCHEMA_VERSION_MISMATCH",
                    severity="error",
                    message=f"schema_version expected {CURRENT_SCHEMA_VERSION} but found {schema_version}",
                    remediation="Open the database with the current backend so migrations can complete, or restore a database created by the same schema version.",
                )

            integrity_rows = connection.execute("PRAGMA integrity_check").fetchall()
            integrity_messages = [row[0] for row in integrity_rows]
            if integrity_messages != ["ok"]:
                add_finding(
                    code="SQLITE_INTEGRITY_CHECK_FAILED",
                    severity="error",
                    message=f"integrity_check failed: {', '.join(integrity_messages)}",
                    remediation="Restore from a known-good backup or rebuild the database after investigating low-level SQLite corruption.",
                )

            fk_rows = connection.execute("PRAGMA foreign_key_check").fetchall()
            for row in fk_rows:
                add_finding(
                    code="FOREIGN_KEY_VIOLATION",
                    severity="error",
                    message=f"foreign key violation in table {row[0]} rowid {row[1]} references {row[2]}",
                    remediation="Repair or remove orphaned child records, then rerun the health check to confirm referential integrity.",
                )

            files = {
                row["file_id"]: row
                for row in self._fetch_rows_if_table_exists(
                    connection, "files", "SELECT * FROM files"
                )
            }
            jobs = {
                row["job_id"]: row
                for row in self._fetch_rows_if_table_exists(
                    connection, "jobs", "SELECT * FROM jobs"
                )
            }
            loading_rates = {
                row["record_id"]: row
                for row in self._fetch_rows_if_table_exists(
                    connection, "loading_rates", "SELECT * FROM loading_rates"
                )
            }
            invoices = {
                row["invoice_id"]: row
                for row in self._fetch_rows_if_table_exists(
                    connection, "invoices", "SELECT * FROM invoices"
                )
            }
            orders = {
                row["order_id"]: row
                for row in self._fetch_rows_if_table_exists(
                    connection, "orders", "SELECT * FROM orders"
                )
            }
            approvals = {
                row["approval_id"]: row
                for row in self._fetch_rows_if_table_exists(
                    connection, "approvals", "SELECT * FROM approvals"
                )
            }
            users = {
                row["user_id"]: row
                for row in self._fetch_rows_if_table_exists(
                    connection, "users", "SELECT * FROM users"
                )
            }
            parsed_approval_json = self._check_json_columns(
                "approvals",
                "approval_id",
                approvals,
                ("route_candidate_approvers", "current_step_candidate_approvers"),
                add_finding,
            )
            self._check_json_columns(
                "invoices",
                "invoice_id",
                invoices,
                ("parsed_payload_json", "match_json", "tolerance_json"),
                add_finding,
            )
            self._check_json_columns(
                "users",
                "user_id",
                users,
                (
                    "allowed_plants_json",
                    "allowed_suppliers_json",
                    "allowed_bu_json",
                    "approval_groups_json",
                ),
                add_finding,
            )
            self._check_json_columns(
                "loading_rates",
                "record_id",
                loading_rates,
                ("visual_evidence_json",),
                add_finding,
            )

            self._check_upload_index(metadata.get("upload_index", {}), files, jobs, add_finding)
            self._check_job_index(
                "loading_rates_by_job",
                metadata.get("loading_rates_by_job", {}),
                jobs,
                loading_rates,
                "job_id",
                add_finding,
            )
            self._check_job_index(
                "invoices_by_job",
                metadata.get("invoices_by_job", {}),
                jobs,
                invoices,
                "job_id",
                add_finding,
            )
            self._check_file_job_binding_invariants(files, jobs, loading_rates, invoices, add_finding)
            self._check_order_status_invariants(orders, loading_rates, invoices, add_finding)
            self._check_approval_invariants(
                approvals,
                invoices,
                parsed_approval_json,
                add_finding,
            )
            self._check_invoice_approval_linkage(invoices, approvals, add_finding)

            routing_recommendations = {
                row["recommendation_id"]: row
                for row in self._fetch_rows_if_table_exists(
                    connection,
                    "routing_recommendations",
                    "SELECT * FROM routing_recommendations",
                )
            }
            routing_candidates = self._fetch_rows_if_table_exists(
                connection,
                "routing_recommendation_candidates",
                "SELECT * FROM routing_recommendation_candidates",
            )
            routing_decisions = self._fetch_rows_if_table_exists(
                connection,
                "routing_recommendation_decisions",
                "SELECT * FROM routing_recommendation_decisions",
            )
            candidate_ids_by_recommendation: dict[str, set[str]] = {}
            for row in routing_candidates:
                candidate_ids_by_recommendation.setdefault(row["recommendation_id"], set()).add(row["candidate_id"])
                self._parse_health_json(
                    raw_value=row["payload_json"],
                    label=f"routing_recommendation_candidates.payload_json for candidate {row['candidate_id']}",
                    code="PERSISTED_JSON_MALFORMED",
                    remediation="Repair malformed routing candidate payload JSON or restore the affected recommendation rows from backup.",
                    add_finding=add_finding,
                )

            for recommendation_id, row in routing_recommendations.items():
                order_ids = self._parse_health_json(
                    raw_value=row["order_ids_json"],
                    label=f"routing_recommendations.order_ids_json for recommendation {recommendation_id}",
                    code="PERSISTED_JSON_MALFORMED",
                    remediation="Repair malformed routing recommendation JSON or restore the affected recommendation row from backup.",
                    add_finding=add_finding,
                ) or []
                self._parse_health_json(
                    raw_value=row["objective_priority_json"],
                    label=f"routing_recommendations.objective_priority_json for recommendation {recommendation_id}",
                    code="PERSISTED_JSON_MALFORMED",
                    remediation="Repair malformed routing recommendation JSON or restore the affected recommendation row from backup.",
                    add_finding=add_finding,
                )
                self._parse_health_json(
                    raw_value=row["dynamic_snapshot_json"],
                    label=f"routing_recommendations.dynamic_snapshot_json for recommendation {recommendation_id}",
                    code="PERSISTED_JSON_MALFORMED",
                    remediation="Repair malformed routing recommendation JSON or restore the affected recommendation row from backup.",
                    add_finding=add_finding,
                )
                self._parse_health_json(
                    raw_value=row["baseline_summary_json"],
                    label=f"routing_recommendations.baseline_summary_json for recommendation {recommendation_id}",
                    code="PERSISTED_JSON_MALFORMED",
                    remediation="Repair malformed routing recommendation JSON or restore the affected recommendation row from backup.",
                    add_finding=add_finding,
                )
                for order_id in order_ids:
                    if order_id not in orders:
                        add_finding(
                            code="ROUTING_ORDER_SNAPSHOT_DRIFT",
                            severity="warning",
                            message=f"routing recommendation {recommendation_id} references missing order {order_id}",
                            remediation="Rebuild or retire routing recommendations whose source orders are no longer present.",
                        )
                selected_candidate_id = row["selected_candidate_id"]
                if selected_candidate_id and selected_candidate_id not in candidate_ids_by_recommendation.get(recommendation_id, set()):
                    add_finding(
                        code="ROUTING_SELECTED_CANDIDATE_MISSING",
                        severity="error",
                        message=f"routing recommendation {recommendation_id} selected_candidate_id {selected_candidate_id} is missing",
                        remediation="Repair the selected candidate reference or rebuild the recommendation candidates for this batch.",
                    )

            for row in routing_decisions:
                raw_override = row["override_payload_json"]
                if raw_override:
                    self._parse_health_json(
                        raw_value=raw_override,
                        label=f"routing_recommendation_decisions.override_payload_json for recommendation {row['recommendation_id']} sequence {row['sequence_no']}",
                        code="PERSISTED_JSON_MALFORMED",
                        remediation="Repair malformed routing decision override JSON or restore the affected decision row from backup.",
                        add_finding=add_finding,
                    )
                selected_candidate_id = row["selected_candidate_id"]
                if selected_candidate_id and selected_candidate_id not in candidate_ids_by_recommendation.get(row["recommendation_id"], set()):
                    add_finding(
                        code="ROUTING_DECISION_CANDIDATE_MISSING",
                        severity="error",
                        message=f"routing decision for recommendation {row['recommendation_id']} references missing candidate {selected_candidate_id}",
                        remediation="Repair the decision's selected candidate reference or rebuild the recommendation candidate set.",
                    )

            execution_documents = {
                row["execution_document_id"]: row
                for row in self._fetch_rows_if_table_exists(
                    connection,
                    "execution_documents",
                    "SELECT * FROM execution_documents",
                )
            }
            execution_document_orders = self._fetch_rows_if_table_exists(
                connection,
                "execution_document_orders",
                "SELECT * FROM execution_document_orders",
            )
            for row in execution_documents.values():
                self._parse_health_json(
                    raw_value=row["payload_json"],
                    label=f"execution_documents.payload_json for document {row['execution_document_id']}",
                    code="PERSISTED_JSON_MALFORMED",
                    remediation="Repair malformed execution document payload JSON or restore the affected execution document rows from backup.",
                    add_finding=add_finding,
                )
                recommendation_row = routing_recommendations.get(row["recommendation_id"])
                if recommendation_row is None:
                    add_finding(
                        code="EXECUTION_RECOMMENDATION_MISSING",
                        severity="error",
                        message=f"execution document {row['execution_document_id']} references missing recommendation {row['recommendation_id']}",
                        remediation="Repair or rebuild execution documents whose source recommendations are missing.",
                    )
                elif row["candidate_id"] not in candidate_ids_by_recommendation.get(row["recommendation_id"], set()):
                    add_finding(
                        code="EXECUTION_CANDIDATE_MISSING",
                        severity="error",
                        message=f"execution document {row['execution_document_id']} references missing candidate {row['candidate_id']}",
                        remediation="Repair or rebuild execution documents whose source candidate is missing.",
                    )
            for row in execution_document_orders:
                if row["order_id"] not in orders:
                    add_finding(
                        code="EXECUTION_ORDER_LINK_MISSING",
                        severity="error",
                        message=f"execution document {row['execution_document_id']} references missing order {row['order_id']}",
                        remediation="Repair or rebuild execution document order links that reference deleted source orders.",
                    )
        finally:
            connection.close()

        return {
            "ok": not issues,
            "issues": issues,
            "findings": findings,
            "recommendations": recommendations,
            "schema_version": schema_version if "schema_version" in locals() else None,
            "summary": {
                "error_count": sum(1 for finding in findings if finding["severity"] == "error"),
                "warning_count": sum(1 for finding in findings if finding["severity"] == "warning"),
                "check_count": 9,
            },
        }

    def _load_health_metadata(
        self,
        metadata_rows: list[sqlite3.Row],
        add_finding,
    ) -> dict[str, Any]:
        metadata: dict[str, Any] = {}
        for row in metadata_rows:
            parsed = self._parse_health_json(
                raw_value=row["value"],
                label=f"metadata.{row['key']}",
                code="METADATA_JSON_MALFORMED",
                remediation="Repair malformed metadata JSON values or restore the metadata rows from a known-good backup before continuing.",
                add_finding=add_finding,
            )
            if parsed is not None:
                metadata[row["key"]] = parsed
        return metadata

    def _check_json_columns(
        self,
        table_name: str,
        row_id_field: str,
        rows: dict[str, sqlite3.Row],
        columns: tuple[str, ...],
        add_finding,
    ) -> dict[tuple[str, str], Any]:
        parsed_values: dict[tuple[str, str], Any] = {}
        for row_id, row in rows.items():
            for column in columns:
                raw_value = row[column]
                if raw_value is None:
                    continue
                parsed = self._parse_health_json(
                    raw_value=raw_value,
                    label=f"{table_name}.{column} for {row_id_field} {row_id}",
                    code="PERSISTED_JSON_MALFORMED",
                    remediation="Repair malformed persisted JSON columns or restore the affected rows from a known-good backup before continuing.",
                    add_finding=add_finding,
                )
                if parsed is not None:
                    parsed_values[(row_id, column)] = parsed
        return parsed_values

    def _parse_health_json(
        self,
        *,
        raw_value: str,
        label: str,
        code: str,
        remediation: str,
        add_finding,
    ) -> Any | None:
        try:
            return json.loads(raw_value)
        except json.JSONDecodeError as exc:
            add_finding(
                code=code,
                severity="error",
                message=f"{label} contains malformed JSON: {exc.msg}",
                remediation=remediation,
            )
            return None

    def _check_upload_index(
        self,
        upload_index: dict[str, list[str] | tuple[str, str]],
        files: dict[str, sqlite3.Row],
        jobs: dict[str, sqlite3.Row],
        add_finding,
    ) -> None:
        for key, pair in upload_index.items():
            parts = key.split("|")
            if len(parts) != 5:
                add_finding(
                    code="UPLOAD_INDEX_KEY_MALFORMED",
                    severity="error",
                    message=f"upload_index key malformed: {key}",
                    remediation="Rebuild upload_index metadata from persisted files/jobs or restore metadata from a valid backup.",
                )
                continue
            kind, owner_entity_id, filename, provider, callback_key = parts
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                add_finding(
                    code="UPLOAD_INDEX_VALUE_MALFORMED",
                    severity="error",
                    message=f"upload_index value malformed for key {key}",
                    remediation="Rebuild upload_index metadata from persisted files/jobs or restore metadata from a valid backup.",
                )
                continue
            file_id, job_id = pair
            file_row = files.get(file_id)
            job_row = jobs.get(job_id)
            if file_row is None or job_row is None:
                add_finding(
                    code="UPLOAD_INDEX_MISSING_TARGET",
                    severity="error",
                    message=f"upload_index points to missing file/job for key {key}",
                    remediation="Rebuild upload_index metadata so each key points at a persisted file/job pair.",
                )
                continue
            if file_row["kind"] != kind:
                add_finding(
                    code="UPLOAD_INDEX_KIND_MISMATCH",
                    severity="error",
                    message=f"upload_index kind mismatch for key {key}",
                    remediation="Resync upload_index entries with the persisted file row for the same key.",
                )
            if file_row["owner_entity_id"] != owner_entity_id:
                add_finding(
                    code="UPLOAD_INDEX_OWNER_MISMATCH",
                    severity="error",
                    message=f"upload_index owner mismatch for key {key}",
                    remediation="Resync upload_index entries with persisted file ownership data.",
                )
            if file_row["filename"] != filename:
                add_finding(
                    code="UPLOAD_INDEX_FILENAME_MISMATCH",
                    severity="error",
                    message=f"upload_index filename mismatch for key {key}",
                    remediation="Resync upload_index entries with persisted file metadata.",
                )
            if job_row["provider"] != provider or job_row["callback_key"] != callback_key:
                add_finding(
                    code="UPLOAD_INDEX_JOB_METADATA_MISMATCH",
                    severity="error",
                    message=f"upload_index job metadata mismatch for key {key}",
                    remediation="Resync upload_index entries with the persisted job callback/provider metadata.",
                )
            if job_row["file_id"] != file_id:
                add_finding(
                    code="UPLOAD_INDEX_JOB_FILE_LINK_MISMATCH",
                    severity="error",
                    message=f"upload_index job/file linkage mismatch for key {key}",
                    remediation="Repair the job-to-file linkage or rebuild upload_index metadata from persisted rows.",
                )

    def _check_job_index(
        self,
        index_name: str,
        index_map: dict[str, str],
        jobs: dict[str, sqlite3.Row],
        records: dict[str, sqlite3.Row],
        record_job_field: str,
        add_finding,
    ) -> None:
        for job_id, record_id in index_map.items():
            job_row = jobs.get(job_id)
            record_row = records.get(record_id)
            if job_row is None or record_row is None:
                add_finding(
                    code="JOB_INDEX_MISSING_TARGET",
                    severity="error",
                    message=f"{index_name} points to missing job/record for job {job_id}",
                    remediation=f"Rebuild {index_name} metadata from persisted rows so each job maps to an existing record.",
                )
                continue
            if record_row[record_job_field] != job_id:
                add_finding(
                    code="JOB_INDEX_LINKAGE_MISMATCH",
                    severity="error",
                    message=f"{index_name} linkage mismatch for job {job_id}",
                    remediation=f"Repair {index_name} metadata or the underlying record linkage so the mapped record references the expected job.",
                )

        for record_id, record_row in records.items():
            job_id = record_row[record_job_field]
            mapped_record_id = index_map.get(job_id)
            if mapped_record_id is None:
                add_finding(
                    code="JOB_INDEX_MISSING_ENTRY",
                    severity="error",
                    message=f"{index_name} is missing an entry for job {job_id} and record {record_id}",
                    remediation=f"Rebuild {index_name} metadata so every persisted record is reachable from its job id.",
                )
            elif mapped_record_id != record_id:
                add_finding(
                    code="JOB_INDEX_LINKAGE_MISMATCH",
                    severity="error",
                    message=f"{index_name} points job {job_id} at record {mapped_record_id} instead of persisted record {record_id}",
                    remediation=f"Repair {index_name} metadata or the underlying record linkage so each job maps to the correct persisted record.",
                )

    def _check_file_job_binding_invariants(
        self,
        files: dict[str, sqlite3.Row],
        jobs: dict[str, sqlite3.Row],
        loading_rates: dict[str, sqlite3.Row],
        invoices: dict[str, sqlite3.Row],
        add_finding,
    ) -> None:
        for record_id, loading_rate_row in loading_rates.items():
            file_row = files.get(loading_rate_row["file_id"])
            job_row = jobs.get(loading_rate_row["job_id"])
            if file_row is not None:
                if file_row["kind"] != "loading_rate":
                    add_finding(
                        code="LOADING_RATE_FILE_KIND_MISMATCH",
                        severity="warning",
                        message=f"loading rate {record_id} references file {file_row['file_id']} with kind {file_row['kind']}",
                        remediation="Repair loading-rate file references so they point to loading_rate-kind files only.",
                    )
                if file_row["owner_entity_id"] != loading_rate_row["order_id"]:
                    add_finding(
                        code="LOADING_RATE_FILE_OWNER_MISMATCH",
                        severity="warning",
                        message=f"loading rate {record_id} references file {file_row['file_id']} owned by {file_row['owner_entity_id']} instead of order {loading_rate_row['order_id']}",
                        remediation="Repair loading-rate file ownership so the linked file belongs to the same order as the loading-rate record.",
                    )
            if job_row is not None and job_row["file_id"] != loading_rate_row["file_id"]:
                add_finding(
                    code="LOADING_RATE_JOB_FILE_LINK_MISMATCH",
                    severity="warning",
                    message=f"loading rate {record_id} references job {job_row['job_id']} linked to file {job_row['file_id']} instead of {loading_rate_row['file_id']}",
                    remediation="Repair loading-rate job/file linkage so the linked job and file refer to the same persisted upload.",
                )

        for invoice_id, invoice_row in invoices.items():
            file_row = files.get(invoice_row["file_id"])
            job_row = jobs.get(invoice_row["job_id"])
            if file_row is not None:
                if file_row["kind"] != "invoice":
                    add_finding(
                        code="INVOICE_FILE_KIND_MISMATCH",
                        severity="warning",
                        message=f"invoice {invoice_id} references file {file_row['file_id']} with kind {file_row['kind']}",
                        remediation="Repair invoice file references so they point to invoice-kind files only.",
                    )
                if file_row["owner_entity_id"] != invoice_row["order_id"]:
                    add_finding(
                        code="INVOICE_FILE_OWNER_MISMATCH",
                        severity="warning",
                        message=f"invoice {invoice_id} references file {file_row['file_id']} owned by {file_row['owner_entity_id']} instead of order {invoice_row['order_id']}",
                        remediation="Repair invoice file ownership so the linked file belongs to the same order as the invoice record.",
                    )
            if job_row is not None and job_row["file_id"] != invoice_row["file_id"]:
                add_finding(
                    code="INVOICE_JOB_FILE_LINK_MISMATCH",
                    severity="warning",
                    message=f"invoice {invoice_id} references job {job_row['job_id']} linked to file {job_row['file_id']} instead of {invoice_row['file_id']}",
                    remediation="Repair invoice job/file linkage so the linked job and file refer to the same persisted upload.",
                )

    def _check_order_status_invariants(
        self,
        orders: dict[str, sqlite3.Row],
        loading_rates: dict[str, sqlite3.Row],
        invoices: dict[str, sqlite3.Row],
        add_finding,
    ) -> None:
        confirmed_by_order = {
            row["order_id"]
            for row in loading_rates.values()
            if row["status"] == "confirmed"
        }
        approval_ready_invoice_orders = {
            row["order_id"]
            for row in invoices.values()
            if row["status"] == "submitted_for_approval"
        }
        for order_id, order_row in orders.items():
            status = order_row["status"]
            if order_id in confirmed_by_order and status == "created":
                add_finding(
                    code="ORDER_STATUS_INVARIANT",
                    severity="warning",
                    message=f"order {order_id} has confirmed loading-rate data but remains in created status",
                    remediation="Recompute order status from persisted workflow records or restore the order row from a consistent backup.",
                )
            if order_id in approval_ready_invoice_orders and status not in {"invoice_matched", "approval_ready"}:
                add_finding(
                    code="ORDER_APPROVAL_STATUS_DRIFT",
                    severity="warning",
                    message=f"order {order_id} has an approval-submitted invoice but order status is {status}",
                    remediation="Recompute order status from invoice/approval records so it reflects downstream workflow progress.",
                )

    def _check_approval_invariants(
        self,
        approvals: dict[str, sqlite3.Row],
        invoices: dict[str, sqlite3.Row],
        parsed_approval_json: dict[tuple[str, str], Any],
        add_finding,
    ) -> None:
        for approval_id, approval_row in approvals.items():
            invoice_row = invoices.get(approval_row["invoice_id"])
            if invoice_row is None:
                continue
            if approval_row["status"] == "routed" and invoice_row["status"] != "submitted_for_approval":
                add_finding(
                    code="APPROVAL_INVOICE_STATUS_DRIFT",
                    severity="warning",
                    message=f"approval {approval_id} is routed but invoice {approval_row['invoice_id']} is in {invoice_row['status']} status",
                    remediation="Resync invoice/approval workflow state so routed approvals only reference approval-submitted invoices.",
                )
            candidate_approvers = parsed_approval_json.get((approval_id, "route_candidate_approvers"))
            if not isinstance(candidate_approvers, list):
                continue
            current_owner = approval_row["current_owner"]
            if current_owner is not None and current_owner not in candidate_approvers:
                add_finding(
                    code="APPROVAL_OWNER_OUT_OF_ROUTE",
                    severity="warning",
                    message=f"approval {approval_id} current owner {current_owner} is outside the resolved approval route",
                    remediation="Repair approval owner/current-step assignment so it matches one of the persisted route candidates.",
                )
            current_step_owner = approval_row["current_step_owner_id"]
            if current_step_owner is not None and current_step_owner not in candidate_approvers:
                add_finding(
                    code="APPROVAL_STEP_OWNER_OUT_OF_ROUTE",
                    severity="warning",
                    message=f"approval {approval_id} current step owner {current_step_owner} is outside the resolved approval route",
                    remediation="Repair approval current_step ownership so it matches one of the persisted route candidates.",
                )

    def _check_invoice_approval_linkage(
        self,
        invoices: dict[str, sqlite3.Row],
        approvals: dict[str, sqlite3.Row],
        add_finding,
    ) -> None:
        approvals_by_invoice = {
            approval_row["invoice_id"]
            for approval_row in approvals.values()
        }
        for invoice_id, invoice_row in invoices.items():
            if invoice_row["status"] == "submitted_for_approval" and invoice_id not in approvals_by_invoice:
                add_finding(
                    code="INVOICE_MISSING_APPROVAL",
                    severity="error",
                    message=f"invoice {invoice_id} is submitted_for_approval but has no persisted approval record",
                    remediation="Recreate or restore the missing approval row so submitted invoices always have matching approval records.",
                )

    def save_state(self, state: dict[str, Any]) -> None:
        metadata = self._build_metadata(state)
        signatures = self._state_signatures(state, metadata)
        dirty_collections = {
            name
            for name, signature in signatures.items()
            if self._last_saved_signatures is None
            or self._last_saved_signatures.get(name) != signature
        }
        should_clear_legacy_entries = self._legacy_entries_pending_clear
        if not dirty_collections and not should_clear_legacy_entries:
            return

        connection = self._connect()
        try:
            if should_clear_legacy_entries:
                connection.execute("DELETE FROM state_entries")

            if "metadata" in dirty_collections:
                self._upsert_simple_rows(
                    connection,
                    "metadata",
                    ("key", "value"),
                    [
                        (key, json.dumps(_serialize_value(value), sort_keys=True))
                        for key, value in metadata.items()
                    ],
                )
                self._prune_table(connection, "metadata", "key", metadata.keys())

            if "orders" in dirty_collections:
                order_rows = [self._order_row(order) for order in state["orders"].values()]
                self._upsert_simple_rows(
                    connection,
                    "orders",
                    (
                        "order_id", "trip_no", "plant_id", "business_unit", "route_id", "supplier_id",
                        "requested_currency", "planned_quantity", "status", "audit_version",
                        "snapshot_contract_id", "snapshot_contract_version", "snapshot_contract_effective_date",
                        "snapshot_supplier_id", "snapshot_supplier_version", "snapshot_supplier_effective_date",
                        "snapshot_currency_basis", "snapshot_rate_basis", "snapshot_route_id",
                        "snapshot_plant_id", "snapshot_business_unit",
                    ),
                    order_rows,
                )
                self._prune_table(connection, "orders", "order_id", state["orders"].keys())

            if "files" in dirty_collections:
                file_rows = [self._file_row(file_record) for file_record in state["files"].values()]
                self._upsert_simple_rows(
                    connection,
                    "files",
                    ("file_id", "kind", "owner_entity_id", "filename", "storage_key", "status", "idempotency_key"),
                    file_rows,
                )
                self._prune_table(connection, "files", "file_id", state["files"].keys())

            if "jobs" in dirty_collections:
                job_rows = [self._job_row(job) for job in state["jobs"].values()]
                self._upsert_simple_rows(
                    connection,
                    "jobs",
                    (
                        "job_id", "file_id", "status", "provider", "callback_key", "idempotency_key",
                        "last_result_hash", "attempt_count",
                    ),
                    job_rows,
                )
                self._prune_table(connection, "jobs", "job_id", state["jobs"].keys())

            if "loading_rates" in dirty_collections:
                loading_rate_rows = [
                    self._loading_rate_row(record) for record in state["loading_rates"].values()
                ]
                self._upsert_simple_rows(
                    connection,
                    "loading_rates",
                    (
                        "record_id", "order_id", "file_id", "job_id", "status", "ai_result", "ai_confidence",
                        "visual_evidence_json", "ai_provider", "ai_model_version", "manual_review_reason",
                        "confirmed_result", "confirmed_by", "recognized_at", "confirmed_at", "version",
                    ),
                    loading_rate_rows,
                )
                self._prune_table(connection, "loading_rates", "record_id", state["loading_rates"].keys())

                loading_rate_history_rows: list[tuple[Any, ...]] = []
                for record in state["loading_rates"].values():
                    for sequence_no, entry in enumerate(record.history, start=1):
                        loading_rate_history_rows.append(
                            (
                                record.record_id,
                                sequence_no,
                                entry.action,
                                entry.status.value,
                                entry.actor_id,
                                entry.at.isoformat(),
                                json.dumps(_serialize_value(entry.detail), sort_keys=True),
                            )
                        )
                self._insert_ignore_rows(
                    connection,
                    "loading_rate_history",
                    ("record_id", "sequence_no", "action", "status", "actor_id", "at", "detail_json"),
                    loading_rate_history_rows,
                )

            if "invoices" in dirty_collections:
                invoice_rows = [self._invoice_row(invoice) for invoice in state["invoices"].values()]
                self._upsert_simple_rows(
                    connection,
                    "invoices",
                    (
                        "invoice_id", "order_id", "amount_total", "currency", "file_id", "job_id", "status",
                        "parsed_payload_json", "match_json", "tolerance_json", "version",
                    ),
                    invoice_rows,
                )
                self._prune_table(connection, "invoices", "invoice_id", state["invoices"].keys())

            if "contracts" in dirty_collections:
                contract_rows = [self._contract_row(contract) for contract in state["contracts"].values()]
                self._upsert_simple_rows(
                    connection,
                    "contracts",
                    (
                        "contract_id", "version", "route_id", "supplier_id", "plant_id", "business_unit",
                        "effective_date", "currency_basis", "rate_basis",
                    ),
                    contract_rows,
                )
                self._prune_table(connection, "contracts", "contract_id", state["contracts"].keys())

            if "suppliers" in dirty_collections:
                supplier_rows = [self._supplier_row(supplier) for supplier in state["suppliers"].values()]
                self._upsert_simple_rows(
                    connection,
                    "suppliers",
                    ("supplier_id", "version", "effective_date", "quality_status", "default_currency"),
                    supplier_rows,
                )
                self._prune_table(connection, "suppliers", "supplier_id", state["suppliers"].keys())

            if "tolerance_rules" in dirty_collections:
                tolerance_rule_rows = [
                    self._tolerance_rule_row(rule) for rule in state["tolerance_rules"].values()
                ]
                self._upsert_simple_rows(
                    connection,
                    "tolerance_rules",
                    ("rule_id", "scope", "scope_value", "tolerance_type", "threshold_value", "priority"),
                    tolerance_rule_rows,
                )
                self._prune_table(connection, "tolerance_rules", "rule_id", state["tolerance_rules"].keys())

            if "users" in dirty_collections:
                user_rows = [self._user_row(user) for user in state["users"].values()]
                self._upsert_simple_rows(
                    connection,
                    "users",
                    ("user_id", "role", "allowed_plants_json", "allowed_suppliers_json", "allowed_bu_json", "approval_groups_json"),
                    user_rows,
                )
                self._prune_table(connection, "users", "user_id", state["users"].keys())

            if "routing_recommendations" in dirty_collections:
                recommendation_rows = [
                    self._routing_recommendation_row(recommendation)
                    for recommendation in state["routing_recommendations"].values()
                ]
                self._upsert_simple_rows(
                    connection,
                    "routing_recommendations",
                    (
                        "recommendation_id",
                        "batch_key",
                        "status",
                        "created_at",
                        "created_by",
                        "order_ids_json",
                        "objective_priority_json",
                        "ai_provider",
                        "model_version",
                        "prompt_version",
                        "dynamic_snapshot_json",
                        "baseline_summary_json",
                        "selected_candidate_id",
                        "execution_document_id",
                        "error_message",
                    ),
                    recommendation_rows,
                )
                self._prune_table(
                    connection,
                    "routing_recommendations",
                    "recommendation_id",
                    state["routing_recommendations"].keys(),
                )

                candidate_rows: list[tuple[Any, ...]] = []
                decision_rows: list[tuple[Any, ...]] = []
                for recommendation in state["routing_recommendations"].values():
                    for rank, candidate in enumerate(recommendation.candidates, start=1):
                        candidate_rows.append(
                            self._routing_candidate_row(
                                recommendation.recommendation_id,
                                rank,
                                candidate,
                            )
                        )
                    for sequence_no, decision in enumerate(recommendation.decisions, start=1):
                        decision_rows.append(
                            self._routing_decision_row(
                                recommendation.recommendation_id,
                                sequence_no,
                                decision,
                            )
                        )
                self._replace_child_rows(
                    connection,
                    "routing_recommendation_candidates",
                    "recommendation_id",
                    state["routing_recommendations"].keys(),
                    (
                        "recommendation_id",
                        "candidate_id",
                        "candidate_rank",
                        "status",
                        "on_time_feasible",
                        "projected_unit_cost",
                        "utilization_score",
                        "payload_json",
                    ),
                    candidate_rows,
                )
                self._replace_child_rows(
                    connection,
                    "routing_recommendation_decisions",
                    "recommendation_id",
                    state["routing_recommendations"].keys(),
                    (
                        "recommendation_id",
                        "sequence_no",
                        "action",
                        "actor_id",
                        "at",
                        "selected_candidate_id",
                        "note",
                        "override_payload_json",
                    ),
                    decision_rows,
                )

            if "execution_documents" in dirty_collections:
                execution_document_rows = [
                    self._execution_document_row(document)
                    for document in state["execution_documents"].values()
                ]
                self._upsert_simple_rows(
                    connection,
                    "execution_documents",
                    (
                        "execution_document_id",
                        "status",
                        "recommendation_id",
                        "candidate_id",
                        "created_at",
                        "created_by",
                        "note",
                        "payload_json",
                    ),
                    execution_document_rows,
                )
                self._prune_table(
                    connection,
                    "execution_documents",
                    "execution_document_id",
                    state["execution_documents"].keys(),
                )
                execution_document_order_rows: list[tuple[Any, ...]] = []
                for document in state["execution_documents"].values():
                    for sequence_no, link in enumerate(document.order_links, start=1):
                        execution_document_order_rows.append(
                            self._execution_document_order_row(
                                document.execution_document_id,
                                sequence_no,
                                link,
                            )
                        )
                self._replace_child_rows(
                    connection,
                    "execution_document_orders",
                    "execution_document_id",
                    state["execution_documents"].keys(),
                    (
                        "execution_document_id",
                        "order_id",
                        "recommendation_id",
                        "candidate_id",
                        "sequence_no",
                    ),
                    execution_document_order_rows,
                )

            if "approvals" in dirty_collections:
                approval_rows = [self._approval_row(approval) for approval in state["approvals"].values()]
                self._upsert_simple_rows(
                    connection,
                    "approvals",
                    (
                        "approval_id", "invoice_id", "status", "route_group_key", "route_data_scope_basis",
                        "route_candidate_approvers", "current_step_key", "current_step_group_key",
                        "current_step_owner_id", "current_step_candidate_approvers", "current_step_status",
                        "current_step_entered_at", "current_owner", "version",
                    ),
                    approval_rows,
                )
                self._prune_table(connection, "approvals", "approval_id", state["approvals"].keys())

                history_rows: list[tuple[Any, ...]] = []
                for approval in state["approvals"].values():
                    for sequence_no, entry in enumerate(approval.history, start=1):
                        history_rows.append(
                            (
                                approval.approval_id,
                                sequence_no,
                                entry.action.value,
                                entry.actor_id,
                                entry.at.isoformat(),
                                entry.step_key,
                                entry.status_after.value,
                                entry.from_owner,
                                entry.to_owner,
                                entry.note,
                            )
                        )
                self._insert_ignore_rows(
                    connection,
                    "approval_history",
                    (
                        "approval_id", "sequence_no", "action", "actor_id", "at", "step_key",
                        "status_after", "from_owner", "to_owner", "note",
                    ),
                    history_rows,
                )

            if "audit_log" in dirty_collections:
                audit_rows = [
                    (
                        event.event_id,
                        event.entity_type,
                        event.entity_id,
                        event.action,
                        event.actor_id,
                        json.dumps(_serialize_value(event.detail), sort_keys=True),
                        event.at.isoformat(),
                    )
                    for event in state["audit_log"]
                ]
                self._insert_ignore_rows(
                    connection,
                    "audit_events",
                    ("event_id", "entity_type", "entity_id", "action", "actor_id", "detail_json", "at"),
                    audit_rows,
                )

            connection.commit()
            self._legacy_entries_pending_clear = False
            self._last_saved_signatures = signatures
        finally:
            connection.close()

    def _upsert_simple_rows(
        self,
        connection: sqlite3.Connection,
        table: str,
        columns: tuple[str, ...],
        rows: list[tuple[Any, ...]],
    ) -> None:
        if not rows:
            return
        placeholders = ", ".join(["?"] * len(columns))
        column_sql = ", ".join(columns)
        key_column = columns[0]
        update_columns = columns[1:]
        if update_columns:
            update_sql = ", ".join(
                f"{column} = excluded.{column}"
                for column in update_columns
            )
            sql = (
                f"INSERT INTO {table} ({column_sql}) VALUES ({placeholders}) "
                f"ON CONFLICT({key_column}) DO UPDATE SET {update_sql}"
            )
        else:
            sql = f"INSERT OR IGNORE INTO {table} ({column_sql}) VALUES ({placeholders})"
        connection.executemany(
            sql,
            rows,
        )

    def _insert_ignore_rows(
        self,
        connection: sqlite3.Connection,
        table: str,
        columns: tuple[str, ...],
        rows: list[tuple[Any, ...]],
    ) -> None:
        if not rows:
            return
        placeholders = ", ".join(["?"] * len(columns))
        column_sql = ", ".join(columns)
        connection.executemany(
            f"INSERT OR IGNORE INTO {table} ({column_sql}) VALUES ({placeholders})",
            rows,
        )

    def _prune_table(
        self,
        connection: sqlite3.Connection,
        table: str,
        id_column: str,
        keep_ids: Any,
    ) -> None:
        keep_list = list(keep_ids)
        if not keep_list:
            connection.execute(f"DELETE FROM {table} WHERE 1 = 1")
            return
        placeholders = ", ".join(["?"] * len(keep_list))
        connection.execute(
            f"DELETE FROM {table} WHERE {id_column} NOT IN ({placeholders})",
            keep_list,
        )

    def _replace_child_rows(
        self,
        connection: sqlite3.Connection,
        table: str,
        parent_column: str,
        parent_ids: Any,
        columns: tuple[str, ...],
        rows: list[tuple[Any, ...]],
    ) -> None:
        parent_list = list(parent_ids)
        if parent_list:
            placeholders = ", ".join(["?"] * len(parent_list))
            connection.execute(
                f"DELETE FROM {table} WHERE {parent_column} IN ({placeholders})",
                parent_list,
            )
        else:
            connection.execute(f"DELETE FROM {table} WHERE 1 = 1")
        if not rows:
            return
        placeholders = ", ".join(["?"] * len(columns))
        column_sql = ", ".join(columns)
        connection.executemany(
            f"INSERT INTO {table} ({column_sql}) VALUES ({placeholders})",
            rows,
        )

    def _load_legacy_collection(
        self,
        state: dict[str, Any],
        entry_rows: list[sqlite3.Row],
        collection: str,
        cls: type[Any],
    ) -> None:
        self._load_legacy_collection_into(state[collection], entry_rows, collection, cls)

    def _load_legacy_collection_into(
        self,
        target: dict[str, Any],
        entry_rows: list[sqlite3.Row],
        collection: str,
        cls: type[Any],
    ) -> None:
        for row in entry_rows:
            if row["collection"] != collection:
                continue
            target[row["entity_id"]] = _deserialize_dataclass(json.loads(row["payload"]), cls)

    def _row_to_order(self, row: sqlite3.Row) -> Order:
        snapshot = ContractSupplierSnapshot(
            contract_id=row["snapshot_contract_id"],
            contract_version=row["snapshot_contract_version"],
            contract_effective_date=row["snapshot_contract_effective_date"],
            supplier_id=row["snapshot_supplier_id"],
            supplier_version=row["snapshot_supplier_version"],
            supplier_effective_date=row["snapshot_supplier_effective_date"],
            currency_basis=row["snapshot_currency_basis"],
            rate_basis=row["snapshot_rate_basis"],
            route_id=row["snapshot_route_id"],
            plant_id=row["snapshot_plant_id"],
            business_unit=row["snapshot_business_unit"],
        )
        return Order(
            order_id=row["order_id"],
            trip_no=row["trip_no"],
            plant_id=row["plant_id"],
            business_unit=row["business_unit"],
            route_id=row["route_id"],
            supplier_id=row["supplier_id"],
            requested_currency=row["requested_currency"],
            planned_quantity=row["planned_quantity"],
            status=OrderStatus(row["status"]),
            snapshot=snapshot,
            audit_version=row["audit_version"],
        )

    def _order_row(self, order: Order) -> tuple[Any, ...]:
        snapshot = order.snapshot
        return (
            order.order_id,
            order.trip_no,
            order.plant_id,
            order.business_unit,
            order.route_id,
            order.supplier_id,
            order.requested_currency,
            order.planned_quantity,
            order.status.value,
            order.audit_version,
            snapshot.contract_id,
            snapshot.contract_version,
            snapshot.contract_effective_date,
            snapshot.supplier_id,
            snapshot.supplier_version,
            snapshot.supplier_effective_date,
            snapshot.currency_basis,
            snapshot.rate_basis,
            snapshot.route_id,
            snapshot.plant_id,
            snapshot.business_unit,
        )

    def _row_to_file(self, row: sqlite3.Row) -> FileRecord:
        return FileRecord(
            file_id=row["file_id"],
            kind=FileKind(row["kind"]),
            owner_entity_id=row["owner_entity_id"],
            filename=row["filename"],
            storage_key=row["storage_key"],
            status=FileRecordStatus(row["status"]),
            idempotency_key=row["idempotency_key"],
        )

    def _file_row(self, file_record: FileRecord) -> tuple[Any, ...]:
        return (
            file_record.file_id,
            file_record.kind.value,
            file_record.owner_entity_id,
            file_record.filename,
            file_record.storage_key,
            file_record.status.value,
            file_record.idempotency_key,
        )

    def _row_to_job(self, row: sqlite3.Row) -> AsyncJob:
        return AsyncJob(
            job_id=row["job_id"],
            file_id=row["file_id"],
            status=AsyncJobStatus(row["status"]),
            provider=row["provider"],
            callback_key=row["callback_key"],
            idempotency_key=row["idempotency_key"],
            last_result_hash=row["last_result_hash"],
            attempt_count=row["attempt_count"],
        )

    def _job_row(self, job: AsyncJob) -> tuple[Any, ...]:
        return (
            job.job_id,
            job.file_id,
            job.status.value,
            job.provider,
            job.callback_key,
            job.idempotency_key,
            job.last_result_hash,
            job.attempt_count,
        )

    def _row_to_loading_rate(
        self,
        row: sqlite3.Row,
        history_rows: list[sqlite3.Row],
    ) -> LoadingRateRecord:
        history = [
            LoadingRateHistoryEntry(
                action=hist["action"],
                status=LoadingRateStatus(hist["status"]),
                actor_id=hist["actor_id"],
                at=datetime.fromisoformat(hist["at"]),
                detail=json.loads(hist["detail_json"]),
            )
            for hist in history_rows
        ]
        return LoadingRateRecord(
            record_id=row["record_id"],
            order_id=row["order_id"],
            file_id=row["file_id"],
            job_id=row["job_id"],
            status=LoadingRateStatus(row["status"]),
            ai_result=row["ai_result"],
            ai_confidence=row["ai_confidence"],
            visual_evidence=json.loads(row["visual_evidence_json"]) if row["visual_evidence_json"] else None,
            ai_provider=row["ai_provider"],
            ai_model_version=row["ai_model_version"],
            manual_review_reason=row["manual_review_reason"],
            confirmed_result=row["confirmed_result"],
            confirmed_by=row["confirmed_by"],
            recognized_at=datetime.fromisoformat(row["recognized_at"])
            if row["recognized_at"]
            else None,
            confirmed_at=datetime.fromisoformat(row["confirmed_at"])
            if row["confirmed_at"]
            else None,
            history=history,
            version=row["version"],
        )

    def _loading_rate_row(self, record: LoadingRateRecord) -> tuple[Any, ...]:
        return (
            record.record_id,
            record.order_id,
            record.file_id,
            record.job_id,
            record.status.value,
            record.ai_result,
            record.ai_confidence,
            json.dumps(_serialize_value(record.visual_evidence), sort_keys=True)
            if record.visual_evidence is not None
            else None,
            record.ai_provider,
            record.ai_model_version,
            record.manual_review_reason,
            record.confirmed_result,
            record.confirmed_by,
            record.recognized_at.isoformat() if record.recognized_at else None,
            record.confirmed_at.isoformat() if record.confirmed_at else None,
            record.version,
        )

    def _row_to_invoice(self, row: sqlite3.Row) -> Invoice:
        match = None
        if row["match_json"] is not None:
            match = _deserialize_dataclass(json.loads(row["match_json"]), InvoiceMatch)
        tolerance = None
        if row["tolerance_json"] is not None:
            tolerance = _deserialize_dataclass(json.loads(row["tolerance_json"]), ToleranceDecision)
        parsed_payload = json.loads(row["parsed_payload_json"]) if row["parsed_payload_json"] else None
        return Invoice(
            invoice_id=row["invoice_id"],
            order_id=row["order_id"],
            amount_total=row["amount_total"],
            currency=row["currency"],
            file_id=row["file_id"],
            job_id=row["job_id"],
            status=InvoiceStatus(row["status"]),
            parsed_payload=parsed_payload,
            match=match,
            tolerance_decision=tolerance,
            version=row["version"],
        )

    def _invoice_row(self, invoice: Invoice) -> tuple[Any, ...]:
        return (
            invoice.invoice_id,
            invoice.order_id,
            invoice.amount_total,
            invoice.currency,
            invoice.file_id,
            invoice.job_id,
            invoice.status.value,
            json.dumps(_serialize_value(invoice.parsed_payload), sort_keys=True)
            if invoice.parsed_payload is not None
            else None,
            json.dumps(_serialize_value(invoice.match), sort_keys=True)
            if invoice.match is not None
            else None,
            json.dumps(_serialize_value(invoice.tolerance_decision), sort_keys=True)
            if invoice.tolerance_decision is not None
            else None,
            invoice.version,
        )

    def _row_to_contract(self, row: sqlite3.Row) -> ContractReference:
        return ContractReference(
            contract_id=row["contract_id"],
            version=row["version"],
            route_id=row["route_id"],
            supplier_id=row["supplier_id"],
            plant_id=row["plant_id"],
            business_unit=row["business_unit"],
            effective_date=row["effective_date"],
            currency_basis=row["currency_basis"],
            rate_basis=row["rate_basis"],
        )

    def _contract_row(self, contract: ContractReference) -> tuple[Any, ...]:
        return (
            contract.contract_id,
            contract.version,
            contract.route_id,
            contract.supplier_id,
            contract.plant_id,
            contract.business_unit,
            contract.effective_date,
            contract.currency_basis,
            contract.rate_basis,
        )

    def _row_to_supplier(self, row: sqlite3.Row) -> SupplierReference:
        return SupplierReference(
            supplier_id=row["supplier_id"],
            version=row["version"],
            effective_date=row["effective_date"],
            quality_status=row["quality_status"],
            default_currency=row["default_currency"],
        )

    def _supplier_row(self, supplier: SupplierReference) -> tuple[Any, ...]:
        return (
            supplier.supplier_id,
            supplier.version,
            supplier.effective_date,
            supplier.quality_status,
            supplier.default_currency,
        )

    def _row_to_tolerance_rule(self, row: sqlite3.Row) -> ToleranceRule:
        return ToleranceRule(
            rule_id=row["rule_id"],
            scope=ToleranceScope(row["scope"]),
            scope_value=row["scope_value"],
            tolerance_type=ToleranceType(row["tolerance_type"]),
            threshold_value=row["threshold_value"],
            priority=row["priority"],
        )

    def _tolerance_rule_row(self, rule: ToleranceRule) -> tuple[Any, ...]:
        return (
            rule.rule_id,
            rule.scope.value,
            rule.scope_value,
            rule.tolerance_type.value,
            rule.threshold_value,
            rule.priority,
        )

    def _row_to_user(self, row: sqlite3.Row) -> UserContext:
        return UserContext(
            user_id=row["user_id"],
            role=Role(row["role"]),
            allowed_plants=frozenset(json.loads(row["allowed_plants_json"])),
            allowed_suppliers=frozenset(json.loads(row["allowed_suppliers_json"])),
            allowed_bu=frozenset(json.loads(row["allowed_bu_json"])),
            approval_groups=frozenset(json.loads(row["approval_groups_json"])),
        )

    def _user_row(self, user: UserContext) -> tuple[Any, ...]:
        return (
            user.user_id,
            user.role.value,
            json.dumps(sorted(user.allowed_plants), sort_keys=True),
            json.dumps(sorted(user.allowed_suppliers), sort_keys=True),
            json.dumps(sorted(user.allowed_bu), sort_keys=True),
            json.dumps(sorted(user.approval_groups), sort_keys=True),
        )

    def _row_to_approval(
        self,
        row: sqlite3.Row,
        history_rows: list[sqlite3.Row],
    ) -> Approval:
        route_snapshot = ApprovalRouteSnapshot(
            group_key=row["route_group_key"],
            data_scope_basis=row["route_data_scope_basis"],
            candidate_approvers=tuple(json.loads(row["route_candidate_approvers"])),
        )
        current_step = None
        if row["current_step_key"] is not None:
            current_step = ApprovalStep(
                step_key=row["current_step_key"],
                group_key=row["current_step_group_key"],
                owner_id=row["current_step_owner_id"],
                candidate_approvers=tuple(json.loads(row["current_step_candidate_approvers"])),
                status=ApprovalStatus(row["current_step_status"]),
                entered_at=datetime.fromisoformat(row["current_step_entered_at"]),
            )
        history = [
            ApprovalHistoryEntry(
                action=ApprovalAction(hist["action"]),
                actor_id=hist["actor_id"],
                at=datetime.fromisoformat(hist["at"]),
                step_key=hist["step_key"],
                status_after=ApprovalStatus(hist["status_after"]),
                from_owner=hist["from_owner"],
                to_owner=hist["to_owner"],
                note=hist["note"],
            )
            for hist in history_rows
        ]
        return Approval(
            approval_id=row["approval_id"],
            invoice_id=row["invoice_id"],
            status=ApprovalStatus(row["status"]),
            route_snapshot=route_snapshot,
            history=history,
            current_step=current_step,
            current_owner=row["current_owner"],
            version=row["version"],
        )

    def _approval_row(self, approval: Approval) -> tuple[Any, ...]:
        current_step = approval.current_step
        return (
            approval.approval_id,
            approval.invoice_id,
            approval.status.value,
            approval.route_snapshot.group_key,
            approval.route_snapshot.data_scope_basis,
            json.dumps(list(approval.route_snapshot.candidate_approvers), sort_keys=True),
            current_step.step_key if current_step else None,
            current_step.group_key if current_step else None,
            current_step.owner_id if current_step else None,
            json.dumps(list(current_step.candidate_approvers), sort_keys=True)
            if current_step
            else None,
            current_step.status.value if current_step else None,
            current_step.entered_at.isoformat() if current_step else None,
            approval.current_owner,
            approval.version,
        )

    def _row_to_routing_recommendation(
        self,
        row: sqlite3.Row,
        candidate_rows: list[sqlite3.Row],
        decision_rows: list[sqlite3.Row],
    ) -> RoutingRecommendation:
        recommendation = RoutingRecommendation(
            recommendation_id=row["recommendation_id"],
            batch_key=row["batch_key"],
            status=RoutingRecommendationStatus(row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            created_by=row["created_by"],
            order_ids=tuple(json.loads(row["order_ids_json"])),
            objective_priority=tuple(json.loads(row["objective_priority_json"])),
            ai_provider=row["ai_provider"],
            model_version=row["model_version"],
            prompt_version=row["prompt_version"],
            dynamic_snapshot=_deserialize_dataclass(
                json.loads(row["dynamic_snapshot_json"]),
                RoutingDynamicSnapshot,
            ),
            baseline_summary=json.loads(row["baseline_summary_json"]),
            selected_candidate_id=row["selected_candidate_id"],
            execution_document_id=row["execution_document_id"],
            error_message=row["error_message"],
        )
        recommendation.candidates = [
            _deserialize_dataclass(json.loads(candidate_row["payload_json"]), RoutingCandidate)
            for candidate_row in candidate_rows
        ]
        recommendation.decisions = [
            RoutingDecision(
                action=RoutingDecisionAction(decision_row["action"]),
                actor_id=decision_row["actor_id"],
                at=datetime.fromisoformat(decision_row["at"]),
                selected_candidate_id=decision_row["selected_candidate_id"],
                note=decision_row["note"],
                override_payload=(
                    json.loads(decision_row["override_payload_json"])
                    if decision_row["override_payload_json"]
                    else None
                ),
            )
            for decision_row in decision_rows
        ]
        return recommendation

    def _routing_recommendation_row(self, recommendation: RoutingRecommendation) -> tuple[Any, ...]:
        return (
            recommendation.recommendation_id,
            recommendation.batch_key,
            recommendation.status.value,
            recommendation.created_at.isoformat(),
            recommendation.created_by,
            json.dumps(list(recommendation.order_ids), sort_keys=True),
            json.dumps(list(recommendation.objective_priority), sort_keys=True),
            recommendation.ai_provider,
            recommendation.model_version,
            recommendation.prompt_version,
            json.dumps(_serialize_value(recommendation.dynamic_snapshot), sort_keys=True),
            json.dumps(_serialize_value(recommendation.baseline_summary), sort_keys=True),
            recommendation.selected_candidate_id,
            recommendation.execution_document_id,
            recommendation.error_message,
        )

    def _routing_candidate_row(
        self,
        recommendation_id: str,
        candidate_rank: int,
        candidate: RoutingCandidate,
    ) -> tuple[Any, ...]:
        return (
            recommendation_id,
            candidate.candidate_id,
            candidate_rank,
            candidate.status.value,
            int(candidate.constraint_summary.on_time_feasible),
            candidate.projected_unit_cost,
            candidate.utilization_score,
            json.dumps(_serialize_value(candidate), sort_keys=True),
        )

    def _routing_decision_row(
        self,
        recommendation_id: str,
        sequence_no: int,
        decision: RoutingDecision,
    ) -> tuple[Any, ...]:
        return (
            recommendation_id,
            sequence_no,
            decision.action.value,
            decision.actor_id,
            decision.at.isoformat(),
            decision.selected_candidate_id,
            decision.note,
            (
                json.dumps(_serialize_value(decision.override_payload), sort_keys=True)
                if decision.override_payload is not None
                else None
            ),
        )

    def _row_to_execution_document(
        self,
        row: sqlite3.Row,
        order_link_rows: list[sqlite3.Row],
    ) -> ExecutionDocument:
        payload = json.loads(row["payload_json"])
        document = _deserialize_dataclass(payload, ExecutionDocument)
        document.execution_document_id = row["execution_document_id"]
        document.status = ExecutionDocumentStatus(row["status"])
        document.recommendation_id = row["recommendation_id"]
        document.candidate_id = row["candidate_id"]
        document.created_at = datetime.fromisoformat(row["created_at"])
        document.created_by = row["created_by"]
        document.note = row["note"]
        document.order_links = [
            ExecutionDocumentOrderLink(
                order_id=link_row["order_id"],
                recommendation_id=link_row["recommendation_id"],
                candidate_id=link_row["candidate_id"],
            )
            for link_row in order_link_rows
        ]
        return document

    def _execution_document_row(self, document: ExecutionDocument) -> tuple[Any, ...]:
        return (
            document.execution_document_id,
            document.status.value,
            document.recommendation_id,
            document.candidate_id,
            document.created_at.isoformat(),
            document.created_by,
            document.note,
            json.dumps(_serialize_value(document), sort_keys=True),
        )

    def _execution_document_order_row(
        self,
        execution_document_id: str,
        sequence_no: int,
        link: ExecutionDocumentOrderLink,
    ) -> tuple[Any, ...]:
        return (
            execution_document_id,
            link.order_id,
            link.recommendation_id,
            link.candidate_id,
            sequence_no,
        )

    def _row_to_audit_event(self, row: sqlite3.Row) -> AuditEvent:
        return AuditEvent(
            event_id=row["event_id"],
            entity_type=row["entity_type"],
            entity_id=row["entity_id"],
            action=row["action"],
            actor_id=row["actor_id"],
            detail=json.loads(row["detail_json"]),
            at=datetime.fromisoformat(row["at"]),
        )
