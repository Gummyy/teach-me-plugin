#!/usr/bin/env bash
# The teach-them hooks in Antigravity (hooks.json) : `record` after a file edit, `stop` at the end
# of a turn. Antigravity runs hooks from the plugin root with PLUGIN_DATA set (the MCP server's folder,
# kept as the fallback), and wants JSON on stdout whatever happens.
cd "$(dirname "$0")/.." || { echo '{}'; exit 0; }
export PLUGIN_DATA="${PLUGIN_DATA:-$HOME/.gemini/antigravity-cli/plugin_data/teach-me}"
export UV_PROJECT_ENVIRONMENT="$PLUGIN_DATA/venv"
uv run --quiet --frozen --project ./teach-me-mcp teach-vault hook "$1" --format antigravity || echo '{}'
