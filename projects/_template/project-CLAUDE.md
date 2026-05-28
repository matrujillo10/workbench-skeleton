# Project: {{project}}

This project lives under `workbench/projects/{{project}}/`. The workbench root `CLAUDE.md` applies to all work here. Add project-specific rules below.

## Workbench Inheritance

This project inherits the workbench's 10 principles (see `../../CLAUDE.md`):
- Think Before Coding · Simplicity First · Surgical Changes · Goal-Driven Execution
- Cite-or-Don't-Claim · Verify-References-Deterministically · No-Hand-Wave-on-Stats · Reproducibility-by-Default
- Proactively-Offer-`/kg-add` · Default-Private-Explicit-Public

The knowledge graph at `../../knowledge/` is shared across projects. Use `/kg-search` to find prior work before duplicating; use `/kg-add` to register new insights from this project.

## Project Context

- **Research question:** _(fill in)_
- **Hypothesis:** _(fill in)_
- **Status:** _(prototyping | running experiments | writing paper | published | archived)_
- **KG node:** `project-<yyyymmdd>-{{project}}` — register with `/kg-add` on first commit.
- **Linked papers:** _(use `/kg-link` to attach)_
- **Linked concepts:** _(use `/kg-link` to attach)_

## Project-Specific Rules

_(Add below — overrides workbench defaults only when explicitly needed.)_

## Layout

- `src/{{project}}/` — package code.
- `tests/` — pytest suite.
- `experiments/` — one subdir per experiment, with config + logs + results.
- `paper/main.md` — manuscript draft.
- `research/papers.md` — quick refs to KG paper nodes used here.
- `data/` — datasets (gitignored if large; document provenance).
