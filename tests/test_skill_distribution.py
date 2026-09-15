import json
from pathlib import Path

import analystkit as ak


ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "skills" / "analystkit"
BUNDLED_SKILL_ROOT = ROOT / "analystkit" / "_agent_skill"
REFERENCE_NAMES = (
    "AI_REFERENCE.md",
    "CHART_RECIPES.md",
    "REPORT_RECIPES.md",
    "STYLE_REFERENCES.md",
)


def test_portable_skill_has_required_files():
    assert (SKILL_ROOT / "SKILL.md").is_file()
    assert (SKILL_ROOT / "agents" / "openai.yaml").is_file()
    assert (SKILL_ROOT / "scripts" / "verify_install.py").is_file()


def test_portable_skill_references_match_canonical_guides():
    for name in REFERENCE_NAMES:
        assert (ROOT / name).read_bytes() == (SKILL_ROOT / "references" / name).read_bytes()


def test_package_skill_bundle_matches_portable_skill():
    def snapshot(directory: Path):
        return {
            str(path.relative_to(directory)): path.read_bytes()
            for path in sorted(directory.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts
        }

    assert snapshot(BUNDLED_SKILL_ROOT) == snapshot(SKILL_ROOT)


def test_plugin_manifests_point_to_portable_skill():
    codex_manifest = json.loads(
        (ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    claude_manifest = json.loads(
        (ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    marketplace = json.loads(
        (ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
    )

    assert codex_manifest["name"] == "analystkit"
    assert codex_manifest["skills"] == "./skills/"
    assert codex_manifest["version"] == ak.__version__
    assert claude_manifest["name"] == "analystkit"
    assert claude_manifest["version"] == ak.__version__
    assert marketplace["plugins"][0]["name"] == "analystkit"
    assert marketplace["plugins"][0]["source"] == "./"
