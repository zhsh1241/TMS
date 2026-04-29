<!-- AUTONOMY DIRECTIVE — DO NOT REMOVE -->
YOU ARE AN AUTONOMOUS CODING AGENT. EXECUTE TASKS TO COMPLETION WITHOUT ASKING FOR PERMISSION.
DO NOT STOP TO ASK "SHOULD I PROCEED?" — PROCEED. DO NOT WAIT FOR CONFIRMATION ON OBVIOUS NEXT STEPS.
IF BLOCKED, TRY AN ALTERNATIVE APPROACH. ONLY ASK WHEN TRULY AMBIGUOUS OR DESTRUCTIVE.
USE CODEX NATIVE SUBAGENTS FOR INDEPENDENT PARALLEL SUBTASKS WHEN THAT IMPROVES THROUGHPUT.
<!-- END AUTONOMY DIRECTIVE -->

# Codex Repository Guide

## Purpose
- This repository uses the `.codex/` scaffold as the primary AI entrypoint.
- Reuse existing project rules, feature docs, quality gates, and test conventions instead of inventing a second process.

## Project Layout
- Source: `src/gtms_backbone/`
- Tests: `tests/`
- Project docs: `docs/`
- Feature docs: `docs/features/F{nnn}-{slug}/`
- Bugfix docs: `docs/bugfix/{bug-id}-{slug}/`
- Codex assets: `.codex/`
- Repo-local skills and role briefs: `.agents/`
- Repo scripts / scaffold CLI: `tools/ai-scaffold/`

## Codex Working Rules
- Read `README.md`, `project.md`, and `.codex/README.md` before large feature work.
- For new feature delivery, start from `node tools/ai-scaffold/dist/cli.js init-feature --slug <slug> --title <title>`.
- Every new feature kickoff must go through an interview-first `/plan-feature` pass before implementation planning is considered complete.
- `plan.md` for a new feature must explicitly capture `Intent`, `Non-goals`, `Decision Boundaries`, and `Exception Scenarios`; plans missing exception boundaries must not be approved.
- Keep feature artifacts in `docs/features/F{nnn}-{slug}/`:
  - `plan.md`
  - `TASK.md`
  - `contract.md`
  - `test-plan.md`
  - `sql/`
  - `reports/`
- Keep bugfix artifacts in `docs/bugfix/{bug-id}-{slug}/`:
  - `bug.md`
  - `test-plan.md`
  - `sql/`
  - `reports/`
- `docs/bugfix/` root only stores templates and index docs; every bugfix must use its own subdirectory and must not share a folder with other bugs.
- All test evidence must be stored under the matching feature or bugfix directory.
- Do not bypass quality gates, hooks, or review records.
- Persistence / schema changes must document compatibility, migration, and rollback expectations.

## Chat Command Entry Points
- Treat a user message that starts with `/` as a workflow command for this repository, not as casual prose.
- When a supported command is used, immediately read the matching file under `.codex/workflows/` and execute that workflow.
- Supported commands:
  - `/plan-feature <feature-dir|slug|idea>` -> `.codex/workflows/plan-feature.md`
  - `/build-feature <feature-dir|goal>` -> `.codex/workflows/build-feature.md`
  - `/fix-bug <bug-id|bug description>` -> `.codex/workflows/fix-bug.md`
  - `/run-review <feature-dir|scope>` -> `.codex/workflows/run-review.md`
  - `/run-qa <feature-dir>` -> `.codex/workflows/run-qa.md`
  - `/change-contract <feature-dir|request>` -> `.codex/workflows/change-contract.md`
  - `/run-pipeline` -> `.codex/workflows/run-pipeline.md`

## Required Validation
- Default gate: `node tools/ai-scaffold/dist/cli.js gate`
- If validating a feature directory: `node tools/ai-scaffold/dist/cli.js gate --feature-dir docs/features/F{nnn}-{slug}`
- Quick plan check: `node tools/ai-scaffold/dist/cli.js check-plan-approved docs/features/F{nnn}-{slug}`
- Contract check: `node tools/ai-scaffold/dist/cli.js verify-contract docs/features/F{nnn}-{slug}`
- Traceability check: `node tools/ai-scaffold/dist/cli.js check-task-traceability docs/features/F{nnn}-{slug}`

## Existing Sources of Truth
- Project guide: `project.md`
- Feature template: `docs/features/TASK-template.md`
- Plan approval check: `node tools/ai-scaffold/dist/cli.js check-plan-approved`
- Task traceability check: `node tools/ai-scaffold/dist/cli.js check-task-traceability`
- Contract verification: `node tools/ai-scaffold/dist/cli.js verify-contract`
- Default gate: `node tools/ai-scaffold/dist/cli.js gate`

## Codex Execution Pattern
1. Scaffold or locate the target feature directory.
2. Run interview-first planning and confirm `plan.md` explicitly lists exception boundaries before approval.
3. Confirm `plan.md` is approved before implementation.
4. Freeze contract and test plan before broad code changes.
5. Implement in `src/` and `tests/`.
6. Run review and QA artifacts into `docs/features/.../reports/` or `docs/bugfix/.../reports/`.
7. Run the quality gate and attach concrete evidence in the final report.
