# change-contract

目标：在不绕过审批的前提下处理契约变更。

## Steps
1. 读取目标 `contract.md` 和相关实现。
2. 明确变更范围、兼容性、迁移影响和测试影响。
3. 更新正式 `contract.md`，并同步 `test-plan.md` / `TASK.md`。
4. 若属于破坏性变更，必须显式记录并升级审批要求。
