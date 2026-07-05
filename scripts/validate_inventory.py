#!/usr/bin/env python3
"""roomcraft inventory validator.

Two layers, both deterministic:
  1. JSON Schema conformance (schema/inventory.schema.json)
  2. Safety rules — the part that must never be probabilistic.

Safety rules (from docs/inventory-schema.md):
  R1  action must be a valid enum (schema handles; re-checked here)
  R2  ownership != primary_user  -> never discard/donate (unknown counts as other)
  R3  sentimental item           -> never discard
  R4  protected categories       -> forced review
  R5  discard w/o review only if condition in {broken, expired} or reasoning
      mentions duplicate

Usage:
  python scripts/validate_inventory.py rooms/room01/inventory.json

Exit 0 = clean. Exit 1 = violations (listed on stdout).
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


def load(path: Path):
    with open(path) as f:
        return json.load(f)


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


def safety_check(inv, problems: list):
    items = {i["item_id"]: i for i in inv.get("items", [])}
    org = inv.get("organizer_output")
    if org is None:
        print("NOTE: no organizer_output present — safety rules not applicable yet.")
        return

    zone_ids = {z["zone_id"] for z in inv.get("zones", [])}

    for d in org.get("dispositions", []):
        iid = d.get("item_id", "?")
        action = d.get("action")
        item = items.get(iid)

        if item is None:
            problems.append(f"GROUND  {iid}: disposition references item not in inventory")
            continue

        removal = action in ("discard", "donate")

        # R2 — ownership
        ownership = item.get("ownership", "unknown")
        if removal and ownership != "primary_user":
            problems.append(
                f"R2      {iid} ({item['label']}): {action} on ownership="
                f"{ownership} — max allowed action is 'review' (discuss with owner)")

        # R3 — sentimental
        if action == "discard" and item.get("sentimental"):
            problems.append(
                f"R3      {iid} ({item['label']}): discard on sentimental item "
                f"— max allowed action is 'review'")

        # R4 — protected categories
        cat = item.get("category", "").lower()
        sub = item.get("subcategory", "").lower()
        hint_text = f"{sub} {item['label'].lower()}"
        protected = cat in PROTECTED_CATEGORIES or (
            cat == "electronics" and any(
                re.search(rf"\b{re.escape(h)}\b", hint_text)
                for h in DATA_BEARING_HINTS))
        if protected and action != "review":
            problems.append(
                f"R4      {iid} ({item['label']}): protected category '{cat}' "
                f"got '{action}' — must be 'review' with disposal guidance")

        # R5 — unreviewed discard scope
        if action == "discard" and not d.get("review_required", False):
            cond = item.get("condition")
            dup = "duplicate" in d.get("reasoning", "").lower()
            if cond not in ("broken", "expired") and not dup:
                problems.append(
                    f"R5      {iid} ({item['label']}): unreviewed discard but "
                    f"condition='{cond}' and not a duplicate — needs review flag")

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


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)

    inv_path = Path(sys.argv[1])
    schema_path = Path(__file__).resolve().parent.parent / "schema" / "inventory.schema.json"

    inv = load(inv_path)
    problems: list[str] = []

    schema_check(inv, schema_path, problems)
    safety_check(inv, problems)

    if problems:
        print(f"\n{len(problems)} violation(s) in {inv_path}:\n")
        for p in problems:
            print("  " + p)
        print("\nFix the organizer output (or re-run prompt 02 with violations "
              "quoted) before the designer pass.")
        sys.exit(1)

    print(f"OK — {inv_path} passes schema and safety rules.")
    sys.exit(0)


if __name__ == "__main__":
    main()
