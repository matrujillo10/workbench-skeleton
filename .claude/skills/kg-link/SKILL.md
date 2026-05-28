---
name: kg-link
description: Create an edge between two existing knowledge-graph nodes. Use when a relationship between two existing nodes emerges (paper cites paper, concept derived from paper, project implements concept, viz visualizes concept).
---

# /kg-link

Append an edge to `knowledge/edges.jsonl` connecting two existing nodes.

## Inputs
- `src` — source node id.
- `kind` — one of `cites | derived-from | contradicts | implements | visualizes | explains | related-to`.
- `dst` — destination node id.
- `note` — optional context (e.g. "sec 3.1", "contradicts on the question of X").

## Steps
1. If user didn't supply ids, use `/kg-search` first to find them.
2. Run:
   ```bash
   uv run python scripts/kg.py link <src> <kind> <dst> --note "<note>" --json
   ```
3. `kg.py` refuses dangling refs — if either id missing, surface the error and ask user.

## Edge kind cheatsheet
- `cites` — paper → paper academic citation.
- `derived-from` — concept builds on prior concept/paper.
- `contradicts` — explicit disagreement.
- `implements` — project → concept/paper realizes the idea in code.
- `visualizes` — visualization → concept/paper.
- `explains` — paper/insight → concept (clarifies it).
- `related-to` — generic catch-all; prefer a stronger kind when applicable.

## Hard rules
- Do not invent node ids. Look them up.
- Direction matters: `paper-A cites paper-B` means A's bibliography includes B.
