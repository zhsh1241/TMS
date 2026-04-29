<!-- CODEX:CANONICAL:START -->
> Canonical execution contract
> - `AGENTS.md` is the governing execution authority.
> - `.codex/` is the user-facing entry and workflow surface.
> - `project.md` provides subordinate engineering guidance and cannot override `AGENTS.md`.
> - `.omx/` is the runtime ledger for context, state, specs, plans, and evidence pointers.
> - `docs/features/*` and `docs/bugfix/*` remain the only formal delivery surfaces.
> - `tools/ai-scaffold` is the primary pass/fail authority for repo-local checks.
<!-- CODEX:CANONICAL:END -->

# TMS Codex Scaffold

This directory is the repo-local Codex scaffold for TMS / GTMS Backbone.

## Structure

```text
.codex/
|-- agents/        # Project role briefs (.md) plus existing native-agent files (.toml)
|-- workflows/     # Repo-local workflow playbooks
|-- skills/        # Repo-local skill bridge docs
|-- templates/     # Mirrors of feature templates
|-- agent-memory/  # Optional per-role memory
|-- worktrees/     # Optional temporary worktrees
`-- tasks/         # Temporary Codex session artifacts
```

## Recommended Start Points

- `AGENTS.md`
- `project.md`
- `node tools/ai-scaffold/dist/cli.js doctor`
- `node tools/ai-scaffold/dist/cli.js init-feature --slug <slug> --title <title>`
- `node tools/ai-scaffold/dist/cli.js gate`
