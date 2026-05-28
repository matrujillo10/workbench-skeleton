# Welcome to your Workbench

This is a **demo node**. It exists so the graph viewer isn't empty on a fresh
clone. Read it, then delete the three `example-*` nodes (this one,
`example-kg-basics`, `example-viz-demo`) once you've added your own.

## What this repo is

A single, persistent home for a research program: papers you've read, concepts
you understand, projects you're building, and visualizations that explain them —
all wired into one navigable **knowledge graph**. Every artifact becomes a node;
relationships between them become edges.

## The loop

1. **Research** a topic — `/research <topic>` does a source-verified literature
   search and registers each paper as a node.
2. **Understand** it — `/visualize <concept>` builds an interactive explainer;
   `/podcast <concept>` narrates one.
3. **Connect** it — `/kg-add` saves a concept/insight; `/kg-link` relates two
   existing nodes.
4. **Build** on it — `/new-project <name>` scaffolds a reproducible experiment.
5. **Share** it — mark nodes `public`, then `/kg-publish` builds a sanitized
   static site.

## First steps

```bash
uv sync                                # install deps (uses uv)
git config core.hooksPath .githooks    # enable the PII/secret pre-commit scan
```

Then in Claude Code, run `/serve` and open
<http://localhost:5500/viewer/viewer.html> to explore this graph. Click a node
to read its body in the side panel.

See `CLAUDE.md` for the engineering and research principles this workbench
follows, and `README.md` for the full command reference.
