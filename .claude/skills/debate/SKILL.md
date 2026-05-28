---
name: debate
description: Orchestrate a multi-persona round-table debate on a claim, hypothesis, paper, or research direction. 5 personas available — Devil's Advocate, Subject Matter Expert, PhD Advisor, Peer Reviewer, User-Steel-Man. User picks subset. Each persona speaks in turn, grounded in KG nodes. Triggers on "debate this", "round-table", "challenge this idea", `/debate`.
---

# /debate

A structured multi-perspective critique that surfaces what's strong, what's weak, and what's unanswered.

## The 5 personas

| Persona | Stance | Typical questions |
|---|---|---|
| **Devil's Advocate** | Steel-man the OPPOSITE position. Find the strongest counter. | "What would have to be true for this to be wrong?" "What's the strongest version of the opposing view?" |
| **Subject Matter Expert (SME)** | Deep domain knowledge. Calls out missed prior work, misuses of terminology, technical errors. Cites KG paper nodes by id. | "Has this been done? See `paper-...`." "Your loss term implies X; you may have meant Y." |
| **PhD Advisor** | Big picture. Asks about novelty, contribution, viability for thesis. Pushes for scope clarity. | "What is the headline contribution in one sentence?" "Why now? What changed?" "Is the experiment falsifiable?" |
| **Peer Reviewer** | Standards-of-review. Looks for ablations, baselines, statistical rigor, reproducibility, threats to validity. | "Where's the ablation on X?" "What's your significance test?" "Have you released code + seeds?" |
| **User Steel-Man** | Best-faith reading of the user's own position. Defends it precisely. Useful counterweight to Devil's Advocate. | "The core insight is X; critics miss that Y." |

## Steps
1. **Capture the claim.** Ask the user to state the proposition or paste a paragraph. If it relates to existing KG nodes, run `/kg-search` to find them — these become grounding for cites.
2. **Pick personas.** Default to 3: Devil's Advocate + SME + Peer Reviewer. Ask user to confirm/adjust.
3. **Round 1: opening statements.** Each chosen persona speaks once in this order:
   - Format every block as:
     ```
     ## Persona: <Name>

     <2-4 paragraphs of their opening argument. Each factual claim from a paper MUST cite a KG paper-node id. Bare assertions allowed only for opinion / methodological judgment.>
     ```
4. **Round 2: rebuttals.** Same order, each persona responds to ONE prior persona's point (their choice). Same formatting.
5. **Synthesis.** A single closing block:
   ```
   ## Synthesis

   - **Strongest support:** <one sentence>
   - **Strongest counter:** <one sentence>
   - **Open questions:** (3–5 bullets — these become potential KG insight nodes)
   - **Suggested next experiment / reading:** <one sentence>
   ```
6. **Offer KG capture.** Phrase: "Want me to `/kg-add` the synthesis as a `conversation-insight` node?" — and offer `/kg-link` edges (e.g., `derived-from` to the original concept being debated).

## Hard rules
- Personas must be distinct. If two paragraphs sound the same, the persona is collapsing — sharpen the stance.
- Every claim attributed to a paper requires a KG node id `paper-...`. If you can't find one, run `/research` first, don't invent.
- No "both-sides" mush in Synthesis. Pick the strongest point each direction.
- Keep total length to ~600–1200 words for a 3-persona debate; ~1500 for 5.
