---
name: visualize
description: Generate a Brilliant.org-style interactive HTML explainer for a concept, paper, or system. Single self-contained file, scroll/tab through 4-15 steps following a WHAT→WHY→HOW→SO-WHAT arc, with SVG widgets, jargon tooltips, click-to-reveal, and minimal prose. Prereq building blocks (vectors, dot product, softmax, etc.) get their own foundation steps before the mechanism uses them. Uses relative/viewBox coordinates only (no hardcoded pixels) and registers the output as a KG visualization node. Triggers on "visualize X", "explain visually", `/visualize <topic>`.
---

# /visualize

Generate a single, self-contained interactive HTML explainer per topic.

## Output
- File: `knowledge/visualizations/<topic-slug>.html`
- KG node: type=`visualization`, auto-`/kg-link visualizes` to any cited concept/paper nodes.
- Reachable at `http://localhost:5500/visualizations/<topic-slug>.html` once `/serve` is running.

## Pattern source
Lift the proven patterns from `knowledge/visualizations/_template.html`:
- **non-sticky** tab nav at top with pill-style step buttons (do NOT use `position: sticky` or `position: fixed` on `nav.tabs` — it covers content while scrolling and the user has explicitly disliked it),
- one `<section>` per step with badge, prose (≤80 words), SVG widget, optional anno-grid, Prev/Next controls,
- CSS variables for theme (already defined in template),
- fade-in animations on section switch (CSS keyframes already in template),
- `reveal()` helper for click-to-reveal,
- `svg(el, viewBox)` helper that creates a responsive SVG canvas.

## Hard rules
1. **No hardcoded pixel positions.** All SVG coords use the `viewBox` system (e.g. `0 0 100 60`), and HTML widths use `%` or `clamp(...)`. The viewer renders correctly at any screen size.
2. **No inline mega-data.** If a widget needs more than ~50 nodes/edges, store them in a `const DATA = [...]` block at the top of `<script>`, not buried mid-DOM.
3. **Minimal prose, max visualization.** Each step's prose is ≤80 words; the widget should do the explaining.
4. **Steps stand alone but compose.** A user landing on step 4 should still understand it; tabs let them jump anywhere.
5. **No external runtime deps except Google Fonts.** D3 is allowed only if a widget truly needs force layout (rare); otherwise plain SVG + JS.
6. **Cite-or-don't-claim still applies.** Any factual claim from a paper needs the paper to exist as a KG node (link with `/kg-link visualizes <viz-id> <paper-id>` after).
7. **Pedagogical arc: WHAT → WHY → HOW → SO-WHAT.** Never open on mechanism. Step 1 = **WHAT**: zero jargon, one relatable everyday instance/analogy, and a single bold one-sentence definition. Step 2 = **WHY**: the problem it solves / where it sits, contrasted with the familiar thing it is *not*. Middle steps = **HOW**: one mechanism each. Final step = **SO-WHAT**: the implication or modern payoff. Every new symbol gets a plain-word gloss the first time it appears (`s_i = a switch, +1 or −1`). Tag each step with its arc phase (`arc: "WHAT"` …) and surface it in the UI.
8. **Jargon gets its own tooltip — and so does every symbol.** Any technical term a newcomer wouldn't know (e.g. *Lyapunov*, *associative memory*, *attractor*) is wrapped in an inline hover/tap tooltip carrying its definition — not merely defined once in prose. **This rule extends to every single-letter symbol, abbreviation, and variable that appears in a formula, equation, complexity expression, or annotation** — `n`, `d`, `d_model`, `d_k`, `h`, `N`, `β`, `α`, `√d_k`, `O(n²·d)`, `softmax(QKᵀ/√d_k)V`, etc. If it's named in math, it must be defined where it's used; the reader should never have to guess what a letter stands for. Keep definitions in a single `const DEFS = {…}` map and a `G(key)` helper so they're reusable and consistent; wire tap-to-toggle for touch. Annotations bodies — not just `prose` — must use backtick template literals when interpolating `${G(...)}`. This is separate from the ≤80-word visible-prose budget (tooltip text doesn't count toward it).
9. **Foundation steps for prereq building blocks.** A tooltip gloss tells the reader what a symbol *is called*; it does not give them an intuition for what it *does*. When the topic depends on building blocks the audience may not already own — e.g. *vector*, *dot product*, *softmax*, *projection matrix*, *outer product*, *gradient*, *convolution*, *probability distribution* — allocate **one full HOW step per block, BEFORE any mechanism step that combines them**. Each foundation step must (a) introduce the block with a relatable instance, (b) carry a widget that makes the block tangible (sliders, animations, click-to-reveal — not a static diagram), and (c) end with a one-line bridge to where the block reappears later (e.g. "this scalar is the attention score in step N"). Self-test before locking the outline: for every symbol introduced in a HOW step, ask "could a smart non-expert reader land on this step cold and follow the widget?" — if no, the symbol's building block belongs as its own earlier step. These foundation steps count as HOW (each *is* a mechanism: embedding, similarity, projection) and so satisfy rule 7's arc order.
10. **Search KG before building (dup-check).** Before the outline gate, run `uv run python scripts/kg.py search "<topic>" --fuzzy --json` and inspect the top ~5 hits. Substring-only is NOT sufficient — a topic like "self attention" may not literally appear in any title even though `Attention (Transformers)` covers it. Report any `concept`, `paper`, or `visualization` node whose title or tags overlap the topic to the user, and branch:
    - (a) An existing `visualization` already covers the topic → propose extending it (re-edit the file + bump `extra.steps`) or rebuilding it rather than creating a duplicate. Never silently create a second viz on the same topic.
    - (b) Existing `concept` / `paper` nodes are clear prerequisites or extensions → list them; they will be auto-wired at registration (Steps 8–9) via `extra.topics` + `/kg-link visualizes`. Inform the user so the outline can reference them rather than re-explain.
    - (c) No overlap → proceed.
    Surface the raw search hits (quoted titles + ids) before deciding, so the user can override your interpretation.
11. **Adaptive depth/audience clarification.** Before the outline gate, decide whether the user's trigger phrase already specifies depth, audience, or length. Look for explicit cues: *"for a beginner"*, *"for an expert"*, *"assume X is owned"*, *"tight N steps"*, *"deep dive"*, *"ground-up"*, *"foundations"*, *"mechanism only"*, *"RTFM"*, *"quick"*, *"thorough"*. If at least one cue is present, **skip** the question and pick the matching preset. Otherwise call `AskUserQuestion` once with these three presets:
    - **Foundations-first** (assumes beginner) — apply rule 9 fully: one HOW step per prereq building block before any mechanism step. Aim 10–14 steps.
    - **Standard** (assumes intermediate) — light prereq glosses via tooltips, 6–9 steps focused on mechanism + payoff.
    - **Mechanism-only** (assumes expert / RTFM) — no foundation steps, dense walk through the math, 4–6 steps.
    Mark the most plausible preset as **(Recommended)** based on the trigger phrase + the KG dup-check from rule 10 (e.g. if foundation concept nodes already exist as stubs, foundations-first is likely overkill). Hand the chosen preset into the outline gate; the outline's step count and foundation-step inclusion must match the preset.
12. **Post-build visual QA via chrome-devtools MCP.** After the file is written and the node is registered (Steps 8–9), run the Visual QA loop (new Step 10). If `/serve` is reachable at `http://localhost:5500`, QA is **mandatory** — the success summary to the user must wait until either (a) all viz steps pass or (b) the 3-iteration cap is hit and any remaining issues are surfaced with screenshots + the bbox report. If `/serve` is not reachable, QA is **soft-skipped** with an explicit one-line notice: _"⚠ /serve not running — visual QA skipped; run `/serve` and ask me to re-verify."_ The QA loop has two halves:
    - **Deterministic geometry check** (the `GEOMETRY_CHECK` snippet below, evaluated in-page via `mcp__chrome-devtools__evaluate_script`) — flags any `<rect>`/`<text>` whose bbox falls outside the SVG `viewBox`, and any `<text>` that overlaps a sibling rect/text by > 25 % of the smaller bbox area. Catches off-canvas content and label↔bar collisions.
    - **Screenshot eyeball** (`mcp__chrome-devtools__take_screenshot`) — catches what bbox math misses: label legibility, color contrast, animation jank, content that's technically in-bounds but visually crowded.
    Widgets with stages/sliders/toggles (e.g. step-button controls) must be **driven to each interactive state** before the check — `mcp__chrome-devtools__click`/`evaluate_script` to advance the stage, then re-run the check. Initial draw alone hides the very bugs the QA exists for (witness: the original step 7 bug only surfaced at stage 3).

## Steps
1. **KG dup-check (rule 10).** Run:
   ```bash
   uv run python scripts/kg.py search "<topic>" --fuzzy --json
   ```
   Inspect the top hits. Report any matching `visualization`, `concept`, or `paper` to the user. If a viz already covers the topic, propose extending/rebuilding it instead of creating a duplicate. If concept/paper stubs exist, plan to wire them in at Steps 8–9. If nothing overlaps, proceed.
2. **Depth clarification (rule 11).** Scan the trigger phrase for depth cues (*"for beginner"*, *"tight 5 steps"*, *"mechanism only"*, etc.). If a cue is present, pick the matching preset (foundations-first / standard / mechanism-only) silently. Otherwise call `AskUserQuestion` once with the three presets, marking the most plausible as **(Recommended)**. The chosen preset constrains the outline (step count + whether foundation steps are mandatory).
3. **Outline gate.** Draft 4–15 steps and present each as `N. [ARC] Title — one-line widget idea`, where ARC ∈ {WHAT, WHY, HOW, SO-WHAT}. The sequence must start WHAT, then WHY, then HOW×k, then SO-WHAT. For prereq-heavy topics (or when the depth preset is foundations-first), place foundation HOW steps (rule 9) immediately after WHY and before any mechanism step that uses them. Reference any KG nodes from Step 1 so the user can see what will be linked vs re-explained. Confirm this arc-tagged outline with the user before generating any HTML.
4. Pick the slug: kebab-case of the topic.
5. Copy `_template.html` to `<slug>.html`:
   ```bash
   cp knowledge/visualizations/_template.html "knowledge/visualizations/<slug>.html"
   ```
6. Substitute `{{TITLE}}`, `{{SUBTITLE}}`, `{{TOPIC_SLUG}}` placeholders.
7. Replace the empty `const STEPS = [...]` with the real step array. Each step shape:
   ```js
   {
     id: "kebab",
     title: "Short title",
     arc: "WHAT",   // WHAT | WHY | HOW | SO-WHAT  (rule 7)
     prose: "<p>≤80 visible words. <code>inline</code> ok. Wrap jargon as ${G('term')} (rule 8). Cite specifics; don't hand-wave.</p>",
     widget: (el) => {
       const s = svg(el, "0 0 100 60");
       // build SVG with viewBox-relative coords
     },
     annotations: [   // optional grid below widget
       { label: "key idea", body: "one line", kind: "green" },
     ],
   }
   ```
8. Register in KG:
   ```bash
   uv run python scripts/kg.py add \
     --type visualization \
     --title "<title>" \
     --tags "<comma-tags>" \
     --visibility private \
     --md-path "knowledge/visualizations/<slug>.html" \
     --extra '{"viz_url":"http://localhost:5500/visualizations/<slug>.html","topics":[<related concept/paper ids>]}' \
     --json
   ```
   _(yes, the `md` field can point at the HTML — viewer treats non-`.md` files as raw embeds.)_
9. For each `topics` id (including everything surfaced in Step 1), link:
   ```bash
   uv run python scripts/kg.py link <viz-node-id> visualizes <concept-or-paper-id>
   ```
10. **Visual QA loop via chrome-devtools MCP (rule 12).** Required if `/serve` is up.
    a. `mcp__chrome-devtools__list_pages` — confirm browser reachable. If the call returns `"browser already running"` for `~/.cache/chrome-devtools-mcp/chrome-profile`, an orphan Chrome is locking that profile; run `pkill -f 'chrome-devtools-mcp/chrome-profile'` (project-local `.claude/settings.local.json` may allow it without prompting) and retry.
    b. `mcp__chrome-devtools__navigate_page` → `http://localhost:5500/visualizations/<slug>.html`. If that fails (HTTP/connection), `/serve` is down → soft-skip and notify the user.
    c. `mcp__chrome-devtools__wait_for` on a known string from step 1 (e.g. its `title`).
    d. `mcp__chrome-devtools__list_console_messages` — any `error` or `warn` is a QA failure for the whole viz; record it.
    e. For each tab i in 0..STEPS.length-1:
        - `mcp__chrome-devtools__take_snapshot` once at the top of the loop to get tab uids (re-snapshot only after a major DOM change).
        - `mcp__chrome-devtools__click` the matching tab button.
        - `mcp__chrome-devtools__evaluate_script` to confirm `.section.active` `data-step === String(i)`.
        - **Drive every interactive widget state** (stage buttons, sliders at min/mid/max, chip toggles, head selectors, etc.) — re-`evaluate_script` the `GEOMETRY_CHECK` after EACH state change. Widgets with `Stage›` / `Step›` buttons MUST be advanced to their final state at least once.
        - `mcp__chrome-devtools__take_screenshot` (saved under `.qa/<slug>-stepNN[-stageM].png`, repo-relative path; create `.qa/` if missing).
        - Eyeball the screenshot: any text bleeding outside `widget` border, overlapping labels, illegible color, weird animation residue? Record findings.
    f. If any step has `GEOMETRY_CHECK` overflows / overlaps > 0 OR eyeball-failed, edit the widget code in `knowledge/visualizations/<slug>.html` and save. `/serve` livereload auto-reloads the page. Re-run from the first failing step. **Cap: 3 fix-then-re-verify iterations per viz.** After cap, surface remaining issues to the user with screenshots + bbox JSON.
    g. Per-step pass/fail summary in the final success message. Only on all-pass send the "done" message.

    **GEOMETRY_CHECK snippet** (paste verbatim into `evaluate_script`):
    ```js
    () => {
      const sec = document.querySelector("main#sections .section.active");
      if (!sec) return { error: "no active section" };
      const results = [];
      for (const svg of sec.querySelectorAll("svg")) {
        const vb = svg.viewBox.baseVal;
        const VB = { x: vb.x, y: vb.y, w: vb.width, h: vb.height };
        const els = Array.from(svg.querySelectorAll("rect, text"))
          .map(e => ({ el: e, tag: e.tagName.toLowerCase(), b: e.getBBox() }));
        const overflows = els.filter(({ b }) =>
          b.x < VB.x - 0.5 || b.y < VB.y - 0.5 ||
          b.x + b.width > VB.x + VB.w + 0.5 ||
          b.y + b.height > VB.y + VB.h + 0.5
        ).map(({ tag, b, el }) => ({
          tag, text: (el.textContent || "").slice(0, 25),
          y: +b.y.toFixed(1), bottom: +(b.y + b.height).toFixed(1),
        }));
        const overlaps = [];
        const texts = els.filter(e => e.tag === "text");
        for (const t of texts) for (const o of els) {
          if (o.el === t.el) continue;
          // Skip the chip pattern: a text intentionally rendered inside a
          // framing rect (e.g. "sum = 33.27" inside its bordered chip).
          // If the rect fully contains the text bbox, this is by design.
          if (o.tag === "rect" &&
              o.b.x - 0.3 <= t.b.x &&
              o.b.y - 0.3 <= t.b.y &&
              o.b.x + o.b.width  + 0.3 >= t.b.x + t.b.width &&
              o.b.y + o.b.height + 0.3 >= t.b.y + t.b.height) continue;
          const ix = Math.max(0, Math.min(t.b.x + t.b.width,  o.b.x + o.b.width)  - Math.max(t.b.x, o.b.x));
          const iy = Math.max(0, Math.min(t.b.y + t.b.height, o.b.y + o.b.height) - Math.max(t.b.y, o.b.y));
          const inter = ix * iy;
          const smaller = Math.min(t.b.width * t.b.height, o.b.width * o.b.height) || 1;
          if (inter / smaller > 0.25) overlaps.push({
            text: (t.el.textContent || "").slice(0, 25), other: o.tag,
            otherText: (o.el.textContent || "").slice(0, 25) || null,
            ratio: +(inter / smaller).toFixed(2),
          });
        }
        results.push({ viewBox: VB, totalEls: els.length, overflowCount: overflows.length, overflows, overlapCount: overlaps.length, overlapSample: overlaps.slice(0, 8) });
      }
      return results;
    }
    ```

11. Test in browser (manual): open the URL, verify all steps load without console errors, tabs switch, widgets render. If `/serve` isn't running, suggest `/serve` first. (Mostly redundant with Step 10 when QA ran; keep as fallback for soft-skip path.)
12. **Audio companion (optional, user-offered).** After the viz HTML + KG node exist, proactively ask: _"Want a narrated audio companion for this viz? I can `/podcast --from-viz <viz-id>` so it mirrors this arc."_ If yes:
   - Invoke `/podcast --from-viz <viz-node-id>` (it reuses this viz's slug and WHAT→WHY→HOW→SO-WHAT arc, writes the committed `<slug>.script.md` + `<slug>.manifest.json`, and renders the gitignored audio).
   - Fold the resulting `extra.podcast` object into the **existing** `extra` JSON passed to the Step 8 `kg.py add` call — i.e. include `"podcast": {...}` alongside `viz_url`/`topics`. Do **not** add a `kg.py` mutation path; if the node was already added, re-run is not needed — the viewer reads `extra.podcast` and the dormant `_template.html` hook plays it once `PODCAST` is set.
   - Set `const PODCAST = {src:"../assets/podcast-<slug>.mp3", title:"<title>", mode:"<single|dialogue>", manifest:"knowledge/podcasts/<slug>.manifest.json"};` in the generated `<slug>.html` so the dormant `buildPodcast()` injects the player bar.
   - Also copy the rendered manifest's `chapters` array verbatim into that object as `chapters: [...]` (each `{idx, arc, text, start, dur}`). This enables an OPTIONAL, **default-OFF** synced "Transcript" toggle in the player: turning it on reveals a karaoke transcript that highlights the active chapter on `<audio>` `timeupdate`, gently auto-scrolls it into view, and lets a click on any line seek to its `start`. Omitting `chapters` (older podcasts without timings) simply shows no toggle — the player is unchanged. The toggle and panel are theme-matched, dependency-free, and keyboard-accessible.
   This step is skipped silently if the user declines — zero behavior change to the viz otherwise (`PODCAST=null` ⇒ byte-identical layout; absent `chapters` ⇒ player identical to before, no toggle).

## Anti-patterns to avoid
- Pixel-hardcoded `<rect x="310" y="130">` — use viewBox % values like `<rect x="40" y="30">`.
- Bilingual duplication — single-language only (English) unless user requests.
- 1000-line inline data dumps — extract or paginate.
- Per-section bespoke JS functions duplicated 8x — write helpers, call them.
- Opening on mechanism / jargon wall — step 1 must be WHAT, zero jargon (rule 7).
- Jargon defined once in prose and never again — wrap it in a tooltip instead (rule 8).
- **Naked symbols in formulas or Big-O.** Writing `O(n²·d)`, `softmax(QKᵀ/√d_k)V`, `h = 8`, `N = 6`, `β`, etc. without defining each letter on the spot (via a `${G(...)}` tooltip or inline gloss). Reader should never have to scroll back to guess what a variable means (rule 8).
- **`${G(...)}` inside a double-quoted annotation body.** Annotation `body` strings must be backticks (template literals) for interpolation; double quotes render `${G('n')}` as literal text.
- **Lanes that stack outside the `viewBox`.** Each lane's bottom-most element (numeric label, bar baseline, caption) must satisfy `y + height ≤ viewBox.height − padding`. Hand-spacing lanes without budgeting widget height is the #1 source of off-canvas rendering. Rule 12 will catch it post-build; rule 1 will not.
- **Bars growing upward without budgeting `h_max`.** A bar at `y = baseline − h` consumes `[baseline − h_max, baseline]`. Verify `baseline − h_max ≥ previousLane.bottom + 1` AND `baseline − h_max ≥ 0` (no overshoot above viewBox top). If `vals[]` can change interactively (slider/stage), `h_max` must use the worst-case value, not a representative one.
- **Sum/caption rows wedged between lanes.** If a fixed-position rect lives at `y ∈ [a, b]`, the lane above must finish (text included) at `y ≤ a` and the lane below must start at `y ≥ b + 1`. Subtle 0.5-unit overlaps look fine in code review and ugly on screen.
- **Verifying widgets in their initial state only.** Stage/slider/toggle widgets routinely look clean at the default state and break at extreme values — drive every interactive control to its limits during QA (rule 12.e). The original step 7 bug was invisible at stage 0 and obvious at stage 3.
