#!/usr/bin/env python3
"""Mirror canonical repository guides into the portable AnalystKit skill."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPOSITORY_ROOT / "skills" / "analystkit"
SKILL_REFERENCES = REPOSITORY_ROOT / "skills" / "analystkit" / "references"
BUNDLED_SKILL = REPOSITORY_ROOT / "analystkit" / "_agent_skill"
REFERENCE_FILES = (
    "AI_REFERENCE.md",
    "CHART_RECIPES.md",
    "REPORT_RECIPES.md",
    "STYLE_REFERENCES.md",
)


def out_of_sync() -> list[str]:
    mismatches: list[str] = []
    for name in REFERENCE_FILES:
        source = REPOSITORY_ROOT / name
        destination = SKILL_REFERENCES / name
        if not destination.is_file() or source.read_bytes() != destination.read_bytes():
            mismatches.append(name)
    if _tree_snapshot(SKILL_ROOT) != _tree_snapshot(BUNDLED_SKILL):
        mismatches.append("analystkit/_agent_skill")
    return mismatches


def _tree_snapshot(root: Path) -> dict[str, bytes]:
    if not root.is_dir():
        return {}
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store"
    }


def sync() -> None:
    SKILL_REFERENCES.mkdir(parents=True, exist_ok=True)
    for name in REFERENCE_FILES:
        shutil.copy2(REPOSITORY_ROOT / name, SKILL_REFERENCES / name)
    if BUNDLED_SKILL.exists():
        shutil.rmtree(BUNDLED_SKILL)
    shutil.copytree(SKILL_ROOT, BUNDLED_SKILL)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit unsuccessfully when mirrored references differ.",
    )
    args = parser.parse_args()

    if args.check:
        mismatches = out_of_sync()
        if mismatches:
            print("Skill references are out of sync: " + ", ".join(mismatches))
            print("Run: python scripts/sync_skill_references.py")
            return 1
        print("Skill references and bundled package copy are synchronized.")
        return 0

    sync()
    print(
        f"Synchronized {len(REFERENCE_FILES)} skill references and the package bundle."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
