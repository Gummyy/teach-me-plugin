"""`teach-vault export` : the student version of a `teach-them` vault."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from teach_me import obsidian
from teach_me.vault import markdown
from teach_me.vault.home import BASE as TEACHER_BASE
from teach_me.vault.notes import Vault, files


class ExportError(Exception):
    pass


@dataclass
class Exported:
    copied: int
    left_out: int
    unlinked: int


def unlink_removed(text: str, removed: set[str]) -> tuple[str, int]:
    """Turns the links to removed notes into plain text : their alias, else the note name."""
    pieces, last, count = [], 0, 0
    for found in markdown.links(text):
        if found.note not in removed:
            continue
        pieces += [text[last : found.start], found.alias or found.note]
        last = found.start + len(found.raw)
        count += 1
    return "".join(pieces) + text[last:], count


def export(source: Path, destination: Path, force: bool = False) -> Exported:
    """Copies the vault without the teacher notes and the teacher blocks. The students get the Obsidian settings of a
    `teach-me` vault (the student profile), in the colours of the teacher's vault, and their course note opens first.

    Raises:
        ExportError: when a teacher block is broken, when the destination is inside the vault, or exists without `force`
    """
    vault = Vault(source)
    from teach_me.vault.check import teacher_markers

    broken = teacher_markers(vault)
    if broken:
        raise ExportError("Some teacher blocks are broken : the students could see the teacher's text. Fix them first :\n" + "\n".join(f"- {line}" for line in broken))
    destination = destination.resolve()
    if destination == vault.root or vault.root in destination.parents:
        raise ExportError("The destination must be outside the teacher's vault.")
    if destination.exists():
        if not force:
            raise ExportError(f"{destination} exists. Use --force to replace it.")
        shutil.rmtree(destination)

    teacher = {note.path for note in vault.notes.values() if note.teacher_only}
    removed = {path.stem for path in teacher}
    copied = unlinked = 0
    for path in files(vault.root):
        if path in teacher or path.relative_to(vault.root).as_posix() == TEACHER_BASE:
            continue
        target = destination / path.relative_to(vault.root)
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".md":
            text, count = unlink_removed(markdown.remove_teacher_blocks(path.read_text(encoding="utf-8")), removed)
            target.write_text(text, encoding="utf-8", newline="\n")
            unlinked += count
        else:
            shutil.copy2(path, target)
        copied += 1
    courses = [note for note in vault.courses() if note.path not in teacher]
    home = courses[0].relative if courses else None
    obsidian.apply(destination, "student", obsidian.current_scheme(vault.root), home=home)
    return Exported(copied, len(teacher), unlinked)
