"""The plugin manifests of Claude Code, Codex and Antigravity : one plugin, one version."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFESTS = [".claude-plugin/plugin.json", "plugin.json", ".antigravity-plugin/plugin.json"]


def test_every_manifest_has_the_same_semver_version():
    versions = {path: json.loads((ROOT / path).read_text(encoding="utf-8")).get("version") for path in MANIFESTS}
    assert all(isinstance(v, str) and re.fullmatch(r"\d+\.\d+\.\d+", v) for v in versions.values()), versions
    assert len(set(versions.values())) == 1, versions
