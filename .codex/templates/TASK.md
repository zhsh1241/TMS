# Task: {feature-name}

> 新功能目录使用 `docs/features/F{nnn}-{feature-slug}/`。同目录内统一维护 `plan.md`、`TASK.md`、`contract.md`、`test-plan.md`、`sql/` 和 `reports/`。

## Metadata
- Feature: F{nnn}-{feature-slug}
- ID: TASK-{feature-slug}
- Status: draft / in_progress / completed / blocked
- Prerequisite: `plan.md` is approved (`plan_status: approved`)
- Owner: {agent-name}
- Created: YYYY-MM-DD
- Updated: YYYY-MM-DD

## 1. Requirement Summary

### User Story
作为 {角色}，我想要 {功能}，以便 {价值}。

### Business Value
- {业务价值1}
- {业务价值2}

## 2. Scope

### In Scope
- [ ] {功能点1}
- [ ] {功能点2}
- [ ] {功能点3}

### Out of Scope
- {排除项1}
- {排除项2}

## 3. Technical Analysis

### Domain / Service
- Models:
- Services:
- Persistence:
- CLI / API surface:

### Database / Migration
- Schema changes:
- Compatibility notes:
- Feature SQL: `docs/features/F{nnn}-{feature-slug}/sql/`

### Tests
- Unit:
- Integration:
- Manual / operator validation:

## 4. Acceptance Criteria

> 每条验收项使用稳定 ID（`AC-01`、`AC-02`...）。
> `TASK.md`、`test-plan.md` 与自动化测试必须保持同一组 AC 标识。
> 自动化测试文件应包含特性追踪标签 `TASK-{feature-slug}`，并写明覆盖到的 `AC-xx`。

- [ ] **AC-01**: {验收标准1}
- [ ] **AC-02**: {验收标准2}
- [ ] **AC-03**: {验收标准3}

## 5. Definition of Done

- [ ] `contract.md` 已冻结或标记为 `implemented`
- [ ] `test-plan.md` 已创建，且引用全部 `AC-xx`
- [ ] 自动化测试包含 `TASK-{feature-slug}` 和覆盖到的 `AC-xx`
- [ ] 若本 feature 需要执行 SQL 或测试数据 SQL，已归档到 `docs/features/F{nnn}-{feature-slug}/sql/`
- [ ] 至少 `python -m pytest` 通过
- [ ] 合并前通过 `node tools/ai-scaffold/dist/cli.js gate --feature-dir docs/features/F{nnn}-{feature-slug}`
- [ ] 未使用 `git commit --no-verify` / `git push --no-verify`

## 6. Dependencies

### Blocked By
- {阻塞项1}

### Blocks
- {被阻塞项1}

## 7. Risks & Mitigations

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| {风险1} | High/Medium/Low | High/Medium/Low | {缓解措施} |

## 8. Progress Tracking

| Phase | Status | Owner | Notes |
|-------|--------|-------|-------|
| 需求分析 | pending | - | - |
| 契约冻结 | pending | - | - |
| 测试计划 | pending | - | - |
| 实现开发 | pending | - | - |
| 代码审查 | pending | - | - |
| QA验收 | pending | - | - |

## 9. Notes

### Decisions
- {决策1}: {原因}

### Questions
- {问题1}

## Change Log

| Date | Version | Changes | Author |
|------|---------|---------|--------|
| YYYY-MM-DD | v1 | Initial | {agent-name} |
