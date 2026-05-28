---
name: kg-search
description: Search the workbench knowledge graph by title, tag, or id substring, with optional rapidfuzz fuzzy ranking for near-matches (plurals, hyphens, typos, related-but-different wording). Use to find existing nodes before adding duplicates, when picking ids for /kg-link, or when answering questions about prior work in the graph.
---

# /kg-search

Search `knowledge/nodes.jsonl` by query string.

## Inputs
- `query` — substring (case-insensitive). Matches title (×3), tag (×2), id (×1).
- `type` — optional filter (paper, concept, project, …).
- `--fuzzy` — also rank by `rapidfuzz` WRatio over title and tags. Catches plurals, hyphens, typos, and lexical near-misses ("self attention" → "Attention (Transformers)"; typo "attetion" still matches). Strict superset of substring results.
- `--threshold N` — fuzzy match floor 0–100; default 60. Below this, the fuzzy hit is ignored.
- `--limit N` — cap returned results; default 20.

## Steps
1. Run:
   ```bash
   uv run python scripts/kg.py search "<query>" [--type <type>] --json
   ```
2. If the search is meant to answer **"is there anything related already?"** (dup-check before creating a new node), add `--fuzzy`:
   ```bash
   uv run python scripts/kg.py search "<query>" --fuzzy --json
   ```
   `/visualize` (rule 10) and any future dup-check skill should default to `--fuzzy`. A plain `kg-search` for a known id stays substring-only.
3. Surface hits with id, type, visibility, title, tags, md path. When `--fuzzy` is on, each node carries a `fuzzy_score` (0–100) — quote it so the user can judge match strength.
4. If zero hits (substring AND fuzzy) and the user's intent suggests a node *should* exist, offer `/kg-add` instead.

## Hard rules
- Always run a search before suggesting `/kg-add` to avoid duplicates.
- For dup-check questions ("does something on X already exist?"), use `--fuzzy`. A substring miss is NOT proof of absence.
- Don't rephrase node titles — quote them verbatim.
