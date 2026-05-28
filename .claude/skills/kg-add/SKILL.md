---
name: kg-add
description: Add a node to the workbench knowledge graph. Use when the conversation produces a savable artifact (concept, decision, insight, paper read, viz, project, dataset, person). Claude should PROACTIVELY OFFER this skill whenever such an artifact emerges — phrase as "Want me to /kg-add this as a <type> node?"
---

# /kg-add

Append a new node to `knowledge/nodes.jsonl` plus a body markdown file under `knowledge/<type>s/<slug>.md`.

## When to invoke (proactively)
After ANY of:
- A new concept gets defined in conversation.
- A non-obvious decision is made.
- A paper has been read and summarized.
- A visualization has been generated.
- A research direction worth preserving has emerged.
- A debate produced a synthesis worth keeping.

Phrase the offer to the user as:
> "Want me to `/kg-add` this as a `<type>` node?"

Never save silently. The user confirms each curation.

## Inputs
- `type` — one of `paper | concept | project | visualization | conversation-insight | person | dataset`.
- `title` — human title (used for slug).
- `tags` — optional comma-separated list.
- `visibility` — `private` (default) or `public`.
- `body` — markdown body. If absent, write a placeholder and ask user to fill it.
- `extra` — JSON for type-specific fields (papers: ids, year, venue, pdf_url, verified; projects: path).

## Steps
1. Ask user for missing fields if needed (especially body content — never fabricate).
2. Compute id: `<type>-<yyyymmdd>-<slug-of-title>`.
3. Run:
   ```bash
   uv run python scripts/kg.py add \
     --type <type> --title "<title>" --tags "<a,b>" \
     --visibility <private|public> \
     --extra '<json>' \
     --body "$(cat <<'EOF'
<markdown body>
EOF
)" \
     --json
   ```
4. Confirm the resulting id and md path to the user.
5. If the new node connects to existing nodes, OFFER `/kg-link <new-id> <kind> <existing-id>`.

## Hard rules
- Default `visibility` is `private`. Only set `public` when user explicitly approves.
- Never fabricate `extra` fields (especially paper ids).
- For paper nodes, require at least one of `arxiv_id | doi | semantic_scholar_id | pubmed_id | openreview_id` in `extra` AND run `/kg-validate` on the new id before considering it canonical (deferred to `/research` skill in practice).
