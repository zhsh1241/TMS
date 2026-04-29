# TMS AI Scaffold

轻量 GTMS / TMS 事务主干仓库，当前以 Python + SQLite 为主，配套同步了与 `newwms_copy` 同风格的 Codex AI 开发脚手架。

## 技术栈

- Python 3
- SQLite
- `pytest`
- Node.js（仅用于 `tools/ai-scaffold` 门禁与脚手架命令）

## 项目结构

```text
TMS/
├── src/
│   └── gtms_backbone/        # 领域模型、服务、持久化、CLI
├── tests/                    # pytest / unittest 回归测试
├── docs/
│   ├── features/             # F{nnn}-{slug} 功能交付文档
│   ├── bugfix/               # BUG 文档、验证与证据
│   └── backbone-persistence.md
├── .agents/                  # repo-local skills / role briefs 源文件
├── .codex/                   # repo-local Codex 入口面
└── tools/ai-scaffold/        # 脚手架 CLI
```

## 快速开始

### 运行测试

```bash
python -m pytest
```

### 验证持久化健康

```bash
python -m gtms_backbone --verify-persistence --db path/to/backbone.db
```

### 使用 AI 开发脚手架

```bash
node tools/ai-scaffold/dist/cli.js doctor
node tools/ai-scaffold/dist/cli.js init-feature --slug example-feature --title "Example Feature"
node tools/ai-scaffold/dist/cli.js gate
```

## Codex AI 开发脚手架

- 根指令：`AGENTS.md`
- 工程指南：`project.md`
- Codex 入口：`.codex/`
- Repo-local skills 源：`.agents/`
- 运行时账本：`.omx/`
- 功能文档：`docs/features/F{nnn}-{slug}/`
- 缺陷文档：`docs/bugfix/{bug-id}-{slug}/`
- 脚手架 CLI：`node tools/ai-scaffold/dist/cli.js`

说明：
- `AGENTS.md` 是执行权威；若与其他说明冲突，以 `AGENTS.md` 为准。
- `.codex/` 是工作流入口；`.agents/` 是 repo-local role / skill 源。
- `.omx/` 仅保存运行时上下文，不替代正式交付文档。
