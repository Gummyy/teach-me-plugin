"""Migration 7 : every note of the tools gets `cssclasses: [teach-me, teach-me-<type>]`, which the teach-me snippet styles.

`vault.write` adds them : the migration writes every note of the tools again. The Obsidian settings themselves are
only written when the student agrees (`setup_obsidian`).
"""

from __future__ import annotations

from teach_me import obsidian
from teach_me.database import dashboards, vault


def run() -> list[str]:
    root = vault.vault_path()
    paths = [path for folder in ("users", "projects", "skills", "courses") for path in sorted((root / folder).rglob("*.md"))]
    if dashboards.home_file().is_file():
        paths.append(dashboards.home_file())
    changes = []
    for document in vault.read_all(paths):
        if document.metadata.get("type") not in obsidian.TYPES:
            continue  # a note of the student : left as it is
        before = list(document.metadata.get("cssclasses") or []) if isinstance(document.metadata.get("cssclasses"), list) else document.metadata.get("cssclasses")
        vault.write(document)
        if document.metadata.get("cssclasses") != before:
            changes.append(f"{vault.relative(document.path)} : cssclasses")
    return changes
