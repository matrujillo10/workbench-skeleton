---
name: research
description: Source-verified literature research using arXiv, Semantic Scholar, OpenReview, PubMed, and bioRxiv only. Reads FULL paper text (never abstract-only), captures quoted evidence with section/page refs, validates every paper's canonical id against the source API, and registers the paper as a KG node. Triggers on "research X", "find papers on X", "literature search", `/research`.
---

# /research

Conduct a strict, source-verified literature search and persist results as KG paper nodes.

## Core invariants (NEVER violate)
1. **Allowlisted domains only**: arxiv.org, semanticscholar.org, openreview.net, pubmed.ncbi.nlm.nih.gov (+ eutils), biorxiv.org, doi.org. WebFetch is blocked elsewhere via `.claude/settings.json`.
2. **Cite-or-don't-claim**: every fact attributed to a paper requires a quoted passage with section/page reference in the paper's KG markdown body. No abstract-only citations. If you cannot quote it, don't claim it.
3. **Deterministic id verification**: a paper node is NEVER persisted until `scripts/kg.py validate-references --check <id>` returns ok=true. The id (arxiv/doi/s2/pmid/openreview) must exist at the canonical API and its title must fuzzy-match (token_set_ratio ≥ 85).
4. **Never fabricate ids**: if no canonical id resolves cleanly, refuse to add the paper.
5. **Paywall handling** (not failure): when free PDF unavailable, halt that paper, write its KG markdown with a `## PDF Request` section listing title + DOI + suggested library-search URL, and instruct the user to drop the PDF at `inbox/papers/<slug>.pdf`, then re-invoke `/research --resume <id>` (skill picks up the inbox copy automatically).

## Steps

### 1. Parse intent
Extract from user request: topic / key terms, year window, venue preference, count target (default 5), and whether to focus on highly-cited vs. recent.

### 2. Discover candidates
Use 2-3 of these search APIs in parallel:
- **arXiv** (`http://export.arxiv.org/api/query?search_query=...&max_results=N`)
- **Semantic Scholar** (`https://api.semanticscholar.org/graph/v1/paper/search?query=...&fields=title,year,authors,venue,externalIds,citationCount,openAccessPdf`)
- **OpenReview** (`https://api.openreview.net/notes/search?query=...`) — for NeurIPS/ICLR/ICML
- **PubMed** (NCBI eutils) — for neuro/bio adjacent topics
- **bioRxiv** — for biology preprints

Rank candidates by relevance + citation count + recency. Present a shortlist to the user; let them pick (or confirm "all top N").

### 3. Acquire full text per paper
For each picked paper, in order:
```bash
uv run python scripts/fetch_paper.py <kind:id> --json
```
Possible outcomes:
- `ok=true, source=cache|arxiv|s2|doi|pmid|pmcid|biorxiv` → PDF is at `knowledge/papers/_pdfs/<slug>.pdf`. Proceed.
- `ok=true, source=inbox:...` → user-provided PDF found. Proceed.
- `ok=false` → paper is paywalled / no free PDF. Generate KG md with `## PDF Request` block (see template below) and stop processing this paper.

### 4. Read FULL paper
Use the Read tool on the cached PDF (Claude reads PDFs natively). For each candidate quote you plan to cite:
- record exact text (≤2 sentences),
- record section name + page number (Claude can see page indices in PDF reads).

### 5. Extract structured node body
Write to `knowledge/papers/<slug>.md`:
```markdown
# <title>

**Authors:** <full author list>
**Year:** <year>
**Venue:** <venue or "preprint">
**IDs:** arxiv=<...>, doi=<...>, s2=<...>, openreview=<...>, pmid=<...>
**PDF:** [open](<pdf_url>)  ·  local: `<pdf_local>`

## Summary
<3-5 sentence neutral summary>

## Quoted Evidence
- §<section>, p.<page>: "<verbatim quote>"
- §<section>, p.<page>: "<verbatim quote>"
- (3–7 entries, each with section + page)

## BibTeX
\`\`\`bibtex
@article{<key>,
  ...
}
\`\`\`

## Open Questions
- <questions raised by this paper for our research>
```

If paywalled, write instead:
```markdown
# <title>

**Status:** PDF unavailable (paywalled).

## PDF Request
- **Title:** <title>
- **Authors:** <authors>
- **DOI:** <doi>
- **Suggested URL:** https://<library-proxy>/<doi>
- Drop PDF at: `inbox/papers/<slug>.pdf`
- Then re-run: `/research --resume <kind:id>`
```

### 6. Persist + verify
```bash
uv run python scripts/kg.py add \
  --type paper \
  --title "<title>" \
  --tags "<comma,tags>" \
  --visibility private \
  --md-path "knowledge/papers/<slug>.md" \
  --extra '{"arxiv_id":"<...>","doi":"<...>","semantic_scholar_id":"<...>","pubmed_id":"<...>","openreview_id":"<...>","year":<int>,"venue":"<...>","authors":[<...>],"pdf_url":"<...>","pdf_local":"<...>","pdf_status":"<ok|needed>"}' \
  --json
```
Then:
```bash
uv run python scripts/kg.py validate-references --check <returned-id> --json
```
If validation fails, REMOVE the row from `nodes.jsonl` (manual sed/edit — `kg.py` is append-only) and surface the failure to the user. Never leave an unverified paper persisted.

### 7. Propose links
After persisting, suggest `/kg-link` candidates: which existing KG concepts/papers/projects this paper should connect to (use `kg-search` to find them).

### 8. Resume mode
`/research --resume <kind:id>` — re-run steps 3-7 for a previously paywalled paper; the inbox check (in `fetch_paper.py`) will find the user's PDF.

## Hard rules summary
- Allowlist only. Refuse to fetch from non-allowlisted domains.
- Quote-or-don't-claim. Section/page on every quote.
- Verify-or-don't-persist. `validate-references` must pass.
- No fabricated ids. No abstract-only summaries.
- Paywall = halt + emit PDF Request, don't guess content.
