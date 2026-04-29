# Feature Docs

每个功能使用独立目录 `F{nnn}-{feature-slug}/`，集中维护方案、任务、契约、测试计划、SQL 与流程报告。

## Required Files

| File | Purpose |
|------|---------|
| `plan.md` | 功能方案，必须经人工审批后才能进入实现 |
| `TASK.md` | 范围、AC、风险、DoD、进度跟踪 |
| `contract.md` | 冻结后的行为 / 数据契约 |
| `test-plan.md` | P0/P1 用例与 AC 映射 |
| `sql/` | 本 feature 需要执行的 SQL 与测试数据 SQL |
| `reports/` | Review、QA、验证记录与其他过程产物 |

## Templates

`node tools/ai-scaffold/dist/cli.js init-feature --slug <slug> --title <title>` 会从以下模板生成新功能目录：

- `plan-template.md`
- `TASK-template.md`
- `contract-template.md`
- `test-plan-template.md`

## Validation

- Plan approval: `node tools/ai-scaffold/dist/cli.js check-plan-approved docs/features/F{nnn}-{slug}`
- Build-feature prerequisites: `node tools/ai-scaffold/dist/cli.js check-build-feature-prereqs docs/features/F{nnn}-{slug}`
- Contract status: `node tools/ai-scaffold/dist/cli.js verify-contract docs/features/F{nnn}-{slug}`
- AC traceability: `node tools/ai-scaffold/dist/cli.js check-task-traceability docs/features/F{nnn}-{slug}`
- Feature artifacts: `node tools/ai-scaffold/dist/cli.js check-feature-artifacts docs/features/F{nnn}-{slug}`
- Scaffold gate: `node tools/ai-scaffold/dist/cli.js gate --feature-dir docs/features/F{nnn}-{slug}`

## Conventions

- `plan.md` 必须明确写出 `Intent`、`Non-goals`、`Decision Boundaries`、`Exception Scenarios`。
- 默认采用 interview-first 澄清策略；异常边界未写清，不得批准 `plan.md`。
- 自动化测试文件应包含稳定追踪标签 `TASK-{feature-slug}`。
- `TASK.md`、`test-plan.md`、自动化测试必须引用同一组 `AC-xx`。
- 若涉及数据库变化，执行 SQL 与测试数据 SQL 都归档在 `sql/`。
- 所有测试报告必须归档到对应 feature 的 `reports/`。
