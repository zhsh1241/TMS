# run-review

目标：输出以 findings 为核心的 review 结论。

## Steps
1. 读取目标 feature / bugfix 目录与相关代码改动。
2. 先列高风险 findings，再补假设与剩余风险。
3. 将正式 review 记录写入对应 `reports/`。
4. 若仍有阻塞问题，不得给通过 verdict。
