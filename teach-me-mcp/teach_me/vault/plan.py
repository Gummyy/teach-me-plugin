"""`teach-vault plan` : the generated tables of the course notes, rebuilt from the properties of the notes.

A course note keeps its generated tables between Obsidian comments, which reading view hides :

    %% plan:start %% ... %% plan:end %%        every chosen step, half day by half day
    %% extras:start %% ... %% extras:end %%    the proposed activities, to pick from
    %% skills:start %% ... %% skills:end %%    every skill, where it is taught and where it is evaluated
    %% dropped:start %% ... %% dropped:end %%  the steps the teacher dropped, to pick again (optional)
    %% flowchart:start %% ... %% flowchart:end %%  the plan as a mermaid flowchart, the extras dotted (optional)

and a day note of the teacher (`type: instructions` with a `day`) may hold the steps of its day :

    %% day:start %% ... %% day:end %%          the chosen steps of the day, in order

A block missing from a note is left out. `plan` also numbers the chosen steps of every half day 1, 2, 3 again, in their
order (see `teach_me.vault.editing`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from teach_me.vault import markdown
from teach_me.vault.notes import EXAMS, ICONS, Note, Vault

HEADER = "| Day | Half day | Step | Type | Duration | Description | Skills | Status |\n| --- | --- | --- | --- | --- | --- | --- | --- |"
BLOCKS = ("plan", "skills")
"""The blocks every course note has : `plan` says when one is missing."""
OPTIONAL_BLOCKS = ("extras", "dropped", "flowchart")
"""Blocks a course note may leave out : a course exported for a teacher (`export --teacher`) has no extras left."""
HALF_LABELS = {"morning": "AM", "afternoon": "PM", "day": ""}
GROUPED = ("class", "activity", "quiz", "autonomy")
"""The steps drawn inside the node of their half day ; a deliverable and a presentation get a node of their own."""


def _label(text: str) -> str:
    return '"' + text.replace('"', "#quot;") + '"'


def flowchart(vault: Vault, course: Note, extras: bool = True) -> str:
    """The plan as a mermaid flowchart : a rectangle per half day with the teacher, a rounded one per half day of autonomy,
    a rhombus per deliverable, a double circle for the presentation, joined in order ; the extras joined with dotted edges
    to their half day, when `extras`."""
    lines, previous, nodes = ["```mermaid", "flowchart LR"], None, {}
    groups: dict[tuple, list[Note]] = {}
    for step in vault.steps(course, ("chosen",)):
        groups.setdefault((step.day(), str(step.get("half_day") or "")), []).append(step)
    for index, ((day, half), steps) in enumerate(groups.items()):
        node = f"H{index}"
        grouped = [step for step in steps if step.type in GROUPED]
        if grouped:
            name = " ".join(part for part in (f"Day {day if day != 99 else '?'}", HALF_LABELS.get(half, half)) if part)
            label = _label(f"{name} · {' · '.join(step.title for step in grouped)}")
            shape = f"({label})" if all(step.type == "autonomy" for step in grouped) else f"[{label}]"
            lines.append(f"\t{node}{shape}")
            if previous:
                lines.append(f"\t{previous} --> {node}")
            previous = nodes[(day, half)] = node
        for number, step in enumerate(step for step in steps if step.type not in GROUPED):
            other = f"{node}x{number}"
            shape = f"((({_label(step.title)})))" if step.type == "presentation" else f"{{{_label(step.title)}}}"
            lines.append(f"\t{other}{shape}")
            if previous:
                lines.append(f"\t{previous} --> {other}")
            previous = other
            nodes.setdefault((day, half), other)
    if extras:
        for number, step in enumerate(vault.steps(course, ("proposed",))):
            key = (step.day(), str(step.get("half_day") or ""))
            anchor = nodes.get(key) or next((nodes[k] for k in sorted(nodes, reverse=True) if k[0] <= key[0]), None)
            lines.append(f"\tX{number}[{_label('Extra · ' + step.title)}]")
            if anchor:
                lines.append(f"\t{anchor} -.-> X{number}")
    return "\n".join(lines + ["```"])
DAY_HEADER = "| Half day | # | Step | Type | Duration | Description |\n| --- | --- | --- | --- | --- | --- |"


def cell(value) -> str:
    """A table cell : no line break, and the `|` escaped."""
    text = "" if value is None else str(value)
    return re.sub(r"(?<!\\)\|", r"\\|", " ".join(text.split()))


def link(note: Note) -> str:
    return f"[[{note.stem}\\|{cell(note.title)}]]"


def skill_links(vault: Vault, step: Note) -> str:
    names = step.links_to("skills")
    return ", ".join(link(vault.notes[name]) if name in vault.notes else f"[[{name}]]" for name in names)


def day_cell(step: Note, course: Optional[Note] = None) -> str:
    """The day of a step, with its date : its own `date`, else the one the course gives that day in `dates`."""
    day = step.get("day", "")
    date = step.get("date")
    dates = course.get("dates") if course is not None else None
    if not date and isinstance(dates, list) and step.day() != 99 and 1 <= step.day() <= len(dates):
        date = dates[step.day() - 1]
    return cell(f"{day} · {date}" if date and day != "" else date or day)


def duration(step: Note) -> str:
    """The duration of a step, empty for none (a deliverable handed in takes no time of the day)."""
    value = step.get("duration")
    return "" if value in (None, "", 0, "0") else cell(value)


def row(vault: Vault, step: Note, course: Optional[Note] = None) -> str:
    cells = [
        day_cell(step, course),
        cell(step.get("half_day", "")),
        link(step),
        ICONS[step.type],
        duration(step),
        cell(step.get("description", "")),
        skill_links(vault, step),
        cell(step.status),
    ]
    return "| " + " | ".join(cells) + " |"


def table(vault: Vault, steps: list[Note], course: Optional[Note] = None) -> str:
    return "\n".join([HEADER, *(row(vault, step, course) for step in steps)])


def day_table(vault: Vault, course: Note, day: int) -> str:
    """The chosen steps of a day, in order : the list a day note of the teacher starts with."""
    steps = [step for step in vault.steps(course, ("chosen",)) if step.day() == day]
    rows = [f"| {cell(step.get('half_day', ''))} | {cell(step.get('order', ''))} | {link(step)} | {ICONS[step.type]} | {duration(step)} | {cell(step.get('description', ''))} |" for step in steps]
    return "\n".join([DAY_HEADER, *rows]) if rows else "No step is chosen for this day yet."


def coverage(vault: Vault, course: Note) -> dict[str, tuple[list[Note], list[Note]]]:
    """For every skill of the course : the chosen steps that teach it, and the chosen exams that evaluate it."""
    chosen = vault.steps(course, ("chosen",))
    result = {}
    for skill in vault.skills(course):
        uses = [step for step in chosen if skill.stem in step.links_to("skills")]
        result[skill.stem] = ([s for s in uses if s.type not in EXAMS], [s for s in uses if s.type in EXAMS])
    return result


def skills_table(vault: Vault, course: Note) -> str:
    short = lambda step: f"{link(step)} (day {step.get('day', '?')})"  # noqa: E731
    lines, section = [], object()
    for stem, (taught, evaluated) in coverage(vault, course).items():
        skill = vault.notes[stem]
        if skill.get("section") != section:
            section = skill.get("section")
            lines += ["", f"### {section}" if section else "### Skills", "", "| Skill | Taught in | Evaluated in |", "| --- | --- | --- |"]
        lines.append(f"| {link(skill)} | {', '.join(map(short, taught))} | {', '.join(map(short, evaluated)) or '⚠️ not evaluated'} |")
    return "\n".join(lines).strip("\n")


def render(vault: Vault, course: Note) -> dict[str, str]:
    return {
        "plan": table(vault, vault.steps(course, ("chosen",)), course),
        "extras": table(vault, vault.steps(course, ("proposed",)), course),
        "skills": skills_table(vault, course),
        "dropped": table(vault, vault.steps(course, ("dropped",)), course),
        "flowchart": flowchart(vault, course),
    }


def replace_block(text: str, name: str, content: str) -> tuple[str, bool]:
    """Replaces the content of a generated block. Returns the new text, and whether the block exists.

    The content stands between two blank lines : Obsidian renders a table only after a blank line, even after a comment."""
    pattern = re.compile(rf"(^%% {name}:start %%[ \t]*\n).*?(^%% {name}:end %%)", re.DOTALL | re.MULTILINE)
    if not pattern.search(text):
        return text, False
    return pattern.sub(lambda m: m.group(1) + "\n" + content.strip("\n") + "\n\n" + m.group(2), text, count=1), True


@dataclass
class Result:
    course: Note
    """The note rebuilt : a course note, or a day note of the teacher."""
    new_text: str
    missing: list[str] = field(default_factory=list)
    """The blocks the course note doesn't have."""

    @property
    def changed(self) -> bool:
        return self.new_text != self.course.text


def day_notes(vault: Vault, course: Note) -> list[tuple[Note, int]]:
    """The day notes of the teacher for a course, with their day."""
    found = []
    for note in vault.of_type("instructions"):
        if note.error or not vault.belongs(note, course):
            continue
        day = note.day()
        if day != 99:
            found.append((note, day))
    return found


def renumber(vault: Vault, course: Note) -> list[Result]:
    """The chosen steps of every half day numbered 1, 2, 3 in their order (2.5 between 2 and 3, a step without `order` at
    the end) : the notes whose `order` changes, with their new text. The notes in memory take the new order too."""
    results = []
    groups: dict[tuple, list[Note]] = {}
    for step in vault.steps(course, ("chosen",)):
        if not step.error:
            groups.setdefault((step.day(), str(step.get("half_day") or "")), []).append(step)
    for steps in groups.values():
        for position, step in enumerate(sorted(steps, key=Note.sort_key), start=1):
            if step.get("order") != position or isinstance(step.get("order"), bool):
                new_text = markdown.set_property(step.text, "order", position)
                results.append(Result(step, new_text))
                step.properties["order"] = position
    return results


def rebuild(vault: Vault) -> list[Result]:
    """The course notes, and the day notes of the teacher that have a `day` block, with their generated tables rebuilt, and
    the steps renumbered in their half days (see `renumber`). Writes nothing."""
    results = []
    for course in vault.courses():
        results += renumber(vault, course)
    for course in vault.courses():
        text, missing = course.text, []
        for name, content in render(vault, course).items():
            text, found = replace_block(text, name, content)
            if not found and name not in OPTIONAL_BLOCKS:
                missing.append(name)
        results.append(Result(course, text, missing))
        for note, day in day_notes(vault, course):
            text, found = replace_block(note.text, "day", day_table(vault, course, day))
            if found:
                results.append(Result(note, text))
    return results


def write(results: list[Result]) -> None:
    for result in results:
        if result.changed:
            result.course.path.write_text(result.new_text, encoding="utf-8", newline="\n")
