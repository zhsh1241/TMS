# run-pipeline

目标：串起现有 formal artifacts 与验证动作，而不是创造新的正式文档。

## Steps
1. 识别当前 feature / bugfix 所处阶段。
2. 检查缺失文档、缺失测试、缺失报告和缺失门禁。
3. 按依赖顺序推进到下一个阶段。
4. 直到 gate 通过或出现不可恢复阻塞。
