---
name: serve
description: Start the workbench's livereload dev server at http://localhost:5500. Serves the knowledge graph viewer plus any generated visualizations and auto-refreshes browsers on file save. Use when the user wants to view or interact with the KG / visualizations.
---

# /serve

Launches `scripts/serve.py` (livereload, port 5500) in the background, serving the `knowledge/` directory tree.

## Steps
1. Confirm port 5500 is free:
   ```bash
   lsof -nP -iTCP:5500 -sTCP:LISTEN || true
   ```
2. Start the server in background:
   ```bash
   uv run python scripts/serve.py
   ```
   (use `run_in_background: true` in the Bash tool call)
3. Print URLs to the user:
   - Viewer: http://localhost:5500/viewer/viewer.html
   - Visualizations: http://localhost:5500/visualizations/<topic>.html

## Hard rules
- Run in the background; do not block the conversation.
- Do not auto-open the browser — leave that to the user.
- If port 5500 is taken, ask the user (don't kill the existing process).
