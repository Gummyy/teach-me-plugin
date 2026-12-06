"""Changing the plan of a course : picking, dropping, moving and swapping steps, and the templates of a new step.

The plan is the properties of the step notes (`status`, `day`, `half_day`, `order`, `duration`, `date`) : the teacher changes
them in Obsidian (in the cells of the views of Home.md, or in the properties of a note), or asks the agent, who runs

    teach-vault set <vault> <step> status=chosen day=3 half_day=morning order=2.5
    teach-vault swap <vault> <step> <step>

then `teach-vault plan` writes the tables again. Nothing here blocks : a half day too full or too empty, a duration the
teacher changed, are only warnings of `teach-vault check`.

`order` is the position of a step in its half day : any number. A step without one goes at the end of its half day, and
2.5 goes between 2 and 3, 0 before 1 : `teach-vault plan` numbers the chosen steps of every half day 1, 2, 3 again.

A step of the teacher's own is a note like the others : `templates/` holds one per kind of step, for Obsidian's core
Templates plugin (*Templates : Insert template*, in a new note). A step without a `status` is chosen.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from teach_me.vault import markdown
from teach_me.vault.notes import HALF_DAYS, STEPS, Note, Vault

STATUSES = ("chosen", "proposed", "dropped")
EDITABLE = ("status", "day", "half_day", "order", "duration", "date")
"""The properties of a step that place it in the plan."""
SWAPPED = ("day", "half_day", "order", "date")
TEMPLATES_FOLDER = "templates"

_TEACHER_BLOCK = "%% teacher:start %%\n{sections}\n%% teacher:end %%"
_EXAM_SECTIONS = (
    "## Expected outcome\n\n> [!todo] To write\n\n"
    "## Correction\n\n> [!todo] To write\n\n"
    "## Tips to guide the students\n\n> [!todo] To write"
)
_BODIES = {
    "class": "## Goal\n\n\n\n## Content\n\n\n\n## Next\n\n\n\n" + _TEACHER_BLOCK.format(sections="## Questions to ask the room\n\n"),
    "activity": "## Instructions for the students\n\n\n\n"
    + _TEACHER_BLOCK.format(sections="## Goal\n\n\n\n## Run sheet\n\n\n\n## Debrief\n\n"),
    "autonomy": "## Goal\n\n\n\n## Suggested steps\n\n\n\n## Stuck ?\n\n\n\n## Team log\n\n",
    "quiz": "## Instructions for the students\n\n\n\n" + _TEACHER_BLOCK.format(sections=_EXAM_SECTIONS),
    "deliverable": "## Instructions for the students\n\n\n\n" + _TEACHER_BLOCK.format(sections=_EXAM_SECTIONS),
    "presentation": "## Instructions for the students\n\n\n\n" + _TEACHER_BLOCK.format(sections=_EXAM_SECTIONS),
}
_DURATIONS = {"class": 45, "activity": 60, "autonomy": 180, "quiz": 15, "deliverable": 0, "presentation": 120}


def template(kind: str) -> str:
    """The template of a new step of this kind, for Obsidian's core Templates plugin (`{{title}}` is the note's name)."""
    lines = [
        "---",
        f"type: {kind}",
        "audience: student",
        "course:",
        "description:",
        "day:",
        "half_day: morning",
        "order:",
        f"duration: {_DURATIONS[kind]}" if _DURATIONS[kind] else "duration:",
        "status: chosen",
        "skills: []",
        f"cssclasses: [teach-me, teach-me-{kind}]",
        "---",
        "",
        "# {{title}}",
        "",
        _BODIES[kind].rstrip("\n"),
        "",
    ]
    return "\n".join(lines)


def write_templates(root: Path) -> list[str]:
    """Writes the templates of the steps that are missing (a template the teacher changed is kept), and points the core
    Templates plugin to their folder when it has no folder yet. Returns the files written, relative to the vault."""
    changes = []
    folder = root / TEMPLATES_FOLDER
    for kind in STEPS:
        path = folder / f"{kind}.md"
        if not path.is_file():
            folder.mkdir(parents=True, exist_ok=True)
            path.write_text(template(kind), encoding="utf-8", newline="\n")
            changes.append(path.relative_to(root).as_posix())
    settings = root / ".obsidian" / "templates.json"
    try:
        current = json.loads(settings.read_text(encoding="utf-8")) if settings.is_file() else {}
    except ValueError:
        return changes  # the teacher's settings, broken by hand : never overwritten
    if isinstance(current, dict) and not current.get("folder"):
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(json.dumps({**current, "folder": TEMPLATES_FOLDER}, indent=2) + "\n", encoding="utf-8", newline="\n")
        changes.append(settings.relative_to(root).as_posix())
    return changes


class EditError(ValueError):
    """A step that can't be found, or a value that can't be set."""


def find_step(vault: Vault, name: str) -> Note:
    """A step by its file name (with or without .md) or its title, case ignored."""
    wanted = name.removesuffix(".md").strip().lower()
    steps = [note for note in vault.notes.values() if note.type in STEPS]
    found = [note for note in steps if note.stem.lower() == wanted] or [note for note in steps if note.title.lower() == wanted]
    if len(found) == 1:
        return found[0]
    if not found:
        close = sorted(note.stem for note in steps if wanted in note.stem.lower() or wanted in note.title.lower())
        raise EditError(f"No step '{name}'." + (f" Did you mean : {', '.join(close)} ?" if close else ""))
    raise EditError(f"Several steps are called '{name}' : {', '.join(sorted(note.stem for note in found))}. Use the file name.")


def parse_value(key: str, raw: str) -> Any:
    """The value of a property of the plan, checked. An empty value removes the property."""
    raw = raw.strip()
    if key not in EDITABLE:
        raise EditError(f"'{key}' isn't a property of the plan : use one of {', '.join(EDITABLE)}.")
    if raw == "":
        return None
    if key == "status":
        if raw not in STATUSES:
            raise EditError(f"status '{raw}' : use one of {', '.join(STATUSES)}.")
        return raw
    if key == "half_day":
        if raw not in HALF_DAYS:
            raise EditError(f"half_day '{raw}' : use one of {', '.join(HALF_DAYS)}.")
        return raw
    if key == "date":
        return raw
    try:
        number = float(raw)
    except ValueError:
        raise EditError(f"{key} '{raw}' isn't a number.") from None
    if key in ("day", "duration"):
        if not number.is_integer() or number < 0:
            raise EditError(f"{key} '{raw}' : a whole number.")
        return int(number)
    return int(number) if number.is_integer() else number


def set_properties(note: Note, values: dict[str, Any]) -> None:
    """Writes properties into the frontmatter of a note, line by line (the rest of the note is kept as it is)."""
    text = note.text
    for key, value in values.items():
        text = markdown.set_property(text, key, value)
    note.path.write_text(text, encoding="utf-8", newline="\n")


def set_step(vault: Vault, name: str, assignments: list[str]) -> tuple[Note, dict[str, Any]]:
    """Sets properties of the plan on a step : `key=value` assignments. Returns the step and the values set."""
    note = find_step(vault, name)
    values = {}
    for assignment in assignments:
        key, separator, raw = assignment.partition("=")
        if not separator:
            raise EditError(f"'{assignment}' : write key=value, e.g. status=chosen.")
        values[key.strip()] = parse_value(key.strip(), raw)
    if not values:
        raise EditError(f"Nothing to set : give key=value pairs among {', '.join(EDITABLE)}.")
    set_properties(note, values)
    return note, values


def swap(vault: Vault, first: str, second: str) -> tuple[Note, Note]:
    """Swaps the places of two steps in the plan : their day, half day, order and date."""
    one, other = find_step(vault, first), find_step(vault, second)
    if one.path == other.path:
        raise EditError("The two steps are the same note.")
    set_properties(one, {key: other.get(key) for key in SWAPPED})
    set_properties(other, {key: one.get(key) for key in SWAPPED})
    return one, other
