# roomcraft

Photos of a cluttered room in → executable declutter/design plan out, with an
adversarial critique loop between them.

**Pipeline in one line:**
photos + hand measurements → inventory JSON → organizer pass → designer pass on
projected state → 3 forced-distinct candidates → dual-critic ranking → synthesis
→ deterministic safety rules → session compiler.

Working name only — rename freely.

## Status: Phase 0 (manual validation)

No app is built until the pipeline is hand-run on **3 strangers' rooms**
(wedge: home offices / craft rooms) and the pre-committed metric is evaluated:

> **Success = 2 of 3 testers complete at least two sessions of their plan
> within 14 days, without prompting.**

This metric is frozen. See `docs/critic-rubric.md` for the full protocol.

## Repo layout

```
docs/       inventory-schema.md, critic-rubric.md — the two load-bearing specs
prompts/    the pipeline, as prompts (this IS the Phase 0 implementation)
schema/     machine-readable JSON Schema for inventory validation
scripts/    validate_inventory.py — schema check + safety rules + projected-state
            consistency, all deterministic
rooms/      one folder per test room: photos, inventory.json, plans, notes
tests/      fixtures + regression tests for the validator
            (python tests/test_validator.py — run after any validator change)
```

## Phase 0 run order (per room, ~2 hours)

1. Photograph the room: 6–10 overlapping shots. Hand-measure walls.
2. Run `prompts/01-perception.md` against the photos → `rooms/roomNN/inventory.json`
3. **Manually correct the inventory. Record recall/hallucination counts in
   `rooms/roomNN/notes.md`.** This is the first real data the project produces.
   Below ~80% item recall on visible surfaces → stop, fix perception first.
4. Ask the owner the ownership / sentimental / usage-frequency questions.
5. Run `prompts/02-organizer.md` → fills `organizer_output`
6. `python scripts/validate_inventory.py rooms/roomNN/inventory.json`
   — schema validation + safety rules, deterministic, non-negotiable
7. Run `prompts/03-designer.md` three times with the three theses → candidates A/B/C
8. Run `prompts/04-critic-standard.md` and `prompts/05-critic-hostile.md` on all three
9. Run `prompts/06-synthesis.md` with the winner + critique brief
10. Run `prompts/07-session-compiler.md` → deliver the plan, start the 14-day clock

Room 01 = the builder's own studio (pipeline debugging; excluded from the metric).

## Rules that never bend

- The model never decides to discard or donate someone else's stuff, sentimental
  items, documents, medications, or data-bearing electronics — and never removes
  an item it couldn't confidently identify. `scripts/validate_inventory.py`
  enforces this after every organizer pass.
- `projected_state` must agree with the dispositions exactly. It is the only
  thing the designer sees about removals, so an item can never be projected as
  removed without a removal disposition that passed the rules above.
- Purchase specs only use `measured` dimensions; everything else generates a
  "measure before buying" instruction.
- Scope is declared, never implied: closed storage is listed as excluded or it
  doesn't exist.

## After Phase 0

Phase 1 wraps these prompts in a FastAPI pipeline (extends the existing agentic
OS kernel): model cascade (cheap perception, frontier design/critique), prompt
caching on the aesthetic corpus, JSON in/out. v1 cut line: capture → inventory
→ declutter plan → design plan → sessions. Re-scan diffing is v1.1.
