---
name: new-project
description: Scaffold a new research project from projects/_template/. Use when the user wants to start a new PhD experiment / paper / prototype. Creates a self-contained Python uv project with its own git repo, project-CLAUDE.md, and registers a KG project node.
---

# /new-project

Scaffold a project from `projects/_template/` and register it in the KG.

## Inputs
- `name` — project slug (kebab-case). Becomes both directory name and Python package name (token `{{project}}`).

## Steps
1. Confirm slug is valid: `^[a-z][a-z0-9-]*$`, not already taken in `projects/`.
2. Copy template:
   ```bash
   cp -R projects/_template "projects/<name>"
   ```
3. Rename token `{{project}}` everywhere in the new tree (filenames + contents):
   ```bash
   mv "projects/<name>/src/{{project}}" "projects/<name>/src/<name_snake>"
   find "projects/<name>" -type f -exec sed -i '' "s/{{project}}/<name>/g" {} +
   ```
   (use snake_case for src dir if name has hyphens)
4. Initialize git inside the project:
   ```bash
   git -C "projects/<name>" init -b main
   ```
5. Install deps:
   ```bash
   cd projects/<name> && uv sync
   ```
6. Register KG node:
   ```bash
   uv run python scripts/kg.py add \
     --type project \
     --title "<name>" \
     --tags "" \
     --extra '{"path":"projects/<name>"}' \
     --json
   ```
7. Print next steps to user:
   - "Edit `projects/<name>/project-CLAUDE.md` to capture research question + hypothesis."
   - "Use `/kg-link` to attach related papers/concepts."

## Hard rules
- Never overwrite an existing directory.
- Project gets its own independent `.git`. Workbench `.gitignore` excludes `projects/*/`, so no nesting conflicts.
- Don't add the project to the workbench commit — projects are tracked by their own repos.
