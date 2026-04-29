# Bugfix Docs

每个缺陷使用独立目录 `docs/bugfix/{bug-id}-{slug}/`，统一沉淀复现信息、修复范围、测试计划、SQL 和验证证据。

## Required Files

| File | Purpose |
|------|---------|
| `bug.md` | 现象、影响、复现路径、根因、修复范围、回滚说明 |
| `test-plan.md` | 复现检查、回归检查、自动化与手工验证范围 |
| `sql/` | 本 bugfix 需要执行的 SQL 与测试数据 SQL |
| `reports/` | 日志、截图、review、QA、验证记录 |
