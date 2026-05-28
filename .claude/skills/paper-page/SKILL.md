---
name: paper-page
description: Generate a rich, animated HTML deep-dive page for a verified `paper` KG node, reusing the `/visualize` framework. Fixed 8-section arc (PREREQ → WHAT → WHY → HOW → SETUP → RESULTS → CONCLUSIONS → OPEN), a tappable prerequisites grid, and per-section evidence chips where every factual/numeric claim traces to a verbatim quote with a §/p. locator. Refuses unless the paper is API-verified and has a conformant Quoted Evidence block. Extends the existing paper node via `extra.deep_dive_*`; no new node type. Triggers on "paper deep-dive", "deep-dive page", `/paper-page <paper>`.
---

# /paper-page

Generate one self-contained interactive HTML deep-dive for a **verified** `paper` KG node.

## Args
`/paper-page <paper-id-or-title-or-slug>` — resolves the single matching `paper` node in `knowledge/nodes.jsonl` (exact id, then title substring, then md slug). If 0 or >1 match, list candidates and stop.

## Output
- File: `knowledge/papers/_deep-dives/<paper-slug>.html` (committed deliverable — NOT gitignored).
- The existing `paper` node is **extended** (no new node type): `extra.deep_dive_url`, `extra.deep_dive_path`, `extra.deep_dive_generated`, `extra.deep_dive_sections`.
- Reachable at `http://localhost:5500/papers/_deep-dives/<paper-slug>.html` once `/serve` is running, and via the viewer's `Open deep-dive ↗` action.
- `<paper-slug>` = the basename of the node's `md` field with `.md` stripped (so `knowledge/papers/foo.md` → `foo`). Keep the page slug identical to the md slug — never re-kebab the title.

## Refuse-if-unverified gate — RUN THIS FIRST, generate nothing if any check fails

1. **Resolve the node.** Load `knowledge/nodes.jsonl`, find the one `paper` node matching the arg. If none / ambiguous → list and stop (not a refusal, a disambiguation).
2. **Live API verification.**
   ```bash
   uv run python scripts/kg.py validate-references --check <paper-id> --json
   ```
   Must print `"ok": true` with the result's `verified: true`. (This also refreshes the node's cached `extra.verified` block.) If arXiv/Crossref/etc. is transiently rate-limited (`http 429`, read timeout) the check is **inconclusive, not failed** — retry with backoff (e.g. 30–60 s, several attempts). Only a definitive `verified: false` with a real mismatch (low score / 404 / wrong title) is a refusal.
3. **Cached proof present.** The node's `extra.verified` must exist with `score ≥ 0.85` AND a canonical id present in `extra` (one of `arxiv_id` / `doi` / `semantic_scholar_id` / `pubmed_id` / `openreview_id`). This is the same invariant `scripts/kg.py validate` enforces offline.
4. **Conformant Quoted Evidence.** The node's `md` body must contain a `## Quoted Evidence` heading followed by at least 3 entries, each carrying a verbatim quote AND a locator. Accept BOTH forms used by `/research`:
   - blockquote form: `> §<section>, p.<page>: "<verbatim quote>"`
   - bullet form: `- §<section>, p.<page>: "<verbatim quote>"` and the appendix variant `- Appendix <X.Y> <Name>, p.<page>: "<verbatim quote>"`
   The locator regex must find both a section/appendix token and a `p.<N>` page token on the same entry.

If **any** of 2–4 fails (excluding a merely-inconclusive rate-limit on step 2) → **REFUSE**. Print exactly which check failed and tell the user:
> This paper is not deep-dive-ready. Run `/research --resume <kind:id>` (or `/research <topic>`) to acquire the PDF, capture `## Quoted Evidence` with §/p. locators, and pass `validate-references` first.

Do not generate the HTML, do not touch `nodes.jsonl`.

## The 8-section arc (fixed)

Tag every section with its `arc` field, in this exact order — surface the tag in the UI (reuse the `.arc` / `.arc-tag` CSS from the framework):

1. **PREREQ** — prerequisites grid (the new first section; spec below).
2. **WHAT** — what the paper does, zero jargon, one bold one-sentence claim.
3. **WHY** — the problem / gap it addresses; contrast with the familiar thing it is *not*.
4. **HOW** — the core mechanism(s). May be 1–3 HOW sections if the mechanism is multi-part, but the *tag stays* `HOW` and the total page stays 8 sections (fold sub-mechanisms into one HOW section's widget rather than adding sections).
5. **SETUP** — datasets, baselines, model sizes, training config, metrics. Reproducibility-facing.
6. **RESULTS** — the headline numbers. Every number carries n/units and significance, or an explicit "not stated".
7. **CONCLUSIONS** — what the authors claim it means; the bounded takeaway.
8. **OPEN** — open questions / limitations / what this implies for our own research (pull from the md `## Open Questions` if present).

Each section: ≤80 visible words of prose (tooltip text and Evidence-grid quotes do NOT count toward the budget), one SVG widget (viewBox-only), an optional `.anno-grid`, and a per-section **Evidence** `.anno-grid` (spec below). Sections stand alone but compose; tabs jump anywhere.

## PREREQ section — prerequisites grid widget

A tappable chip grid: each chip is a prerequisite term; clicking it reveals its definition. Reuse the framework's existing patterns — do not invent new CSS:
- chips/reveals use the `.anno-grid` + `.reveal` / `.reveal.shown` + `window.reveal(scope, key)` machinery already in the template (tap a chip → `reveal()` shows the matching `.reveal[data-key=...]` definition).
- EVERY prerequisite term is *also* wrapped via the `G(key)` / `DEFS` tooltip helper wherever it appears in prose across the page, so the term is hover/tap-glossable everywhere, not only in the grid.

Sources for prerequisite terms, in priority order:
1. **Linked/tag-matched `concept` nodes.** Search `nodes.jsonl` for `type:"concept"` nodes whose tags overlap the paper's tags or are referenced by the paper. If a relevant concept node exists, OFFER (never auto-create):
   > Want me to `/kg-link <paper-id> related-to <concept-id>`?
   Only the user running `/kg-link` writes the edge. Never write `edges.jsonl` from this skill.
2. **If no concept node exists** (the `concepts/` dir / concept node set may be empty), OFFER instead:
   > No `<term>` concept node exists yet. Want me to `/kg-add` it as a `concept` node?
   Do NOT fabricate a `/kg-link` to a non-existent node, and do NOT auto-add the concept.
3. **The paper's own technical terms** — symbols/operations the paper defines (gloss them in plain words).
4. **Local PDF Background/Preliminaries** — read `extra.pdf_local` with the Read tool; quote definitions with `§/p.` and feed them into the chip definitions and the Evidence grid.

## Evidence rule (Cite-or-Don't-Claim §5, No Hand-Wave §7)

Every factual or numeric statement on the page must trace to a **verbatim quote**, sourced from either:
- the md `## Quoted Evidence` block (parse both blockquote and bullet/appendix forms), OR
- a passage you located yourself in the local PDF (`extra.pdf_local`, read via the Read tool), recording the exact text + section/appendix name + page index.

Rendering requirements:
- Each cited claim shows a visible cite chip: `§<section>, p.<page>` (a `CITE(section, page, quote)` helper that renders a small monospace chip; the verbatim quote is the chip's tooltip via the existing `.gloss`/`.tip` tooltip pattern, OR listed verbatim in that section's Evidence grid).
- Each section carries a per-section **Evidence** `.anno-grid` listing the verbatim quotes used in that section, each with its `§/p.` locator. This makes the page auditable.
- **Stats discipline:** any number must state its n / units / significance, or carry an explicit "not stated in paper" note. If the paper does not report variance/significance, say so — never imply rigor the paper did not claim.
- **No quote + locator ⇒ the claim does not go on the page.** Drop it rather than soften it.

## Path-depth checklist (TOP silent-failure risk)

Deep-dive pages live at `knowledge/papers/_deep-dives/<slug>.html` — that is **two** directory levels below `knowledge/` (`papers/` then `_deep-dives/`), whereas `knowledge/visualizations/<slug>.html` is only one. The framework you lift from uses `../` relative paths that assume one level. You MUST rewrite **all five** of these from `../` to `../../`:

1. favicon link: `<link rel="icon" ... href="../../assets/favicon.png">`
2. apple-touch-icon link: `<link rel="apple-touch-icon" href="../../assets/apple-touch-icon.png">`
3. brand anchor href: `<a class="brand" href="../../viewer/viewer.html">`
4. brand `<img>` src: `<img src="../../assets/favicon.png" alt="">`
5. footer back-to-graph link: `<a href="../../viewer/viewer.html">back to graph</a>`

After generating, grep the file: there must be **zero** `"../assets/`, `"../viewer/` occurrences (only `"../../assets/`, `"../../viewer/`). External deps allowed: Google Fonts only.

## nodes.jsonl mutation procedure

`scripts/kg.py` has **no** node-mutation subcommand (only `add | link | search | validate | validate-references`). Mutate the single target line by hand:

1. Read `knowledge/nodes.jsonl`. Identify the **one** line whose JSON `id` == the paper id.
2. Parse that single line as JSON. Into its `extra` object add (do not remove or reorder existing keys):
   - `"deep_dive_url"`: `"http://localhost:5500/papers/_deep-dives/<slug>.html"`
   - `"deep_dive_path"`: `"knowledge/papers/_deep-dives/<slug>.html"` (repo-relative, host-agnostic — the viewer derives its link from this)
   - `"deep_dive_generated"`: today's date, ISO `YYYY-MM-DD`
   - `"deep_dive_sections"`: `8`
3. Re-serialize that one line as compact JSON (`json.dumps`, default separators — match the existing line style) and write it back **in place**. Leave every other line byte-identical.
4. Hard gate:
   ```bash
   uv run python scripts/kg.py validate --json
   ```
   Must print `"ok": true`. This proves the JSONL is still well-formed and all paper invariants (canonical id, cached `verified` block, conformant Quoted Evidence) still hold. If it fails, revert the line and stop.

> **Out of scope (flagged):** a first-class `kg.py set-extra <id> <json>` mutation subcommand would remove this hand-edit. Intentionally not built here (constraint: no `kg.py` changes).

## Default-private / local-only

- The page does not change the node's `visibility`; it stays whatever it was (papers default `private`).
- The deep-dive is **local-only by design**: `scripts/publish.py` copies each node's own `md` file and only top-level `knowledge/assets/` files — it never copies `knowledge/papers/_deep-dives/`. So the page is reachable on the local `/serve` only and is never published. This is intentional; no `publish.py` change.

## Steps

1. **Resolve + gate.** Resolve the node; run the refuse-if-unverified gate above. On any hard failure → refuse with the exact message and stop.
2. **Read the evidence.** Parse the md `## Quoted Evidence` (both forms). Read `extra.pdf_local` with the Read tool for any additional located passages (esp. PREREQ definitions, SETUP config, RESULTS numbers).
3. **Outline gate.** Draft the 8 sections as `N. [ARC] Title — one-line widget idea` and the PREREQ chip list with its sources (which are concept-node links to OFFER vs. `/kg-add` offers vs. paper-own terms vs. PDF-quoted). Confirm with the user before emitting HTML.
4. **Pick the slug** = md basename without `.md`.
5. **Lift the framework** from `knowledge/visualizations/hopfield-network.html` (a fully worked example of `_template.html`): arc tags, `DEFS`/`G()`, `buildTabs`/`buildSections`/`switchTo`, fixed `.brand`, seeded `rng()`, `const DATA`, tap-to-toggle tooltips, `svg(el, viewBox)`, viewBox-only SVG, ≤80 visible words/step, no external deps except Google Fonts. Write `knowledge/papers/_deep-dives/<slug>.html`.
6. **Apply the path-depth checklist** — rewrite all 5 sites `../` → `../../`. Grep to confirm zero `"../assets/` / `"../viewer/`.
7. **Build sections** with the 8-arc `STEPS` array: prose ≤80 words, `CITE()` chips, per-section Evidence `.anno-grid`, PREREQ grid via `.reveal`/`window.reveal`, every prereq term in `DEFS`/`G()`.
8. **Mutate `nodes.jsonl`** per the procedure; run `kg.py validate --json` as the hard gate.
9. **Offer links, don't write them.** Surface `/kg-link <paper-id> related-to <concept-id>` for any existing related concept node, or `/kg-add` offers for missing concepts. Never touch `edges.jsonl`.
10. **Verify in browser.** Suggest `/serve`; open the URL — 8 tabs switch, tooltips hover+tap, SVG responsive at multiple widths, favicon loads (proves `../../assets/`), KG back-link works (proves `../../viewer/`), no console errors. In the viewer, the paper node shows `Open deep-dive ↗` and its markdown still renders unchanged below.

## Hard rules summary

- Refuse-or-don't-generate: API-verified + cached proof (score ≥ 0.85 + canonical id) + conformant `## Quoted Evidence`, else refuse and point to `/research`. Transient rate-limit ≠ refusal.
- Quote-or-don't-claim: every factual/numeric claim has a verbatim quote + visible `§/p.` chip + per-section Evidence grid. No quote ⇒ off the page.
- No hand-wave on stats: n/units/significance or explicit "not stated".
- No new node type; no changes to `kg.py` / `publish.py` / `_template.html` / `.gitignore` / any CSS file. Extend via `extra.deep_dive_*` only.
- Path-depth: all 5 `../` → `../../` sites; external deps = Google Fonts only.
- nodes.jsonl: single-line in-place `extra` edit, then `kg.py validate --json` ok=true as a hard gate. Other lines byte-identical.
- Never auto-write `edges.jsonl` — only OFFER `/kg-link`; OFFER `/kg-add` for missing concepts; never fabricate ids or quotes.
- Default-private, local-only deep-dive (not published) — by design.
