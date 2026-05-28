---
name: kg-publish
description: Build a sanitized public/ static site from the workbench knowledge graph. Filters nodes to visibility=public, strips `<!-- private -->` blocks from markdown, runs PII/secret scans before AND after build, renders an index page from public/profile.yaml, and copies the viewer for KG navigation. Use when user wants to update their public personal page. Triggers on "publish KG", "build public site", `/kg-publish`.
---

# /kg-publish

Build the sanitized public site at `workbench/public/` for deployment to GitHub Pages, Vercel, Netlify, etc.

## Pre-requisites
- `public/profile.yaml` must exist (copy from `public/profile.example.yaml` and fill in). Author identity is explicitly authored, never auto-extracted from git config or `.env`.
- At least one node in `knowledge/nodes.jsonl` must have `visibility: "public"`.

## Steps
1. Confirm prerequisites. If `public/profile.yaml` missing, prompt user to create it from the example.
2. Run:
   ```bash
   uv run python scripts/publish.py
   ```
   The script will, in order:
   - validate KG (structural + deterministic reference check)
   - scan source body files of all public nodes for PII/secrets — abort on hit
   - filter nodes/edges to visibility=public (edges only if both endpoints public)
   - copy body markdown to `public/<type>s/`, stripping `<!-- private -->...<!-- /private -->` blocks
   - rebuild `public/data/{nodes,edges}.jsonl`
   - copy `knowledge/viewer/` to `public/graph/` (patched to read from `../data/`)
   - render `public/index.html` from `profile.yaml`
   - re-scan `public/` for secrets — abort on hit
3. Surface the summary line ("public/ built. X nodes, Y edges").
4. Suggest a deploy path (gh-pages branch, Vercel, etc.) but DO NOT push automatically — user owns the deploy step.

## Hard rules
- **Never publish a node without explicit `visibility: "public"`.** Default-private.
- **Never override the secret-scan abort.** If the scan fires, surface every finding's file:line, ask user to fix or allowlist (e.g. add their public email to `profile.yaml::public_emails`), then re-run.
- **Never include content from `inbox/` or `knowledge/papers/_pdfs/`.** Those are explicitly excluded.
- **Never auto-deploy.** Building `public/` is local; publishing is the user's call.

## Common fix flows
- "I want to publish a paper note" → edit the row in `knowledge/nodes.jsonl` to set `"visibility":"public"`, ensure no private content remains in the md (or wrap with `<!-- private -->` blocks), re-run `/kg-publish`.
- "Scan flagged my email" → add the email to `profile.yaml::public_emails` if it's intentionally published; otherwise remove it from the md.
- "Scan flagged an API key" → DO NOT add to allowlist. Rotate the key, remove it from the md (and git history if already committed via `git filter-repo`), re-run.
