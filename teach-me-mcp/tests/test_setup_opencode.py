"""scripts/setup_opencode.py : the skills and the MCP server of the plugin, added to OpenCode's config."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "setup_opencode.py"
spec = importlib.util.spec_from_file_location("setup_opencode", SCRIPT)
setup_opencode = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup_opencode)


@pytest.fixture
def config_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    return tmp_path / "config" / "opencode"


def test_creates_the_config(config_home, tmp_path):
    assert setup_opencode.main([str(tmp_path / "vault")]) == 0
    config = json.loads((config_home / "opencode.json").read_text())
    assert config["$schema"] == "https://opencode.ai/config.json"
    assert config["skills"] == [(SCRIPT.parents[1] / "skills").as_posix()]
    server = config["mcp"]["servers"]["teach-me"]
    assert server["type"] == "local" and server["protocol"] == "legacy" and server["command"][0] == "uv" and server["command"][-1] == "teach-me-mcp"
    assert (SCRIPT.parents[1] / "teach-me-mcp").as_posix() in server["command"]
    assert server["environment"] == {"TEACHME_VAULTS": (tmp_path / "vault").resolve().as_posix()}


def test_keeps_the_rest_of_the_config_and_runs_twice(config_home, tmp_path):
    config_home.mkdir(parents=True)
    existing = {"model": "x/y", "skills": ["/other"], "mcp": {"servers": {"docs": {"type": "remote", "url": "https://e.com"}}}}
    (config_home / "opencode.json").write_text(json.dumps(existing))
    setup_opencode.main([str(tmp_path / "vault")])
    setup_opencode.main([str(tmp_path / "vault2")])
    config = json.loads((config_home / "opencode.json").read_text())
    assert config["model"] == "x/y" and config["skills"][0] == "/other" and len(config["skills"]) == 2
    assert set(config["mcp"]["servers"]) == {"docs", "teach-me"}
    assert config["mcp"]["servers"]["teach-me"]["environment"]["TEACHME_VAULTS"].endswith("vault2")


def test_prints_the_snippet_for_a_config_with_comments(config_home, tmp_path, capsys):
    config_home.mkdir(parents=True)
    (config_home / "opencode.jsonc").write_text('{\n  // my model\n  "model": "x/y"\n}\n')
    assert setup_opencode.main([str(tmp_path / "vault")]) == 1
    assert "// my model" in (config_home / "opencode.jsonc").read_text()
    printed = capsys.readouterr().out
    assert json.loads(printed[printed.index("{"):])["mcp"]["servers"]["teach-me"]["type"] == "local"
