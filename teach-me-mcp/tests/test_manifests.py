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


def test_every_manifest_shows_the_logo():
    claude = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    codex = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))["extensions"]["com.openai"]["interface"]
    antigravity = json.loads((ROOT / ".antigravity-plugin/plugin.json").read_text(encoding="utf-8"))
    paths = {claude["icon"], codex["logo"], codex["composerIcon"], antigravity["logo"]}
    assert {Path(path).as_posix().removeprefix("./") for path in paths} == {"assets/logo.png"}
    header = (ROOT / "assets/logo.png").read_bytes()[:24]
    width, height = int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")
    assert header.startswith(b"\x89PNG") and width == height and 512 <= width <= 2048  # Claude's plugin directory
