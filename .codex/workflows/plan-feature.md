<!-- CODEX:CANONICAL:START -->
> Canonical execution contract
> - `AGENTS.md` is the governing execution authority.
> - `.codex/` is the user-facing entry and workflow surface.
> - `project.md` provides subordinate engineering guidance and cannot override `AGENTS.md`.
> - `.omx/` is the runtime ledger for context, state, specs, plans, and evidence pointers.
> - `docs/features/*` and `docs/bugfix/*` remain the only formal delivery surfaces.
<!-- CODEX:CANONICAL:END -->

# plan-feature

目标：在 `docs/features/F{nnn}-{slug}/plan.md` 中形成唯一正式计划产物。

## Steps
1. 解析用户给的 feature 目录、slug 或自然语言目标。
2. 缺少功能目录时，读取 `docs/features/NEXT_FEATURE_NUMBER.txt` 生成下一个 `F{nnn}-{slug}`。
3. 采用 interview-first 方式澄清：目标、非目标、决策边界、异常场景、验证方式。
4. 创建或更新 `plan.md`，并明确 `plan_status: draft`，等待人工审批。
5. 如需要，在 `.omx/` 写入辅助上下文；但正式结论只写入 `plan.md`。

## Exit Criteria
- `plan.md` 已落盘
- `Intent`、`Non-goals`、`Decision Boundaries`、`Exception Scenarios` 已完整
- 未进入实现
