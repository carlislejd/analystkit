"""Install AnalystKit's bundled Agent Skill for supported harness locations."""

from __future__ import annotations

import argparse
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional, Sequence


SKILL_SOURCE = Path(__file__).resolve().parent / "_agent_skill"
TARGETS = ("codex", "claude", "copilot", "project", "claude-project")


def destination_for(target: str, project_dir: Path) -> Path:
    if target == "codex":
        codex_root = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
        return codex_root / "skills" / "analystkit"
    if target == "claude":
        return Path.home() / ".claude" / "skills" / "analystkit"
    if target == "copilot":
        return Path.home() / ".agents" / "skills" / "analystkit"
    if target == "project":
        return project_dir / ".agents" / "skills" / "analystkit"
    if target == "claude-project":
        return project_dir / ".claude" / "skills" / "analystkit"
    raise ValueError(f"Unknown target: {target}")


def install(source: Path, destination: Path, *, force: bool, dry_run: bool) -> None:
    if destination.is_symlink():
        raise RuntimeError(
            f"Refusing to replace symbolic-link destination: {destination}"
        )
    if destination.exists() and not force:
        raise FileExistsError(
            f"{destination} already exists; rerun with --force to replace it"
        )
    if dry_run:
        print(f"Would install {source} -> {destination}")
        return

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=".analystkit-skill-", dir=destination.parent
    ) as temp_dir:
        staged = Path(temp_dir) / "analystkit"
        shutil.copytree(source, staged)
        if destination.exists():
            shutil.rmtree(destination)
        staged.rename(destination)
    print(f"Installed AnalystKit skill -> {destination}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target",
        action="append",
        required=True,
        choices=TARGETS,
        help="Install target. Repeat the flag to install for multiple harnesses.",
    )
    parser.add_argument(
        "--project-dir",
        type=Path,
        default=Path.cwd(),
        help="Project root for project-local targets (default: current directory).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace an existing AnalystKit skill directory at the exact target.",
    )
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    if not (SKILL_SOURCE / "SKILL.md").is_file():
        raise FileNotFoundError(f"Bundled AnalystKit skill not found at {SKILL_SOURCE}")

    project_dir = args.project_dir.expanduser().resolve()
    for target in dict.fromkeys(args.target):
        unresolved = destination_for(target, project_dir).expanduser()
        destination = unresolved.parent.resolve() / unresolved.name
        install(SKILL_SOURCE, destination, force=args.force, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

