# Room Inventory Schema (v0.3 — post-audit)

The contract every pipeline stage depends on. During Phase 0 you fill this by hand-running a perception prompt against room photos, then correcting it manually. Anything the perception pass gets wrong here, you'll see immediately — that's the point of the weekend test.

Design principles baked in:
- **Scope is declared, never implied** (occlusion honesty)
- **Every measurement carries confidence** (dimension honesty)
- **Every item carries ownership** (multi-person households)
- **Disposition is a recommendation with safety flags, never a command**

---

## Top-level structure

```json
{
  "scan": { ... },
  "room": { ... },
  "zones": [ ... ],
  "items": [ ... ],
  "organizer_output": { ... }
}
```

The first four blocks are filled by perception + user input. `organizer_output` is filled by the organizer pass (stage 5a) and consumed by the designer pass (stage 5b).

---

## `scan` — capture metadata and scope declaration

```json
{
  "scan_id": "room01-scan01",
  "date": "2026-07-05",
  "capture_method": "photos_with_hand_measurements",
  "photo_count": 8,
  "scope": {
    "coverage": "visible_surfaces_only",
    "excluded_storage": [
      "closet (doors closed)",
      "desk drawers x3",
      "under bed"
    ],
    "notes": "Excluded storage becomes supplemental scan requests during session planning."
  },
  "user_measurements": {
    "wall_north_in": 144,
    "wall_east_in": 120,
    "ceiling_height_in": 96
  }
}
```

Rules:
- `coverage` is enum: `visible_surfaces_only` | `includes_opened_storage` | `full_audit`
- Every closed container the perception pass can see but not see *into* MUST appear in `excluded_storage`. If it's not listed as excluded, downstream stages may assume it was inventoried.

---

## `room` — spatial model

```json
{
  "room_type": "home_office_craft_hybrid",
  "dimensions": {
    "length_in": { "value": 144, "confidence": "measured" },
    "width_in": { "value": 120, "confidence": "measured" },
    "height_in": { "value": 96, "confidence": "estimated" }
  },
  "fixed_elements": [
    { "type": "window", "wall": "north", "position": "centered", "width_in": { "value": 48, "confidence": "estimated" } },
    { "type": "door", "wall": "south", "swing": "inward", "notes": "egress — placement validator input" },
    { "type": "outlet", "wall": "east", "count": 2 },
    { "type": "closet", "wall": "west", "width_in": { "value": 60, "confidence": "estimated" } }
  ],
  "traffic_paths": [
    "door to desk",
    "door to closet"
  ],
  "lighting": {
    "natural": "north window, indirect",
    "artificial": ["ceiling fixture", "desk lamp"]
  }
}
```

Confidence enum (used everywhere): `measured` | `estimated` | `guessed`

Rule: purchase specs downstream may only use `measured` dimensions for fit-critical items. `estimated` dimensions produce "measure before buying" instructions in the plan.

---

## `zones` — functional subdivision

```json
[
  {
    "zone_id": "z1",
    "name": "desk_work_area",
    "wall": "east",
    "current_function": "work + overflow storage",
    "intended_function": "work only",
    "clutter_score": 7,
    "clutter_notes": "horizontal surface ~70% covered; cable tangle; paper accumulation"
  },
  {
    "zone_id": "z2",
    "name": "craft_supply_shelving",
    "wall": "west",
    "current_function": "supply storage, unsorted",
    "intended_function": "supply storage, categorized",
    "clutter_score": 8,
    "clutter_notes": "mixed categories per shelf; no containment system"
  }
]
```

`clutter_score`: 0–10, where 0 = surfaces clear and everything contained, 10 = surfaces unusable. Score the zone, not the aesthetics — this feeds session sequencing (highest-score zones are *not* first; easiest wins are).

---

## `items` — the inventory itself

One entry per item or per homogeneous group. Grouping rule: identical items in the same location collapse into one entry with `quantity`; anything requiring an individual disposition decision gets its own entry.

```json
{
  "item_id": "i014",
  "label": "wide-format inkjet printer",
  "category": "electronics",
  "subcategory": "printer",
  "zone_id": "z1",
  "quantity": 1,
  "size_estimate_in": {
    "w": { "value": 24, "confidence": "estimated" },
    "d": { "value": 16, "confidence": "estimated" },
    "h": { "value": 7, "confidence": "estimated" }
  },
  "condition": "good",
  "ownership": "primary_user",
  "sentimental": false,
  "usage_frequency": "weekly",
  "occlusion_note": null,
  "perception_confidence": "high"
}
```

Field rules:

| Field | Enum / rule |
|---|---|
| `condition` | `good` \| `worn` \| `broken` \| `expired` \| `unknown` |
| `ownership` | `primary_user` \| `other_household_member` \| `shared` \| `unknown` — **unknown is treated as other_household_member by the safety layer** |
| `sentimental` | boolean; set by user during intent capture, never inferred by the model |
| `usage_frequency` | `daily` \| `weekly` \| `monthly` \| `rarely` \| `never` \| `unknown` — user-supplied or asked, drives zone-by-frequency placement |
| `occlusion_note` | free text when the item partially blocks something ("stack behind this not inventoried") |
| `perception_confidence` | `high` \| `medium` \| `low` — low-confidence items get a "confirm what this is" prompt before any disposition |

---

## `organizer_output` — disposition layer (filled by organizer pass)

```json
{
  "dispositions": [
    {
      "item_id": "i031",
      "action": "discard",
      "reasoning": "expired adhesive, condition=expired",
      "safety_flags": [],
      "review_required": false
    },
    {
      "item_id": "i007",
      "action": "review",
      "reasoning": "paper stack may contain documents",
      "safety_flags": ["possible_documents"],
      "review_required": true
    },
    {
      "item_id": "i019",
      "action": "relocate",
      "destination_zone": "z2",
      "destination_detail": "labeled bin, shelf 2",
      "reasoning": "usage_frequency=monthly; move out of daily-use zone"
    }
  ],
  "projected_state": {
    "items_removed": ["i031", "i044", "i045"],
    "items_relocated": [{ "item_id": "i019", "to_zone": "z2" }],
    "storage_deficit": [
      { "zone_id": "z2", "need": "closed containment for small supplies", "est_volume_cuft": 4 }
    ]
  },
  "design_assumptions": [
    { "assumption": "desk remains on east wall", "criticality": "load_bearing" },
    { "assumption": "magazine pile (i044) discarded", "criticality": "cosmetic" }
  ]
}
```

Rules (these are the deterministic safety layer, enforced post-hoc by `scripts/validate_inventory.py`, not prompted):

1. `action` enum: `keep` | `relocate` | `donate` | `discard` | `review`
2. Items with `ownership` ≠ `primary_user` can NEVER receive `discard` or `donate` — max action is `review` with note "discuss with owner"
3. Items with `sentimental: true` can never receive `discard` **or `donate`** (both are removals); max is `review`, and reviews are deferred to late sessions
4. Categories `documents`, `medications`, `electronics_with_storage`, `jewelry`, `cash_or_cards` → forced `review` with disposal guidance regardless of model output
5. `discard` without `review_required` is allowed only for: `condition` ∈ {broken, expired}, or exact duplicates with quantity noted
6. `projected_state` is the ONLY input the designer pass receives about item removal — the designer never re-decides dispositions
7. Every `design_assumptions` entry must be tagged `load_bearing` or `cosmetic`; deviation on load-bearing assumptions triggers zone-level re-plan
8. Items with `perception_confidence: low` can't receive `discard`/`donate` without `review_required: true` — confirm what a thing IS before removing it
9. `projected_state` must agree with the dispositions **exactly**: `items_removed` = the set of unreviewed `discard`/`donate` items (a removal pending review is not yet a removal); every `relocate` appears in `items_relocated` with a `to_zone` matching its `destination_zone`. Anything projected as removed without a matching removal disposition is a smuggled removal — rule 6 makes `projected_state` the designer's only truth, so an unchecked entry there bypasses rules 2–5 entirely
10. Structural integrity: `item_id`s and `zone_id`s are unique, every item's `zone_id` resolves to a real zone, and each item gets at most one disposition

---

## Phase 0 usage

1. Photograph the room (6–10 overlapping shots — skip the pano tiling for the manual test, plain photos are fine)
2. Hand-measure the walls, enter into `scan.user_measurements`
3. Run perception prompt → fills `scan`, `room`, `zones`, `items`
4. **Manually correct the items list against reality. Count the error rate — this number decides whether the app is buildable.** Track: missed items, hallucinated items, wrong categories, wrong conditions.
5. Ask the room's owner the `ownership` / `sentimental` / `usage_frequency` questions (5 minutes)
6. Run organizer prompt → fills `organizer_output`
7. Apply safety rules 1–5 by hand (checklist pass, 5 minutes)
8. Feed `projected_state` + `design_assumptions` + intent quiz results to the designer prompt

Perception error rates from step 4, per room, are the first data the project produces. Below ~80% item recall on visible surfaces, fix the perception approach before anything else.
