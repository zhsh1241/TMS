# GTMS Backbone Persistence

## Overview

`BackboneService` now supports an optional SQLite backend:

```python
from gtms_backbone import BackboneService

service = BackboneService(db_path="C:/data/gtms-backbone.db")
```

When `db_path` is omitted, the service stays in-memory and behaves like the original
reference implementation.

When `db_path` is provided, the service:

- loads the last persisted state during startup
- upgrades older supported schemas during startup
- persists state mutations at top-level service operation boundaries
- writes normalized tables with targeted upserts/pruning rather than full-table rewrites
- preserves IDs, upload idempotency keys, approvals, and audit history across restarts

## Health Verification

The backend now exposes a persistence health check through the service/store layer.

What it verifies:

- required SQLite tables exist
- stored `schema_version` matches the current code contract
- `PRAGMA integrity_check` returns `ok`
- `PRAGMA foreign_key_check` returns no violations
- metadata indexes remain consistent with persisted rows:
  - `upload_index`
  - `loading_rates_by_job`
  - `invoices_by_job`
- selected cross-table workflow invariants, such as order/invoice/approval state drift
- approval-route ownership drift and invoice-without-approval gaps

This is intended as a post-upgrade and troubleshooting check for persisted databases.

Operational usage:

```bash
python -m gtms_backbone --verify-persistence --db path/to/backbone.db
```

The command prints a JSON report and exits with:

- `0` when the database is healthy
- `1` when problems are detected

The JSON report now includes:

- `issues` for backward-compatible plain-text scanning
- `findings` with structured `code`, `severity`, `message`, and `remediation`
- `recommendations` as deduplicated operator follow-ups
- `summary` counters for quick operational dashboards

## Storage Layout

The SQLite store now keeps the full backbone in dedicated tables.

### Normalized tables

The current migration stores both workflow and reference/config entities in normalized
SQLite tables:

- `orders`
- `files`
- `jobs`
- `loading_rates`
- `loading_rate_history`
- `invoices`
- `approvals`
- `approval_history`
- `audit_events`
- `contracts`
- `suppliers`
- `tolerance_rules`
- `users`

These tables hold the transactional path, evidence trail, and reference/config
inputs directly in SQLite.

### Legacy snapshot table

`state_entries` remains only as a compatibility surface for reading older databases
during migration. New writes do not store active backbone entities there anymore.

## What Persists Across Restarts

The SQLite backend restores:

- orders and their immutable contract/supplier snapshots
- file/job idempotency indexes
- contracts, suppliers, tolerance rules, and users
- approval current-step and transfer/decision history
- audit events
- the internal ID counter used for generated IDs

This means repeated uploads can still reuse the same `file_id` / `job_id` after a
restart, and approval flows can resume from the last durable step.

## Migration Strategy

The persistence layer currently follows this staged approach:

1. Add durable storage without changing the public service API.
2. Normalize the business-critical workflow entities first.
3. Normalize the slower-changing reference collections once the workflow schema is stable.

## Schema Versioning

SQLite metadata now stores a `schema_version` entry.

- fresh databases are created at the current schema version
- startup initialization detects older supported versions and runs forward migrations
- databases created before explicit version tracking are inferred from their table layout

Current migration path:

- `v1` - orders, approvals, approval history, audit events
- `v2` - files, jobs, loading rates, loading-rate history, invoices
- `v3` - explicit schema-version metadata contract
- `v4` - contracts, suppliers, tolerance rules, and users moved into normalized tables
- `v5` - workflow tables rebuilt with foreign-key enforcement and supporting indexes
- `v6` - key uniqueness/check constraints added for files and jobs
- `v7` - append-only audit triggers and stronger invoice constraints
- `v8` - stronger order, approval, tolerance-rule, and user-role constraints
- `v9` - stronger loading-rate, approval-history, and reference-version constraints

## Migration Backup And Rollback

When the service opens an older supported database, it now creates a point-in-time
SQLite backup before applying forward migrations.

Backup behavior:

- backup files are created next to the main database
- the filename includes the source schema version
- metadata stores:
  - `last_pre_migration_backup_path`
  - `last_pre_migration_backup_from_version`

Minimal rollback procedure:

1. stop any process using the upgraded database
2. copy or rename the backup file back over the active database path
3. restart the service against the restored file

This is intentionally simple and operationally conservative. It is not a full
rollback framework, but it gives a safe recovery point before schema upgrades.

This keeps the refactor small and reversible while moving the backbone away from a
pure in-memory model.

## Current Limits

This is still an MVP-grade persistence layer, not a production-ready database design.

Known limits:

- writes persist once per top-level service mutation, but still build SQL from full in-memory state rather than true repository-level dirty tracking
- foreign-key constraints now cover core workflow relationships, but append-only audit guarantees and broader integrity checks are not yet fully enforced
- key uniqueness/check constraints now cover core file/job integrity, but broader uniqueness and status-domain coverage are not yet fully enforced
- audit events are now append-only at the database layer, and invoices enforce nonnegative amounts plus status-domain checks
- orders, approvals, tolerance rules, and users now enforce stronger status/value/role checks at the database layer
- loading rates, approval history, and contract/supplier versions now enforce stronger status/value/version checks at the database layer
- concurrency semantics are still reference-implementation grade
- rollback is backup-based rather than migration-script reversal

## Recommended Next Steps

If this backbone keeps evolving, the next persistence upgrades should be:

1. introduce finer-grained repository/dirty-tracking writes instead of rebuilding SQL from full in-memory state
2. extend uniqueness/check constraints across more workflow and reference tables
3. broaden append-only / integrity protections beyond audit events
4. add integrity/consistency checks for upgraded databases
