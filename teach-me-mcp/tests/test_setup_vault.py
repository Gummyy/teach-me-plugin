"""scripts/setup_vault.py : what a vault needs for cloud sessions, the install guide included."""

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "setup_vault.py"
spec = importlib.util.spec_from_file_location("setup_vault", SCRIPT)
setup_vault = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup_vault)


def test_writes_what_a_cloud_session_needs(tmp_path):
    setup_vault.main([str(tmp_path)])
    assert (tmp_path / ".claude" / "skills" / "teach-me" / "SKILL.md").is_file()
    assert (tmp_path / ".claude" / "skills" / "shared" / "setup.md").is_file()
    assert json.loads((tmp_path / ".mcp.json").read_text())["mcpServers"]["teach-me"]["command"] == "uvx"
    assert (tmp_path / ".claude" / "hooks" / "sync_vault.sh").is_file() and (tmp_path / "CLAUDE.md").is_file()


def test_the_setup_reference_links_to_the_copied_guide(tmp_path):
    setup_vault.main([str(tmp_path)])
    reference = tmp_path / ".claude" / "skills" / "shared" / "setup.md"
    assert "](../../GETTING_STARTED.md)" in reference.read_text(encoding="utf-8")
    assert (reference.parent / "../../GETTING_STARTED.md").resolve().is_file()
