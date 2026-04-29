# TMS / GTMS Backbone - 项目工程指南

## 0. 执行权威顺序

- `AGENTS.md` 是 Codex 在本仓库中的顶层执行权威。
- 本文件 `project.md` 提供工程、测试、契约与项目背景指导，但不覆盖 `AGENTS.md`。
- `.codex/workflows/*` 是 Codex 的用户入口工作流。
- `.omx/*` 用于 context、state、spec、plan、resume 和证据指针等运行时账本，不替代正式交付文档或门禁结果。

## 1. 核心协作原则

- 探索优先：遇到不确定点先查代码、测试与现有文档。
- 防幻觉规则：改前必查、不捏造接口、找不到就记录假设或继续检索。
- 文档先行：复杂功能先落 `plan.md` / `TASK.md` / `contract.md` / `test-plan.md`，再扩散实现。

## 2. 技术栈

### 后端 / 领域层
- Python 3
- SQLite 持久化
- `pytest` / `unittest`
- 命令行入口：`python -m gtms_backbone`

### 代码布局
- `src/gtms_backbone/models.py`：核心实体 / 枚举 / DTO
- `src/gtms_backbone/services.py`：领域服务与业务编排
- `src/gtms_backbone/persistence.py`：SQLite 持久化与 schema 迁移
- `src/gtms_backbone/__main__.py`：CLI 入口
- `tests/test_backbone.py`：主回归套件

## 3. 项目结构

```text
TMS/
├── src/
│   └── gtms_backbone/
├── tests/
├── docs/
│   ├── features/
│   ├── bugfix/
│   └── backbone-persistence.md
├── .agents/
├── .codex/
├── .omx/
└── tools/ai-scaffold/
```

## 4. 契约与状态约定

- 对外行为包括：Python API、CLI 参数/输出、SQLite schema、持久化健康检查 JSON。
- 修改持久化结构时，要同步评估：
  - schema version
  - 迁移兼容性
  - 备份/回滚路径
  - 健康检查覆盖
- 若功能含稳定验收标准，`TASK.md` / `test-plan.md` / 自动化测试应共享 `AC-xx` 标识。

## 5. TDD 开发流程

### Red
1. 先补失败测试或先写缺失验收文档。
2. 明确预期行为、边界条件和异常场景。

### Green
1. 用最少代码让测试通过。
2. 避免顺手引入无关重构。

### Refactor
1. 在测试保护下整理命名、边界与重复逻辑。
2. 重构后再次跑门禁。

## 6. 常用命令

```bash
python -m pytest
python -m compileall src tests
python -m gtms_backbone --verify-persistence --db path/to/backbone.db
node tools/ai-scaffold/dist/cli.js doctor
node tools/ai-scaffold/dist/cli.js gate
```

## 7. Agent 工作流

### 强制流程（功能交付）

1. `/plan-feature` -> 产出 `docs/features/F{nnn}-{slug}/plan.md` -> 人审将 `plan_status` 设为 `approved` 并填写 `approved_at`。
2. `/build-feature` -> 冻结 `TASK.md`、`contract.md`、`test-plan.md` -> 实现 -> Review -> QA -> `gate`。
3. 所有正式文档必须落在 `docs/features/` 或 `docs/bugfix/`，不能只留在聊天或 `.omx/`。
4. 代码实现以 `src/` 与 `tests/` 为主；若未来新增客户端或前端，再扩展对应阶段。

## 8. 硬约束

- 没有批准的 `plan.md` 不得进入功能实现。
- `contract.md` 状态必须为 `frozen` 或 `implemented`，否则不算可开发。
- 不允许绕过 `node tools/ai-scaffold/dist/cli.js gate` 或伪造通过结果。
- `docs/features/*/reports/` 和 `docs/bugfix/*/reports/` 必须保留验证证据。
- 影响持久化的改动必须补充测试，并说明兼容性与回滚路径。

## 9. 验证基线

- 默认：`node tools/ai-scaffold/dist/cli.js gate`
- 绑定功能目录：`node tools/ai-scaffold/dist/cli.js gate --feature-dir docs/features/F{nnn}-{slug}`
- 快速计划检查：`node tools/ai-scaffold/dist/cli.js check-plan-approved docs/features/F{nnn}-{slug}`
- 契约状态检查：`node tools/ai-scaffold/dist/cli.js verify-contract docs/features/F{nnn}-{slug}`
- AC 追踪检查：`node tools/ai-scaffold/dist/cli.js check-task-traceability docs/features/F{nnn}-{slug}`

## 10. 完成定义

- 功能或修复范围已经文档化。
- 自动化测试通过，至少 `python -m pytest` 通过。
- `gate` 通过，且正式报告已归档。
- 最终结论包含剩余风险与未覆盖项。
