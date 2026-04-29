# run-qa

目标：基于用户场景做验收，并把结果归档到 `reports/`。

## Steps
1. 读取 `TASK.md` / `test-plan.md` 或 bugfix `test-plan.md`。
2. 按场景记录 pass / fail。
3. 对失败项明确复现路径、实际结果、期望结果和阻塞级别。
4. 将 QA 记录写入对应 `reports/`。
