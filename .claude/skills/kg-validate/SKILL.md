---
name: kg-validate
description: Verify integrity of the workbench knowledge graph — structural checks (unique ids, no dangling edges, every md path resolves, valid types/visibility) plus deterministic API verification of every paper node's canonical id.
---

# /kg-validate

Two checks: structural integrity + deterministic reference verification.

## Steps
1. Structural pass:
   ```bash
   uv run python scripts/kg.py validate --json
   ```
   Fails on: duplicate ids, unknown types, missing visibility, dangling edges, missing md files, paper nodes without at least one canonical id (arxiv/doi/s2/pmid/openreview).

2. Deterministic reference pass:
   ```bash
   uv run python scripts/kg.py validate-references --json
   ```
   For every paper node, hits the canonical API (arxiv export API, CrossRef for DOI, S2 graph API, NCBI eutils for PubMed, OpenReview API) and:
   - fails on HTTP non-200 (deletion / wrong id),
   - fails on title fuzzy-match score <0.85 (catches typos / wrong-id swaps).

3. Single-node verify (optional):
   ```bash
   uv run python scripts/kg.py validate-references --check <node-id>
   ```

## Reporting
On failure, surface the failing node id, the verifier that ran, and the API response that triggered the failure. Don't auto-fix — ask the user.

## When to invoke
- Before `/kg-publish`.
- After bulk imports.
- When user asks "is the graph clean?" or "are all papers real?".
