# How the Knowledge Graph works

This is a **demo node** — safe to delete once you understand the model.

The graph is a hybrid: a compact **index** (two JSONL files) plus **bodies**
(markdown / HTML) that hold the actual content.

## Nodes

`knowledge/nodes.jsonl` — one JSON object per line:

```json
{"id":"<type>-<yyyymmdd>-<slug>","type":"concept","visibility":"private","title":"...","tags":["..."],"created":"YYYY-MM-DD","md":"knowledge/concepts/<slug>.md","extra":{}}
```

- **type** — one of `paper`, `concept`, `project`, `visualization`,
  `conversation-insight`, `person`, `dataset`.
- **visibility** — `private` (default) or `public`. Only `public` nodes are ever
  published by `/kg-publish`.
- **md** — repo-relative path to the body file.

## Edges

`knowledge/edges.jsonl` — one relationship per line:

```json
{"src":"<node-id>","kind":"related-to","dst":"<node-id>","created":"YYYY-MM-DD","note":"why they're related"}
```

Edge kinds: `cites`, `derived-from`, `contradicts`, `implements`, `visualizes`,
`explains`, `related-to`.

## Adding to the graph

Don't hand-edit the JSONL — use the CLI (or the `/kg-add` and `/kg-link` skills,
which call it):

```bash
uv run python scripts/kg.py add --type concept --title "Cosine similarity" --tags math,similarity
uv run python scripts/kg.py link <src-id> related-to <dst-id> --note "..."
uv run python scripts/kg.py validate            # structural check
uv run python scripts/kg.py search "cosine" --fuzzy
```

## Two rules worth knowing early

- **Cite-or-don't-claim** — a `paper` node must carry a quoted passage with a
  section/page reference, and a canonical id (arXiv/DOI/S2/PubMed/OpenReview)
  that `validate-references` verifies against the live API.
- **Default-private** — nothing is published until you flip `visibility` to
  `public` and run `/kg-publish`, which runs a PII/secret scan first.
