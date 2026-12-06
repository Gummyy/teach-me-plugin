"""Migrations of a `teach-them` vault : what each version of the plugin changes in a teacher's vault.

The version of a teacher's vault is written in `.teach-them/version`, apart from the `.teach-me/version` of a student's
vault : the two kinds of vaults change at their own pace. A vault without the file is at version 0 when it already holds
a course, and at the current version when it is new (`teach-vault init` writes it).

`MIGRATIONS[n]` brings a vault from version n to version n + 1, and returns what it changed. Before running them, the
notes, the views and Home.md are copied into `.teach-them/backups/<date>/`, so that nothing is ever lost.

Every layout change of the vault must come with its migration, and its test on a vault of the previous version.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Callable

from teach_me import obsidian
from teach_me.vault.home import HOME, write_home

FOLDER = ".teach-them"


def _migration_1(root: Path) -> list[str]:
    """Version 1 : the teacher's Home.md and its views, opened with the vault instead of teacher.md."""
    changes = obsidian.apply(root, "teacher") + write_home(root)
    homepage = root / obsidian.FOLDER / "plugins" / obsidian.HOMEPAGE_PLUGIN / "data.json"
    try:
        data = json.loads(homepage.read_text(encoding="utf-8"))
        main = data["homepages"]["Main Homepage"]
    except (OSError, ValueError, KeyError, TypeError):
        return changes
    if main.get("value") in ("teacher.md", "teacher"):
        main["value"] = HOME
        homepage.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        changes.append(homepage.relative_to(root).as_posix())
    return changes


def _migration_2(root: Path) -> list[str]:
    """Version 2 : the templates of a new step, for the teacher's own activities (see `teach_me.vault.editing`), and the
    teacher's Guide.md, linked from Home."""
    from teach_me.vault.editing import write_templates

    return write_templates(root) + write_home(root)


MIGRATIONS: list[Callable[[Path], list[str]]] = [_migration_1, _migration_2]
"""MIGRATIONS[n] brings a vault from version n to version n + 1."""


def current_version() -> int:
    return len(MIGRATIONS)


def version_file(root: Path) -> Path:
    return root / FOLDER / "version"


def write_version(root: Path, version: int) -> None:
    path = version_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{version}\n", encoding="utf-8", newline="\n")


def vault_version(root: Path) -> int:
    """The version of a teacher's vault : 0 for a vault written before versions existed, the current one for a new vault."""
    path = version_file(root)
    if path.is_file():
        try:
            return int(path.read_text(encoding="utf-8").strip())
        except ValueError:
            return 0
    return 0 if any((root / "courses").glob("*/*.md")) else current_version()


def outdated(root: Path) -> str | None:
    """What to tell the teacher when the vault isn't at the current version, or None."""
    version, current = vault_version(root), current_version()
    if version < current:
        return f"this vault is at version {version} of teach-them, the plugin at {current} : run `teach-vault migrate` on it"
    if version > current:
        return f"this vault was written by a newer teach-them (version {version}, the plugin knows {current}) : update the plugin"
    return None


def _backup(root: Path) -> Path:
    target = root / FOLDER / "backups" / datetime.now().strftime("%Y-%m-%d-%H%M%S")
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if not path.is_file() or relative.parts[0] in (FOLDER, obsidian.FOLDER, ".git", ".trash"):
            continue
        if path.suffix in (".md", ".base"):
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
    return target


def migrate(root: Path) -> dict:
    """Brings a teacher's vault to the current version. Returns {"from", "to", "backup", "changes"}."""
    version, current = vault_version(root), current_version()
    if version >= current:
        return {"from": version, "to": version, "backup": None, "changes": []}
    backup = _backup(root)
    changes: list[str] = []
    for number in range(version, current):
        changes += MIGRATIONS[number](root)
        write_version(root, number + 1)
    return {"from": version, "to": current, "backup": backup.relative_to(root).as_posix(), "changes": changes}
