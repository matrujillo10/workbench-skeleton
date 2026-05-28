# Maintaining a private workbench against the public skeleton

This file is for people who run a **private data workbench** and also want to
pull improvements from — or contribute back to — the public **skeleton**
(`workbench-skeleton`). If you just forked the template to use it, you can ignore
this.

## The two layers

```
PUBLIC  workbench-skeleton   = control plane (scripts, skills, viewer, template,
                               CI, docs) + a tiny demo graph. Clean history.
PRIVATE your workbench        = your real knowledge graph + the same control
                               plane. Tracks the skeleton as the `upstream` remote.
```

The skeleton is the **source of truth for infrastructure**. Your private repo is
the source of truth for **your data**. They share control-plane file paths, so we
keep data from colliding with the skeleton's demo seed using a merge driver.

## One-time setup (private repo)

```bash
# 1. point at the public skeleton
git remote add upstream git@github.com:<you>/workbench-skeleton.git

# 2. protect your data files: a `merge=ours` driver keeps YOUR version of the
#    graph index + bodies whenever you merge infra updates.
git config merge.ours.driver true        # registers the no-op driver locally

# (.gitattributes in this repo already maps the data paths to merge=ours)

# 3. first sync — histories are unrelated (skeleton is a fresh clean repo)
git fetch upstream
git merge upstream/main --allow-unrelated-histories

# 4. the merge pulls in the skeleton's demo nodes. Drop them once:
git rm -f knowledge/concepts/_example-* knowledge/visualizations/_example-* 2>/dev/null || true
#    (your real nodes.jsonl/edges.jsonl are untouched — merge=ours kept them.)
git commit -m "chore: drop skeleton demo seed"
```

## Day-to-day

| Goal | Commands |
|---|---|
| **Get infra updates** | `git fetch upstream && git merge upstream/main` — `merge=ours` keeps your data; demo bodies stay deleted. |
| **Do research / data work** | Commit to your private `main` as normal. Data never reaches the skeleton (you don't push your `main` there). |
| **Ship an infra improvement** | Branch off `upstream/main`, make the change, push the branch to the skeleton, open a PR there, merge it, then `git merge upstream/main` back into private. |
| **Absorb a community PR** | It merges on the skeleton; pull it down with the "get infra updates" step. |

### The one discipline that avoids conflicts

Author infra changes **against `upstream/main`**, not inline on your private
`main`. If you edit the *same* control-plane file both in your private `main` and
on the skeleton, that one file will conflict on the next merge — resolve it the
normal way and move on. Data files never conflict (merge=ours).

## What's a "data path"?

The `.gitattributes` entries marked `merge=ours`:

```
knowledge/nodes.jsonl
knowledge/edges.jsonl
knowledge/concepts/**
knowledge/papers/**
knowledge/visualizations/**
knowledge/projects/**
knowledge/podcasts/**
knowledge/assets/**
```

Everything else (scripts, skills, viewer, template, CI, docs) merges normally so
you actually receive upstream improvements.
