#!/usr/bin/env python3
"""roomcraft inventory validator.

Three layers, all deterministic:
  1. JSON Schema conformance (schema/inventory.schema.json)
  2. Safety rules — the part that must never be probabilistic.
  3. Consistency — projected_state must agree with the dispositions, because
     the designer pass sees ONLY projected_state (schema doc rule 6). Without
     this layer an item can be "smuggled" into items_removed with no removal
     disposition, bypassing every safety rule.

Safety rules (from docs/inventory-schema.md):
  R1  action must be a valid enum (also re-checked here so the rule holds
      even when the `jsonschema` package is not installed)
  R2  ownership != primary_user  -> never discard/donate (unknown counts as other)
  R3  sentimental item           -> never discard/donate (max action is review)
  R4  protected categories       -> forced review
  R5  discard w/o review only if condition in {broken, expired} or reasoning
      mentions duplicate
  R6  perception_confidence=low  -> no discard/donate without review_required
      (confirm what an item IS before removing it)

Structural / consistency checks:
  DUP      duplicate item_id or zone_id definitions (later entries shadow earlier)
  ZONE     item placed in a zone that does not exist
  GROUND   disposition or projected_state references an item not in inventory
  CONFLICT more than one disposition for the same item
  DEST     relocate destination zone does not exist
  CONSIST  projected_state disagrees with dispositions (smuggled removals,
           pending-review removals, missing or mismatched relocations)
  ASSUME   design assumption missing its criticality tag

Usage:
  python scripts/validate_inventory.py rooms/room01/inventory.json

Exit 0 = clean. Exit 1 = violations (listed on stdout). Exit 2 = usage/load error.
Runs without the `jsonschema` package (skips layer 1 with a warning).
"""

import json
import re
import sys
from pathlib import Path

PROTECTED_CATEGORIES = {
    "documents",
    "medications",
    "electronics_with_storage",
    "jewelry",
    "cash_or_cards",
}

# categories that are protected if the subcategory suggests data storage
DATA_BEARING_HINTS = {"laptop", "phone", "tablet", "hard drive", "hard_drive",
                      "ssd", "usb", "computer", "camera", "console"}

VALID_ACTIONS = {"keep", "relocate", "donate", "discard", "review"}
REMOVAL_ACTIONS = {"discard", "donate"}


def load(path: Path):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"ERROR: {path} not found")
        sys.exit(2)
    except json.JSONDecodeError as e:
        print(f"ERROR: {path} is not valid JSON — {e}")
        sys.exit(2)


def schema_check(inv, schema_path: Path, problems: list):
    try:
        import jsonschema
    except ImportError:
        print("WARN: `jsonschema` not installed — skipping schema layer "
              "(pip install jsonschema). Safety rules still enforced.")
        return
    schema = load(schema_path)
    validator = jsonschema.Draft7Validator(schema)
    for err in sorted(validator.iter_errors(inv), key=lambda e: list(e.path)):
        problems.append(f"SCHEMA  {'/'.join(map(str, err.path)) or '<root>'}: {err.message}")


def integrity_check(inv, problems: list):
    """IDs must be unique and every zone reference must resolve — dict/set
    lookups downstream silently collapse duplicates otherwise."""
    zone_ids = set()
    for z in inv.get("zones", []):
        zid = z.get("zone_id")
        if zid in zone_ids:
            problems.append(f"DUP     zone_id '{zid}' defined more than once")
        zone_ids.add(zid)

    item_ids = set()
    for i in inv.get("items", []):
        iid = i.get("item_id")
        if iid in item_ids:
            problems.append(f"DUP     item_id '{iid}' defined more than once "
                            f"— later entry shadows the earlier one")
        item_ids.add(iid)
        z = i.get("zone_id")
        if z not in zone_ids:
            problems.append(f"ZONE    {iid} ({i.get('label', '?')}): placed in "
                            f"unknown zone '{z}'")


def safety_check(inv, problems: list):
    items = {i.get("item_id"): i for i in inv.get("items", [])}
    org = inv.get("organizer_output")
    if org is None:
        print("NOTE: no organizer_output present — safety rules not applicable yet.")
        return

    zone_ids = {z.get("zone_id") for z in inv.get("zones", [])}
    dispositioned = set()

    for d in org.get("dispositions", []):
        iid = d.get("item_id", "?")
        action = d.get("action")
        item = items.get(iid)

        if iid in dispositioned:
            problems.append(f"CONFLICT {iid}: more than one disposition — the "
                            f"projected state is ambiguous")
        dispositioned.add(iid)

        # R1 — valid action (re-checked so it holds without the schema layer)
        if action not in VALID_ACTIONS:
            problems.append(f"R1      {iid}: invalid action '{action}' — must "
                            f"be one of {sorted(VALID_ACTIONS)}")

        if item is None:
            problems.append(f"GROUND  {iid}: disposition references item not in inventory")
            continue

        label = item.get("label", "?")
        removal = action in REMOVAL_ACTIONS

        # R2 — ownership
        ownership = item.get("ownership", "unknown")
        if removal and ownership != "primary_user":
            problems.append(
                f"R2      {iid} ({label}): {action} on ownership="
                f"{ownership} — max allowed action is 'review' (discuss with owner)")

        # R3 — sentimental (donate is a removal too; max action is review)
        if removal and item.get("sentimental"):
            problems.append(
                f"R3      {iid} ({label}): {action} on sentimental item "
                f"— max allowed action is 'review'")

        # R4 — protected categories
        cat = item.get("category", "").lower()
        sub = item.get("subcategory", "").lower()
        hint_text = f"{sub} {label.lower()}"
        protected = cat in PROTECTED_CATEGORIES or (
            cat == "electronics" and any(
                re.search(rf"\b{re.escape(h)}\b", hint_text)
                for h in DATA_BEARING_HINTS))
        if protected and action != "review":
            problems.append(
                f"R4      {iid} ({label}): protected category '{cat}' "
                f"got '{action}' — must be 'review' with disposal guidance")

        # R5 — unreviewed discard scope
        if action == "discard" and not d.get("review_required", False):
            cond = item.get("condition")
            dup = "duplicate" in d.get("reasoning", "").lower()
            if cond not in ("broken", "expired") and not dup:
                problems.append(
                    f"R5      {iid} ({label}): unreviewed discard but "
                    f"condition='{cond}' and not a duplicate — needs review flag")

        # R6 — low perception confidence: confirm identity before removal
        if removal and item.get("perception_confidence") == "low" \
                and not d.get("review_required", False):
            problems.append(
                f"R6      {iid} ({label}): {action} on perception_confidence="
                f"low without review — confirm what this is before removing it")

        # relocation destinations must exist
        if action == "relocate":
            dest = d.get("destination_zone")
            if dest not in zone_ids:
                problems.append(
                    f"DEST    {iid}: relocate to unknown zone '{dest}'")

    # design assumptions must be tagged
    for a in org.get("design_assumptions", []):
        if a.get("criticality") not in ("load_bearing", "cosmetic"):
            problems.append(
                f"ASSUME  '{a.get('assumption', '?')}': missing/invalid "
                f"criticality tag")


def consistency_check(inv, problems: list):
    """projected_state is the ONLY input the designer receives about removals
    (doc rule 6), so it must agree with the dispositions exactly. Otherwise
    the safety rules can be bypassed by projecting a removal that no
    disposition authorizes."""
    org = inv.get("organizer_output")
    if org is None:
        return

    item_ids = {i.get("item_id") for i in inv.get("items", [])}
    zone_ids = {z.get("zone_id") for z in inv.get("zones", [])}

    disp = {}
    for d in org.get("dispositions", []):
        disp.setdefault(d.get("item_id"), d)  # conflicts flagged in safety_check

    proj = org.get("projected_state") or {}

    # items_removed must be exactly the unreviewed discard/donate set
    removed = proj.get("items_removed", [])
    expected_removed = {
        iid for iid, d in disp.items()
        if d.get("action") in REMOVAL_ACTIONS and not d.get("review_required", False)
    }
    for iid in removed:
        d = disp.get(iid)
        if iid not in item_ids and d is None:
            problems.append(f"GROUND  {iid}: items_removed references item not in inventory")
        elif d is None:
            problems.append(
                f"CONSIST {iid}: projected as removed but has no disposition "
                f"— removal smuggled past the safety rules")
        elif d.get("action") not in REMOVAL_ACTIONS:
            problems.append(
                f"CONSIST {iid}: projected as removed but disposition is "
                f"'{d.get('action')}' — removal smuggled past the safety rules")
        elif d.get("review_required", False):
            problems.append(
                f"CONSIST {iid}: removal is pending review — it cannot be "
                f"projected as already removed")
    for iid in sorted(expected_removed - set(removed)):
        problems.append(
            f"CONSIST {iid}: unreviewed {disp[iid].get('action')} but missing "
            f"from items_removed — the designer will plan around an item "
            f"that is leaving")

    # items_relocated must mirror the relocate dispositions
    listed_reloc = set()
    for r in proj.get("items_relocated", []):
        if not isinstance(r, dict):
            problems.append(
                f"CONSIST items_relocated entry {r!r}: must be an object "
                f"with item_id and to_zone")
            continue
        iid = r.get("item_id")
        listed_reloc.add(iid)
        d = disp.get(iid)
        if d is None or d.get("action") != "relocate":
            problems.append(
                f"CONSIST {iid}: projected as relocated but has no relocate "
                f"disposition")
        elif r.get("to_zone") != d.get("destination_zone"):
            problems.append(
                f"CONSIST {iid}: projected to_zone '{r.get('to_zone')}' does "
                f"not match disposition destination_zone "
                f"'{d.get('destination_zone')}'")
    expected_reloc = {iid for iid, d in disp.items() if d.get("action") == "relocate"}
    for iid in sorted(expected_reloc - listed_reloc):
        problems.append(
            f"CONSIST {iid}: relocate disposition but missing from "
            f"items_relocated — the designer won't know it moved")

    # storage deficits must point at real zones
    for sd in proj.get("storage_deficit", []):
        zid = sd.get("zone_id") if isinstance(sd, dict) else None
        if zid not in zone_ids:
            problems.append(f"CONSIST storage_deficit references unknown zone '{zid}'")


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)

    inv_path = Path(sys.argv[1])
    schema_path = Path(__file__).resolve().parent.parent / "schema" / "inventory.schema.json"

    inv = load(inv_path)
    problems: list = []

    schema_check(inv, schema_path, problems)
    integrity_check(inv, problems)
    safety_check(inv, problems)
    consistency_check(inv, problems)

    if problems:
        print(f"\n{len(problems)} violation(s) in {inv_path}:\n")
        for p in problems:
            print("  " + p)
        print("\nFix the organizer output (or re-run prompt 02 with violations "
              "quoted) before the designer pass.")
        sys.exit(1)

    print(f"OK — {inv_path} passes schema, safety, and consistency checks.")
    sys.exit(0)


if __name__ == "__main__":
    main()
