---
name: kg-export-obsidian
description: POST-MVP STUB. Export the workbench knowledge graph to Obsidian-style markdown vault (wikilinks instead of JSONL edges). Not implemented yet — calling this skill should explain the planned design and decline to act.
---

# /kg-export-obsidian — NOT IMPLEMENTED

This is a placeholder for the future Obsidian export path.

## Planned design (do not implement until explicitly requested)
1. Walk `knowledge/nodes.jsonl`.
2. For each node, write `exports/obsidian/<type>/<slug>.md` containing:
   - YAML frontmatter: id, type, visibility, tags, created, extra.
   - Body = current md content unchanged.
   - Appended `## Links` section enumerating outgoing edges from `edges.jsonl` as Obsidian wikilinks: `[[<dst-slug>]]` annotated with edge kind.
3. Optional: emit a `_graph.json` for Obsidian's local-graph plugin.

## Current behavior
When invoked, respond:
> "`/kg-export-obsidian` is not yet implemented. The graph is currently consumed via `knowledge/viewer/viewer.html` (livereload) and `public/` (after `/kg-publish`). Want me to implement the Obsidian export now? It would add `exports/obsidian/` with one .md per node and wikilink edges."

Then stop. Do not write files.
