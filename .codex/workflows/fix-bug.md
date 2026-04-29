<!-- CODEX:CANONICAL:START -->
> Canonical execution contract
> - `AGENTS.md` is the governing execution authority.
> - `.codex/` is the user-facing entry and workflow surface.
> - `project.md` provides subordinate engineering guidance and cannot override `AGENTS.md`.
> - `.omx/` is the runtime ledger for context, state, specs, plans, and evidence pointers.
> - `docs/features/*` and `docs/bugfix/*` remain the only formal delivery surfaces.
<!-- CODEX:CANONICAL:END -->

# fix-bug

目标：在 `docs/bugfix/{bug-id}-{slug}/` 下完成缺陷闭环。

## Steps
1. 建立或定位 bugfix 目录。
2. 先写 `bug.md`，明确症状、影响、复现路径和根因。
3. 再写 `test-plan.md`，锁定复现检查与回归检查。
4. 补自动化测试并修复。
5. 将验证证据写入 `reports/`，必要 SQL 写入 `sql/`。
6. 运行 `node tools/ai-scaffold/dist/cli.js gate`。
