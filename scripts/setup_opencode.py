"""Adds the skills and the MCP server of this plugin to OpenCode, which has no plugin marketplace.

OpenCode reads skills from the folders listed in its `skills` config, and MCP servers from
`mcp.servers`. This script adds both to the global config, `~/.config/opencode/opencode.json`
(or `opencode.jsonc` if that's the one you have), pointing to this clone of the plugin :

    python scripts/setup_opencode.py /path/to/your/vaults

Keep the clone where it is : OpenCode reads the skills and runs the server from it. To update,
`git pull` in the clone. Run the script again only if you moved the clone or the folder of your vaults.

A config with comments (JSONC) can't be rewritten without losing them : the script then prints
what to add, for you to paste. Only the standard library is used, so any Python 3.10+ works.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
SCHEMA = "https://opencode.ai/config.json"


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "opencode"


def config_file() -> Path:
    """The global config to update : the existing one, else a new opencode.json."""
    folder = config_dir()
    for name in ("opencode.jsonc", "opencode.json"):
        if (folder / name).is_file():
            return folder / name
    return folder / "opencode.json"


def server(vaults: Path) -> dict:
    # "legacy" : OpenCode 2.4 picks the protocol itself, and fails with this server : with no value, it
    # sees the 2026-07-28 protocol and then refuses its own initialize handshake ; with "2026-07-28",
    # the connection closes. The `initialize` handshake of "legacy", which the server also speaks, works.
    return {
        "type": "local",
        "protocol": "legacy",
        "command": ["uv", "run", "--quiet", "--frozen", "--project", (PLUGIN_ROOT / "teach-me-mcp").as_posix(), "teach-me-mcp"],
        "environment": {"TEACHME_VAULTS": vaults.as_posix()},
    }


def merge(config: dict, vaults: Path) -> dict:
    """Adds the skills folder and the server to a config, keeping everything else."""
    config.setdefault("$schema", SCHEMA)
    skills = PLUGIN_ROOT.joinpath("skills").as_posix()
    paths = config.get("skills")
    if isinstance(paths, dict):  # the deprecated {"paths": [...], "urls": [...]} form
        paths = paths.setdefault("paths", [])
    elif not isinstance(paths, list):
        paths = config["skills"] = []
    if skills not in paths:
        paths.append(skills)
    config.setdefault("mcp", {}).setdefault("servers", {})["teach-me"] = server(vaults)
    return config


def snippet(vaults: Path) -> str:
    return json.dumps(merge({}, vaults), indent=2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("vaults", type=Path, help="folder of your vaults : it holds teach-me, the vault of the courses you learn, and teach-them, the vaults of the courses you prepare (created if it doesn't exist)")
    args = parser.parse_args(argv)
    vaults = args.vaults.expanduser().resolve()

    path = config_file()
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    try:
        config = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError:
        config = None
    if not isinstance(config, dict):
        print(f"{path} can't be read as plain JSON (comments ?) : add this to it yourself.\n")
        print(snippet(vaults))
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(merge(config, vaults), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"teach-me added to {path} : the skills of {PLUGIN_ROOT / 'skills'}, and the MCP server with the vaults of {vaults}.")
    print("Start OpenCode again to load them.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
