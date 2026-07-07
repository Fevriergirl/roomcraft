#!/usr/bin/env python3
"""Regression tests for scripts/validate_inventory.py.

The validator is the deterministic safety layer — the part of the pipeline
that must never regress silently. These tests pin its behavior on the two
fixtures:

  fixture_clean.json       must pass with exit 0
  fixture_violations.json  must fail with exit 1 and flag every known
                           violation class (R1–R6, GROUND, CONFLICT, DEST,
                           ASSUME, CONSIST)

Stdlib only — runs with or without pytest, with or without jsonschema:

  python tests/test_validator.py
  # or
  pytest tests/
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "validate_inventory.py"


def run_validator(fixture_name):
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(ROOT / "tests" / fixture_name)],
        capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


def violation_pairs(output):
    """Parse '  CODE    detail...' lines into (code, first_token) pairs."""
    pairs = []
    for line in output.splitlines():
        if not line.startswith("  ") or line.startswith("    "):
            continue
        parts = line.split()
        if len(parts) >= 2:
            pairs.append((parts[0], parts[1].rstrip(":")))
    return pairs


def test_clean_fixture_passes():
    code, out = run_validator("fixture_clean.json")
    assert code == 0, f"clean fixture should pass, got exit {code}:\n{out}"
    assert "OK" in out


def test_violations_fixture_fails():
    code, out = run_validator("fixture_violations.json")
    assert code == 1, f"violations fixture should exit 1, got {code}:\n{out}"


def test_every_violation_class_fires():
    _, out = run_validator("fixture_violations.json")
    pairs = set(violation_pairs(out))
    expected = {
        ("R1", "i009"),        # invalid action enum ('trash')
        ("R2", "i001"),        # donate on another household member's item
        ("R3", "i002"),        # discard on sentimental item
        ("R3", "i006"),        # donate on sentimental item (donate is removal too)
        ("R4", "i003"),        # data-bearing electronics must be review
        ("R4", "i004"),        # documents must be review
        ("R5", "i002"),        # unreviewed discard, condition not broken/expired
        ("R5", "i004"),
        ("R5", "i005"),
        ("R6", "i008"),        # removal of low-perception-confidence item
        ("GROUND", "i099"),    # disposition for item not in inventory
        ("CONFLICT", "i005"),  # two dispositions for one item
        ("DEST", "i005"),      # relocate to nonexistent zone
        ("CONSIST", "i007"),   # smuggled removal: keep disposition, projected removed
        ("CONSIST", "i001"),   # unreviewed donate missing from items_removed
    }
    missing = expected - pairs
    assert not missing, f"validator failed to flag: {sorted(missing)}\n\noutput:\n{out}"
    # ASSUME lines quote the assumption text rather than an item id
    assert any(code == "ASSUME" for code, _ in pairs), \
        f"untagged design assumption not flagged:\n{out}"


def test_violation_count_is_pinned():
    """Catches silently-added noise as well as silently-dropped checks.
    SCHEMA lines are excluded — that layer only runs when the optional
    jsonschema package is installed."""
    _, out = run_validator("fixture_violations.json")
    count = sum(1 for code, _ in violation_pairs(out) if code != "SCHEMA")
    assert count == 16, f"expected exactly 16 non-SCHEMA violations, got {count}:\n{out}"


def test_missing_file_exits_2():
    code, _ = run_validator("no_such_file.json")
    assert code == 2


def main():
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS  {name}")
            except AssertionError as e:
                failures += 1
                print(f"FAIL  {name}\n      {e}")
    if failures:
        print(f"\n{failures} test(s) failed")
        sys.exit(1)
    print("\nAll validator regression tests passed.")


if __name__ == "__main__":
    main()
