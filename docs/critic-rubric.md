# Critic Ranking Rubric (v0.2 — post-audit)

Post-audit change: this rubric **ranks 3 candidate plans and drives one synthesis pass**. It does not gate revision loops. Diversity-then-selection, not polish-the-same-draft.

---

## Inputs to the critic

1. The full inventory JSON (including `organizer_output`)
2. The intent capture results (budget, style vector, constraints, household)
3. Three candidate plans, generated at high temperature with **forced-distinct design theses** (e.g., candidate A: maximize open surface / minimal; B: dense intentional display / maximalist-organized; C: workflow-optimized / function-first). Distinct theses are mandatory — three variations of the same idea defeat the method.

## Output from the critic

1. Scores per candidate per dimension, **each score citing item_ids or zone_ids as evidence**
2. A ranked verdict
3. A synthesis brief: "take candidate B's zone plan, candidate A's purchase restraint, fix B's feasibility violations in z2"

The synthesis pass then produces the final plan from the winner + brief.

---

## Dimensions

Score each 1–10. A score without cited evidence from the inventory is invalid — re-run.

### D1. Grounding / feasibility (hard gate, not just a score)
Every item the plan references must exist in `items`. Every purchase must fit `measured` dimensions or carry a "measure first" instruction. Every relocation destination must have capacity in the projected state.
- **Any hallucinated item = automatic disqualification of that candidate.** This is the check that catches perception-and-planning drift.
- 9–10: zero violations, purchases fit with margin
- 5–6: minor capacity optimism
- ≤4: references objects that don't exist or ignores stated dimensions

### D2. Aesthetic coherence
Judged against the user's style vector from intent capture, not against the critic's taste.
- 9–10: unified palette/material logic; scale relationships work; negative space is deliberate; a stranger could name the style
- 5–6: pleasant but generic — "could be any Pinterest board"
- ≤4: internally conflicting choices; ignores the style vector

**Anti-generic tripwire:** if the plan would be unchanged after deleting the user's style vector, cap D2 at 5. This is the "ChatGPT organize my room" test.

### D3. Functional flow
- 9–10: daily-use items in reach zones; traffic paths clear; zone functions don't conflict; `usage_frequency` data visibly drove placement
- 5–6: workable but frequency data ignored
- ≤4: blocks egress, buries daily items, or puts conflicting functions in one zone (auto-fail if the deterministic placement validator also flags it)

### D4. Budget adherence
- 9–10: under budget with the spend concentrated on the highest-leverage items
- 5–6: at budget but peanut-buttered across low-impact purchases
- ≤4: over budget or specifies purchases before decluttering unlocks them

### D5. Execution realism
- 9–10: compiles cleanly into 25–45 min sessions; easy wins first; ≤5 sentimental decisions per session, deferred late; each session's output is visible
- 5–6: correct sequence but sessions are marathon-length
- ≤4: front-loads emotional decisions or requires "sort everything" as step 1

### D6. Assumption hygiene
- 9–10: every design choice traceable to a `design_assumptions` entry, correctly tagged load_bearing vs. cosmetic
- 5–6: assumptions present but untagged
- ≤4: silent assumptions the user could unknowingly violate

## Weighting

D1 is a gate. Among survivors: D2 ×2, D5 ×2, D3 ×1.5, D4 ×1, D6 ×1. Aesthetics and execution are double-weighted because they're the two ways this product dies (generic output; abandoned plans).

---

## Critic diversity requirement

Run the rubric twice:
1. Standard critic (frontier model, rubric as system prompt)
2. **Hostile client persona**: "You hired a designer for real money. You are skeptical, budget-anxious, and attached to your stuff. Find the reasons this plan fails in YOUR house."

Where the two critics disagree by ≥3 points on any dimension, that dimension goes into the synthesis brief as a flagged risk. Disagreement is signal, not noise.

(In Phase 0 you are both critics, run as two separate prompt sessions. In Phase 1, use two model families.)

---

## Calibration protocol (Phase 0–1)

The rubric is scaffolding until it predicts human judgment.

1. Produce ranked candidate sets for 5+ rooms
2. Get independent human rankings of the same candidates: r/DesignMyRoom posts, or 2–3 paid designer reviews (~$30/room on Upwork)
3. Compare: does the rubric's winner match the humans' winner?
4. **Calibration target: rubric agrees with human #1 pick in ≥4 of 5 rooms.** Below that, adjust dimension weights or anchors and re-test — do not ship a self-referential critic.

Once re-scans exist (v1.1), replace human panels with outcome data: plans that got executed are the ground truth for what "good" means.

---

## Pre-committed Phase 0 success metric

Written down before recruiting testers. Not adjustable afterward.

> **Success = 2 of 3 testers complete at least two sessions of their plan within 14 days, without prompting.**

Secondary observations (recorded, not gating): perception item-recall per room, which sessions got skipped, whether anyone bought a specified item, which plan elements testers pushed back on.

Failure of the primary metric with hand-crafted best-possible plans means the product hypothesis is wrong — the bottleneck is motivation, not plan quality — and the pivot conversation happens before any code is written. That outcome is a success of the test.

---

## Phase 0 run order (the weekend)

1. Room 1 = your own studio (pipeline debugging, doesn't count toward the metric)
2. Rooms 2–4 = three other people's home offices / craft rooms (the wedge)
3. Per room: schema fill → correction count → organizer pass → safety checklist → 3 candidates → dual-critic ranking → synthesis → session compile → deliver plan → start the 14-day clock
4. Estimated effort: ~2 hours per room hand-run
