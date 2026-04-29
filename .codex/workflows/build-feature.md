<!-- CODEX:CANONICAL:START -->
> Canonical execution contract
> - `AGENTS.md` is the governing execution authority.
> - `.codex/` is the user-facing entry and workflow surface.
> - `project.md` provides subordinate engineering guidance and cannot override `AGENTS.md`.
> - `.omx/` is the runtime ledger for context, state, specs, plans, and evidence pointers.
> - `docs/features/*` and `docs/bugfix/*` remain the only formal delivery surfaces.
<!-- CODEX:CANONICAL:END -->

# build-feature

目标：基于已批准的 `plan.md` 完成功能交付，并通过门禁。

## Steps
1. 解析功能目录。
2. 运行 `node tools/ai-scaffold/dist/cli.js check-build-feature-prereqs <feature-dir>`。
3. 若缺少 `TASK.md` / `contract.md` / `test-plan.md`，先补齐并冻结范围。
4. 默认先写测试或补回归保护，再实现 `src/` 与 `tests/` 变更。
5. 将 review / QA / 验证证据写入 `reports/`。
6. 运行 `node tools/ai-scaffold/dist/cli.js gate --feature-dir <feature-dir>`。

## Notes
- 当前仓库默认是 backend / domain-only；如果任务没有 UI 面，就不要强造 frontend 阶段。
- `.omx/` 只做运行时账本，不能替代正式文档和 gate 结果。
