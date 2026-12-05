"""The plugin's hooks : `teach-vault hook record` (PostToolUse) and `teach-vault hook stop` (Stop).

Plugin hooks fire in every session where the plugin is enabled, in any project : `record` only notes
which `teach-them` vault an edit touched, and exits at once for any other file. `stop` rebuilds the
plan and checks each recorded vault once, at the end of the turn : in the middle of a turn, links
point to notes not written yet, and rewriting the course note would make the model's next edit of
it fail.

The same commands serve every agent the plugin supports. Claude Code and Codex send the same kind
of event (`tool_input`, `session_id`, `stop_hook_active`; Codex edits files with `apply_patch`,
whose patch names them). Antigravity sends camelCase fields (`toolCall.args`, `conversationId`,
`continuationActive`), always reads JSON on stdout, and ignores exit codes : `--format antigravity`
answers it in its own terms.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Optional, TextIO

DATA_ENV = "CLAUDE_PLUGIN_DATA"
OTHER_DATA_ENV = "PLUGIN_DATA"
"""The plugin's data folder in Codex and Antigravity (Codex also sets CLAUDE_PLUGIN_DATA)."""
PATH_KEYS = {"file_path", "filePath", "path", "Path", "file", "target_file", "targetFile", "TargetFile", "AbsolutePath"}
"""Keys of a tool's arguments that hold the path of the edited file, across agents (Antigravity : `Path`)."""
PATCH_FILE = re.compile(r"^\*\*\* (?:Add|Update) File: (.+?)\s*$|^\*\*\* Move to: (.+?)\s*$", re.MULTILINE)
"""The files an `apply_patch` (Codex) writes."""
NOTE_PREFIX = "note\t"
"""A line of the pending file naming a note written in the turn, the other lines being the vaults to check."""
MAX_LINES = 40
"""Failures printed at most, so that a broken vault doesn't flood the model."""


def _pending_file(session_id: str) -> Optional[Path]:
    data = os.environ.get(DATA_ENV) or os.environ.get(OTHER_DATA_ENV)
    if not data:
        return None
    name = re.sub(r"[^A-Za-z0-9_-]", "_", session_id or "session")
    return Path(data) / "teach-them" / f"pending-{name}.txt"


def _read_input(stdin: TextIO) -> dict:
    try:
        data = json.load(stdin)
    except (json.JSONDecodeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _pending(file: Path) -> list[str]:
    try:
        return [line for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:
        return []


def _session(event: dict) -> str:
    return str(event.get("session_id") or event.get("conversationId") or "")


def _edited_paths(event: dict) -> list[str]:
    """The files a tool call wrote : the path arguments of the call, and the files its patch names."""
    tool_call = event.get("toolCall")
    arguments = event.get("tool_input") or (tool_call.get("args") if isinstance(tool_call, dict) else None) or {}
    found: list[str] = []

    def walk(value, key: str = "") -> None:
        if isinstance(value, dict):
            for name, item in value.items():
                walk(item, str(name))
        elif isinstance(value, list):
            for item in value:
                walk(item, key)
        elif isinstance(value, str):
            if key in PATH_KEYS:
                found.append(value)
            found.extend(next(group for group in match if group) for match in PATCH_FILE.findall(value))

    walk(arguments)
    return list(dict.fromkeys(path.strip() for path in found if path.strip()))


def _cwd(event: dict) -> str:
    workspaces = event.get("workspacePaths")
    first = workspaces[0] if isinstance(workspaces, list) and workspaces else None
    return str(event.get("cwd") or first or ".")


def record(stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout, agent: str = "claude") -> int:
    """PostToolUse on the tools that write files : remembers the vault of each edited note, if it is a `teach-them` vault."""
    try:
        _record(_read_input(stdin))
    finally:
        if agent == "antigravity":
            json.dump({}, stdout)
    return 0


def _record(event: dict) -> None:
    paths = [path for path in _edited_paths(event) if path.endswith(".md")]
    if not paths:
        return
    file = _pending_file(_session(event))
    if file is None:
        return
    from teach_me.vault.notes import find_vault

    pending = _pending(file)
    for path in paths:
        target = Path(path)
        if not target.is_absolute():
            target = Path(_cwd(event)) / target
        vault = find_vault(target)
        if vault is None:
            continue
        for line in (str(vault), f"{NOTE_PREFIX}{target}"):  # the vault to check, and the note written in this turn
            if line in pending:
                continue
            pending.append(line)
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("a", encoding="utf-8") as out:
                out.write(f"{line}\n")


def _failures(vault_path: Path, notes: list[Path]) -> list[str]:
    """Rebuilds the plan and the blank lines before the tables, then checks the vault, and the layout of the notes written
    in the turn : the notes written before keep their layout until they are next edited."""
    from teach_me.vault import plan
    from teach_me.vault.check import check, layout
    from teach_me.vault.notes import Vault
    from teach_me.vault.style import blank_lines_before_tables

    plan.write(plan.rebuild(Vault(vault_path)))
    blank_lines_before_tables(Vault(vault_path))
    vault = Vault(vault_path)
    return check(vault) + layout(vault, notes)


def stop(stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout, stderr: TextIO = sys.stderr, agent: str = "claude") -> int:
    """Stop : rebuilds the plan of each recorded vault, then checks it.

    The first time something fails, the model is sent back to fix the failures before handing back,
    and the vault stays recorded : exit 2 with the failures on stderr (Claude Code, Codex), or
    `{"decision": "continue", "reason": ...}` (Antigravity). When the model already had its chance
    (`stop_hook_active`, `continuationActive`), the remaining failures are shown to the user without
    blocking again.
    """
    event = _read_input(stdin)
    antigravity = agent == "antigravity"
    answer: dict = {}
    try:
        return _stop(event, stdout, stderr, antigravity, answer)
    finally:
        if antigravity:
            json.dump(answer, stdout)


def _stop(event: dict, stdout: TextIO, stderr: TextIO, antigravity: bool, answer: dict) -> int:
    file = _pending_file(_session(event))
    if file is None:
        return 0
    lines = _pending(file)
    vaults = [Path(line) for line in lines if not line.startswith(NOTE_PREFIX)]
    notes = [Path(line.removeprefix(NOTE_PREFIX)) for line in lines if line.startswith(NOTE_PREFIX)]
    if not vaults:
        return 0
    report = []
    for vault in vaults:
        if not vault.is_dir():
            continue
        failures = _failures(vault, notes)
        if failures:
            shown = failures[:MAX_LINES] + ([f"... and {len(failures) - MAX_LINES} more"] if len(failures) > MAX_LINES else [])
            report.append(f"teach-vault check {vault} : {len(failures)} failure(s)\n" + "\n".join(f"- {line}" for line in shown))
    active = event.get("stop_hook_active") or event.get("continuationActive")
    if report and not active:
        reason = "\n\n".join(report) + "\n\nFix these in the notes (the generated tables come from their properties), then hand back."
        if antigravity:
            answer.update(decision="continue", reason=reason)
            return 0
        print(reason, file=stderr)
        return 2
    file.unlink(missing_ok=True)
    if report:
        message = "teach-them : the vault still has failures, run teach-vault check to see them.\n\n" + "\n\n".join(report)
        if antigravity:
            answer.update(systemMessage=message)
        else:
            json.dump({"systemMessage": message}, stdout)
    return 0
