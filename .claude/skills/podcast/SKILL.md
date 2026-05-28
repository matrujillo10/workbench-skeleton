---
name: podcast
description: Generate a narrated audio lecture/tutorial for a concept or KG node, following the same pedagogical arc as /visualize (WHAT→WHY→HOW→SO-WHAT). Single-narrator or two-host dialogue. Commits a script + manifest; audio is regenerated deterministically into a gitignored dir. Composable — /visualize can call it to add an audio companion. Triggers on "podcast X", "narrate X", "audio explainer", `/podcast <topic>`.
---

# /podcast

Generate a narrated audio lecture for a concept (or an existing KG node),
following the same arc as `/visualize`: **WHAT → WHY → HOW×k → SO-WHAT**.
Composable: `/visualize` Step 9 may invoke this to give a viz page an audio
companion. Also usable standalone.

## Inputs

`/podcast <topic-or-node> [--mode single|dialogue] [--voice <id>] [--from-viz <viz-node-id>]`

- `<topic-or-node>` — a topic string, or an existing KG node id to narrate.
- `--mode single` (default) — one narrator voice reading prose.
- `--mode dialogue` — two-host (HOST + LEARNER) conversational form.
- `--voice <id>` — narrator voice id (single mode); overrides the default.
- `--from-viz <viz-node-id>` — derive the slug, title, arc, and parent node
  from an existing visualization node so the podcast mirrors that viz's arc.

## Outputs

- `knowledge/podcasts/<slug>.script.md` — **committed** spoken script.
- `knowledge/podcasts/<slug>.manifest.json` — **committed** render manifest.
- `knowledge/assets/podcast-<slug>.mp3` — **gitignored** rendered audio
  (flat name → `publish.py`'s top-level-only assets copy carries it
  unchanged when the parent node is public).

Script + manifest are committed; audio is not. Audio is regenerated
deterministically from them — see Hard rules.

## Script form

`<slug>.script.md` uses `## [ARC] Title` headings, one per arc step,
mirroring the `/visualize` outline (ARC ∈ {WHAT, WHY, HOW, SO-WHAT}).
The headings chapter the on-page transcript only — they are NOT spoken.

**single mode** — prose paragraphs under each heading; all read by the
narrator voice:

```markdown
## [WHAT] Associative memory in one sentence

Imagine recalling a whole song from just three notes. ...

## [WHY] Why content-addressable beats index lookup

...
```

**dialogue mode** — `**HOST:**` / `**LEARNER:**` lines; each line is
spoken by its respective voice, concatenated into one continuous track:

```markdown
## [WHAT] Associative memory in one sentence

**HOST:** Picture humming three notes and the whole song comes back.
**LEARNER:** So the content itself is the address?
**HOST:** Exactly — that's content-addressable memory.
```

## Steps

1. **Outline gate.** Draft 4–9 arc steps as `N. [ARC] Title — one-line
   beat`. ARC ∈ {WHAT, WHY, HOW, SO-WHAT}; sequence must be
   WHAT → WHY → HOW×k → SO-WHAT. If `--from-viz <id>` was given, lift the
   outline from that viz's steps. Confirm with the user before writing.
2. Pick the slug: kebab-case of the topic (or reuse the viz slug with
   `--from-viz`).
3. Write `knowledge/podcasts/<slug>.script.md` with `## [ARC] Title`
   headings, in single or dialogue form per `--mode`. Keep each step
   tight; the audio carries the explanation. Cite-or-don't-claim still
   applies — any paper fact needs the paper as a KG node.
4. Write `knowledge/podcasts/<slug>.manifest.json` with this exact schema:
   ```json
   {
     "schema": "podcast/v1",
     "slug": "<slug>",
     "title": "<title>",
     "mode": "single",
     "engine": "openai",
     "model": "gpt-4o-mini-tts",
     "voices": { "narrator": "alloy", "host": "alloy", "learner": "verse" },
     "format": "mp3",
     "params": { "speed": 1.0 },
     "seed": 0,
     "script_path": "knowledge/podcasts/<slug>.script.md",
     "script_sha256": null,
     "render_key": null,
     "audio_path": "knowledge/assets/podcast-<slug>.mp3",
     "audio_sha256": null,
     "duration_sec": null,
     "generated_at": null,
     "regen_cmd": "uv run python scripts/tts.py render --manifest knowledge/podcasts/<slug>.manifest.json",
     "parent_node": "<kg-node-id-or-null>",
     "arc_steps": ["WHAT", "WHY", "HOW", "SO-WHAT"]
   }
   ```
   `script_sha256`, `render_key`, `audio_sha256`, `duration_sec`,
   `generated_at` are filled by `render` (provenance, not gates). A real
   `render` ALSO writes a `chapters` array — one entry per spoken segment,
   `{ "idx": int, "arc": "<ARC tag or ''>", "text": "<spoken text>",
   "start": <sec>, "dur": <sec> }`, cumulative `start`, durations parsed
   from each segment's own MP3 frames (no extra dependency, no extra API
   call). `chapters` is derived provenance only: it is NOT in `render_key`
   and is recomputed on every real render (`--force` refreshes it; an
   unchanged `render_key` still SKIPs and leaves it as-is). It powers the
   OPTIONAL, default-OFF synced "Transcript" toggle on the viz page (see
   `/visualize` Step 9). Do not author `chapters` by hand — render fills it.
5. Render the audio:
   ```bash
   uv run python scripts/tts.py render --manifest knowledge/podcasts/<slug>.manifest.json
   ```
   Re-running prints `SKIP (up to date)` with no API call. Use `--force`
   to re-render after a voice/model change; `--check` reports regen-need
   without an API call (exit 0 = current, exit 3 = stale).
6. **Offer KG attachment.** A podcast is an *attribute of an explainer*,
   not a graph entity — there is NO new node type and NO `kg.py` change.
   Proactively offer: *"Want me to `/kg-add` this / attach
   `extra.podcast` to <parent_node>?"* When attaching to an existing viz
   node, fold `extra.podcast` into that node's existing `kg.py add
   --extra` JSON (do not add a `kg.py` mutation path):
   ```json
   "podcast": {
     "audio_url": "http://localhost:5500/assets/podcast-<slug>.mp3",
     "audio_path": "knowledge/assets/podcast-<slug>.mp3",
     "script_path": "knowledge/podcasts/<slug>.script.md",
     "manifest_path": "knowledge/podcasts/<slug>.manifest.json",
     "mode": "single"
   }
   ```

## Hard rules

1. **Pedagogical arc mirrors `/visualize`.** WHAT → WHY → HOW×k →
   SO-WHAT. Never open on mechanism. Tag every step `## [ARC] Title`.
2. **Committed: script + manifest. Gitignored: audio.** `.gitignore`
   carries `knowledge/assets/podcast-*.mp3`; never commit the `.mp3`.
3. **Idempotent regen, not bit-reproducibility.** TTS output is NOT
   bit-identical across engine/model versions. Determinism here =
   idempotent-skip keyed by `render_key` (sha256(script) combined with
   canonical-json of the render params). The manifest pins engine,
   model, voices, format, params, seed + the exact `regen_cmd`; `uv.lock`
   pins the `openai` SDK.
4. **API key is env-only.** `OPENAI_API_KEY` is read from the environment
   only, never written to the manifest, script, or any tracked file. A
   gitignored repo-root `.env` (copy from `.env.example`) is auto-loaded
   by `scripts/tts.py`; a real exported env var always takes precedence.
   Missing key fails a *real* render with a clear message; `--check` and
   idempotent skips work without a key.
5. **No new KG node type. No `kg.py` / `publish.py` changes.** Attach via
   `extra.podcast` on the parent (viz/concept) node. Audio file is
   flat-named `knowledge/assets/podcast-<slug>.mp3` so `publish.py`'s
   top-level-only assets copy carries it unchanged.
6. **Default-private.** The podcast inherits the parent node's
   visibility. Audio reaches `public/` only when the parent node is
   explicitly `visibility: public`.
7. **Engine-abstracted.** `scripts/tts.py` exposes a `TTSEngine` protocol
   and `ENGINES` registry. A future local engine (e.g. Kokoro) is a new
   class — no skill change.
8. **Cite-or-don't-claim still applies.** Any factual/numeric claim from
   a paper requires that paper to exist as a KG node.

## Anti-patterns to avoid

- Committing the `.mp3` (it is regenerated; gitignored on purpose).
- Writing the API key to any tracked file (a gitignored `.env` is the
  only allowed on-disk location; never commit it).
- Opening on mechanism / skipping the WHAT step.
- Adding a new KG node type or editing `kg.py` / `publish.py`.
- Calling the TTS API on every run — render skips when up to date.
