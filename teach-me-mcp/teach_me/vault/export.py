"""`teach-vault export` : the student version of a `teach-them` vault, laid out like a `teach-me` vault.

The students get :

- the notes they may see (see `Note.teacher_only`), without their teacher blocks, and only the steps the teacher chose :
  the extras and the dropped steps stay in the teacher's vault, and the links to them become text ;
- the properties of a `teach-me` note : `id`, `title` (and `name` for a course, a project, a skill), the position of each
  step in the plan as `order`, and a `status` the student moves on (`planned`, then `new` or `assigned`, then `read` or
  `done`), plus `source: teach-them`, which tells the `teach-me` tools this course is the teacher's ;
- a "My notes" section at the end of every note ;
- `Home.md` and the bases of `teach-me`, and `bases/class.base` : the views of a course of the teacher, embedded at the
  top of its note (next steps, plan, deliverables) instead of the teacher's tables ;
- `.teach-me/version`, so that the `teach-me` tools take the vault as it is, without migrating it ;
- the Obsidian settings of a `teach-me` vault, in the colours of the teacher's vault, Home opening first.

The steps of the days still to come are `planned`, and a quiz of such a day holds no question yet : the quizzes are
handed out on their day. The last day given out is `until_day`, else the last of the course's `dates` already reached,
else none : export again as the course goes.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Optional

import yaml

from teach_me import obsidian
from teach_me.database import blocks, dashboards
from teach_me.database.migrations import current_version
from teach_me.vault import markdown
from teach_me.vault.home import BASE as TEACHER_BASE
from teach_me.vault.notes import STEPS, Note, Vault, files
from teach_me.vault.plan import flowchart

SOURCE = "teach-them"
"""The `source` of every note of a student version : the `teach-me` tools leave these notes as they are."""
DASHBOARD = "class-dashboard"
"""The block of views at the top of a course note, in the student version."""
STUDENT_BASE = "class.base"
NAMED = ("course", "project", "skill")
"""The notes that `teach-me` names with a `name` property, as well as a `title`."""
TO_READ = ("class", "activity", "autonomy")
"""The steps a student reads or does (`new`, then `read`) ; the others are handed in (`assigned`, then `done`)."""
LEFT_OUT_BLOCKS = ("extras", "dropped", "plan")
"""The teacher's tables of a course note, left out of the student version : the views of `class.base` replace them."""

_IN_COURSE = "        - 'file.inFolder(this.file.folder)'"
_STEPS = "\n".join(f"            - 'type == \"{kind}\"'" for kind in STEPS)

CLASS_BASE = f"""# Written by teach-them : the views of a course prepared by your teacher, embedded in its note with ![[class.base#<view>]].
# `this` is the course note : its folder holds the notes of the course.
formulas:
  step: 'file.asLink(title)'
  kind: 'if(type == "class", "📖 class", if(type == "activity", "🤸 activity", if(type == "quiz", "❓ quiz", if(type == "autonomy", "🧭 autonomy", if(type == "deliverable", "📦 deliverable", "🎤 presentation")))))'
  progress: 'if(status == "read" || status == "done" || status == "corrected", "✅ done", if(status == "planned", "⏳ planned", if(status == "new", "📖 to do", "✍️ " + status)))'
properties:
  note.order:
    displayName: "#"
  note.day:
    displayName: Day
  note.half_day:
    displayName: Half day
  note.duration:
    displayName: Minutes
  formula.step:
    displayName: Step
  formula.kind:
    displayName: Type
  formula.progress:
    displayName: Progress
  note.status:
    displayName: Status
  note.description:
    displayName: Description
views:
  - type: table
    name: Next steps
    limit: 5
    filters:
      and:
{_IN_COURSE}
        - or:
{_STEPS}
        - or:
            - 'status == "new"'
            - 'status == "assigned"'
            - 'status == "planned"'
    sort:
      - property: order
        direction: ASC
    order:
      - day
      - half_day
      - formula.step
      - formula.kind
      - description
      - status
  - type: table
    name: Plan
    filters:
      and:
{_IN_COURSE}
        - or:
{_STEPS}
    sort:
      - property: order
        direction: ASC
    order:
      - day
      - half_day
      - formula.step
      - formula.kind
      - duration
      - description
      - formula.progress
  - type: table
    name: Deliverables
    filters:
      and:
{_IN_COURSE}
        - or:
            - 'type == "deliverable"'
            - 'type == "presentation"'
    sort:
      - property: order
        direction: ASC
    order:
      - day
      - formula.step
      - formula.kind
      - description
      - status
"""

CLASS_DASHBOARD = """## 🏃 Next steps

Set a step to *read* (a class, an activity) or *done* (what you hand in) once you went through it, here or in its note.

![[class.base#Next steps]]

## 🗺️ Plan

![[class.base#Plan]]

## 📦 Deliverables

![[class.base#Deliverables]]"""


class ExportError(Exception):
    pass


@dataclass
class Exported:
    copied: int
    left_out: int
    unlinked: int
    released: dict[str, int] = field(default_factory=dict)
    """The last day given out of each course."""
    held_back: list[str] = field(default_factory=list)
    """The quizzes of the days still to come, exported without their questions."""
    plugins: list[str] = field(default_factory=list)
    """The community plugins of the teacher's vault copied along."""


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


def remove_block(text: str, name: str) -> str:
    """The text without a generated block of `teach-vault plan`, markers included."""
    return re.sub(rf"^%% {name}:start %%[ \t]*\n.*?^%% {name}:end %%[ \t]*\n?", "", text, flags=re.MULTILINE | re.DOTALL)


def remove_block_section(body: str, name: str) -> str:
    """The body without a generated block and the section that holds it : from the heading above the block to the next
    heading of its level or above. A teacher marker ends the section too, so that a teacher block is never left open ;
    a teacher block left empty goes with it. Without a heading above it, only the block goes."""
    lines = body.split("\n")
    start = next((index for index, line in enumerate(lines) if line.strip() == f"%% {name}:start %%"), None)
    if start is None:
        return body
    heading = next((index for index in range(start, -1, -1) if markdown.ATX_HEADING.match(lines[index])), None)
    marker = next((index for index in range(start, -1, -1) if markdown.TEACHER_MARKER.search(lines[index])), None)
    if heading is None or (marker is not None and marker > heading):
        return remove_block(body, name)
    level = len(markdown.ATX_HEADING.match(lines[heading]).group(1))
    end = heading + 1
    while end < len(lines):
        found = markdown.ATX_HEADING.match(lines[end])
        if found and len(found.group(1)) <= level or markdown.TEACHER_MARKER.search(lines[end]):
            break
        end += 1
    body = "\n".join(lines[:heading] + lines[end:])
    return re.sub(r"^[ \t]*%% teacher:start %%[ \t]*\n\s*^[ \t]*%% teacher:end %%[ \t]*\n?", "", body, flags=re.MULTILINE)


def remove_empty_sections(body: str) -> str:
    """The body without the headings that have nothing under them before the next heading of their level or above : what
    is left of a section whose table was left out. A heading that only holds subsections keeps them."""
    lines = body.split("\n")
    changed = True
    while changed:
        changed = False
        for index, line in enumerate(lines):
            heading = markdown.ATX_HEADING.match(line)
            if not heading or len(heading.group(1)) < 2:
                continue
            following = next((other for other in lines[index + 1 :] if other.strip()), None)
            next_heading = markdown.ATX_HEADING.match(following) if following is not None else None
            if following is None or next_heading and len(next_heading.group(1)) <= len(heading.group(1)):
                end = index + 1
                while end < len(lines) and not lines[end].strip():
                    end += 1
                del lines[index:end]
                changed = True
                break
    return "\n".join(lines)


def chosen_plan_only(body: str, chart: str) -> str:
    """The body of a course note without the flowcharts drawn by hand (they show the extras, and go stale), and with the
    flowchart of the chosen steps only."""
    from teach_me.vault.plan import replace_block

    return replace_block(markdown.remove_hand_drawn_flowcharts(body), "flowchart", chart)[0]


def course_body(body: str, chart: str = "") -> str:
    """The body of a course note for the students : the teacher's tables and the hand-drawn flowcharts left out, the
    sections left empty removed, and the views of `class.base` under the title."""
    for name in ("extras", "dropped"):
        body = remove_block_section(body, name)
    body = remove_block(body, "plan")
    body = remove_empty_sections(chosen_plan_only(body, chart))
    title = re.search(r"^# .*$", body, re.MULTILINE)
    position = title.end() if title else 0
    block = blocks.render(DASHBOARD, CLASS_DASHBOARD)
    return f"{body[:position].strip()}\n\n{block}\n\n{body[position:].strip()}".strip("\n")


def released_day(course: Note, until_day: Optional[int], today: date) -> int:
    """The last day of a course given out to the students."""
    if until_day is not None:
        return until_day
    dates = course.get("dates")
    reached = 0
    for index, value in enumerate(dates if isinstance(dates, list) else [], start=1):
        day = value if isinstance(value, date) else None
        if day is None:
            try:
                day = date.fromisoformat(str(value))
            except ValueError:
                continue
        if day <= today:
            reached = index
    return reached


def _status(note: Note, released: int) -> Optional[str]:
    if note.type not in STEPS:
        return "active" if note.type == "course" else None
    if note.day() > released:
        return "planned"
    return "new" if note.type in TO_READ else "assigned"


def _planned_quiz(note: Note) -> str:
    return (
        f"# {note.title}\n\n> [!todo] Planned\n> This quiz is handed out on day {note.get('day', '?')} : "
        "its questions will be here once your teacher gives them out."
    )


def _student_text(body: str, properties: dict[str, Any]) -> str:
    frontmatter = yaml.safe_dump(properties, sort_keys=False, allow_unicode=True, width=10_000).strip()
    return f"---\n{frontmatter}\n---\n\n{blocks.ensure_notes(body.strip())}\n"


def _home(today: date) -> str:
    properties = {"id": "Home", "type": "home", "created_at": today.strftime("%Y-%m-%dT00:00"), "cssclasses": obsidian.css_classes("home")}
    body = blocks.ensure_notes(blocks.render(dashboards.HOME_BLOCK, dashboards.HOME_DASHBOARD))
    return f"---\n{yaml.safe_dump(properties, sort_keys=False, allow_unicode=True).strip()}\n---\n\n{body}\n"


def _prepare(vault: Vault, destination: Path, force: bool) -> Path:
    destination = destination.resolve()
    if destination == vault.root or vault.root in destination.parents:
        raise ExportError("The destination must be outside the teacher's vault.")
    if destination.exists():
        if not force:
            raise ExportError(f"{destination} exists. Use --force to replace it.")
        shutil.rmtree(destination)
    return destination


TEACHER_LEFT_OUT = ("teacher.md", "Home.md", "Guide.md", TEACHER_BASE)
"""Left out of the teacher version : the teacher's profile (their own defaults and school), and Home with its views,
written again for the vault copied."""


def export_teacher(source: Path, destination: Path, force: bool = False) -> Exported:
    """The teacher version of a vault, for another teacher or for the course as it runs : the course as the teacher chose
    it, teacher blocks and teacher notes included. The extras and the dropped steps are left out (the links to them become
    text), the course note keeps the plan of the chosen steps (its flowchart drawn again, without the hand-drawn ones),
    and the vault gets the teacher settings, Home.md, the templates and the current version of teach-them.

    Raises:
        ExportError: when the destination is inside the vault, or exists without `force`
    """
    from teach_me.vault import migrations
    from teach_me.vault.editing import write_templates
    from teach_me.vault.home import write_home
    from teach_me.vault.plan import rebuild, write

    vault = Vault(source)
    destination = _prepare(vault, destination, force)
    not_chosen = {note.path for note in vault.notes.values() if note.type in (*STEPS, "helper") and note.status in ("proposed", "dropped")}
    removed = {path.stem for path in not_chosen}
    by_path = {note.path: note for note in vault.notes.values()}
    result = Exported(0, len(not_chosen), 0)
    for path in files(vault.root):
        relative = path.relative_to(vault.root).as_posix()
        if path in not_chosen or relative in TEACHER_LEFT_OUT:
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        result.copied += 1
        note = by_path.get(path)
        if note is None:
            shutil.copy2(path, target)
            continue
        text = note.text
        if note.type == "course" and not note.error:
            body = note.body
            for name in ("extras", "dropped"):
                body = remove_block_section(body, name)
            body = remove_empty_sections(markdown.remove_hand_drawn_flowcharts(body))
            text = text[: len(text) - len(note.body)] + body
        text, count = unlink_removed(text, removed)
        result.unlinked += count
        target.write_text(text, encoding="utf-8", newline="\n")
    copy = Vault(destination)
    write(rebuild(copy))
    result.plugins = obsidian.copy_plugins(vault.root, destination)
    obsidian.apply(destination, "teacher", obsidian.current_scheme(vault.root))
    write_home(destination)
    write_templates(destination)
    migrations.write_version(destination, migrations.current_version())
    return result


def export(source: Path, destination: Path, force: bool = False, until_day: Optional[int] = None, today: Optional[date] = None) -> Exported:
    """Copies the vault for the students, laid out like a `teach-me` vault (see the module).

    Raises:
        ExportError: when a teacher block is broken, when the destination is inside the vault, or exists without `force`
    """
    vault = Vault(source)
    from teach_me.vault.check import teacher_markers

    broken = teacher_markers(vault)
    if broken:
        raise ExportError("Some teacher blocks are broken : the students could see the teacher's text. Fix them first :\n" + "\n".join(f"- {line}" for line in broken))
    destination = _prepare(vault, destination, force)

    today = today or date.today()
    teacher = {note.path for note in vault.notes.values() if note.teacher_only or note.type == "home"}
    not_chosen = {note.path for note in vault.notes.values() if note.type in (*STEPS, "helper") and note.status in ("proposed", "dropped")}
    left_out = teacher | not_chosen
    removed = {path.stem for path in left_out}
    courses = [note for note in vault.courses() if note.path not in left_out]
    released = {course.stem: released_day(course, until_day, today) for course in courses}
    positions = {step.stem: index for course in courses for index, step in enumerate(vault.steps(course, ("chosen",)), start=1)}
    by_path = {note.path: note for note in vault.notes.values()}
    result = Exported(0, len(teacher), 0, dict(released))

    for path in files(vault.root):
        relative = path.relative_to(vault.root)
        if path in left_out or relative.as_posix() == TEACHER_BASE:
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        result.copied += 1
        note = by_path.get(path)
        if note is None:
            shutil.copy2(path, target)
            continue
        if note.error:  # copied as it is, without its teacher blocks : the check of the student vault reports it
            text, count = unlink_removed(markdown.remove_teacher_blocks(note.text), removed)
            target.write_text(text, encoding="utf-8", newline="\n")
            result.unlinked += count
            continue
        course = next((c for c in courses if vault.belongs(note, c)), None)
        day = released[course.stem] if course is not None else 0
        body = markdown.remove_teacher_blocks(note.body)
        if note.type == "quiz" and note.status == "chosen" and note.day() > day:
            body = _planned_quiz(note)
            result.held_back.append(note.relative)
        if note.type == "course":
            body = course_body(body, flowchart(vault, note, extras=False))
        body, count = unlink_removed(body, removed)
        result.unlinked += count
        properties = {"id": note.stem, **{key: value for key, value in note.properties.items() if key != "id"}}
        if note.type:
            properties.setdefault("title", note.title)
            if note.type in NAMED:
                properties.setdefault("name", note.title)
            status = _status(note, day)
            if status:
                properties["status"] = status
            elif properties.get("status") == "chosen":
                del properties["status"]
            if note.stem in positions:
                properties["order"] = positions[note.stem]
            properties["source"] = SOURCE
        target.write_text(_student_text(body, properties), encoding="utf-8", newline="\n")

    for name, content in {**dashboards.BASES, STUDENT_BASE: CLASS_BASE}.items():
        (destination / "bases").mkdir(parents=True, exist_ok=True)
        (destination / "bases" / name).write_text(content, encoding="utf-8", newline="\n")
    (destination / "Home.md").write_text(_home(today), encoding="utf-8", newline="\n")
    version = destination / ".teach-me" / "version"
    version.parent.mkdir(parents=True, exist_ok=True)
    version.write_text(f"{current_version()}\n", encoding="utf-8", newline="\n")
    result.plugins = obsidian.copy_plugins(vault.root, destination)
    obsidian.apply(destination, "student", obsidian.current_scheme(vault.root))
    return result
