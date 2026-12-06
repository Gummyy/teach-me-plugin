"""The entry point of a `teach-them` vault : `Home.md`, with the views of `bases/teacher.base`.

    Home.md               the teacher's home : the courses, the plan of every course, the extras to pick from, the dropped
                          steps, the exams and the day notes, as Obsidian bases (the teacher changes a `status` in a cell)
    bases/teacher.base    the views, across the courses of the vault

Home.md holds its views in a generated block (`%% teach-me:teacher-home start %%`, see `teach_me.database.blocks`) : when the
teacher edits the block, their version moves to the "My notes" section before it is written again. The base is the
plugin's : written again when it changed.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import yaml

from teach_me.database import blocks
from teach_me.vault import markdown

HOME = "Home.md"
BASE = "bases/teacher.base"
BLOCK = "teacher-home"

_STEPS = "\n".join(f"            - 'type == \"{kind}\"'" for kind in ("class", "activity", "quiz", "autonomy", "deliverable", "presentation"))

TEACHER_BASE = f"""# Written by teach-them : the views of the teacher's Home.md, across the courses of the vault.
# Change a `status` in a cell to pick (chosen) or drop (dropped) a step ; the tables of the course notes follow at the next teach-vault plan.
formulas:
  step: 'file.asLink(file.basename)'
  kind: 'if(type == "class", "📖 class", if(type == "activity", "🤸 activity", if(type == "quiz", "❓ quiz", if(type == "autonomy", "🧭 autonomy", if(type == "deliverable", "📦 deliverable", "🎤 presentation")))))'
properties:
  formula.step:
    displayName: Step
  formula.kind:
    displayName: Type
  note.course:
    displayName: Course
  note.day:
    displayName: Day
  note.half_day:
    displayName: Half day
  note.order:
    displayName: "#"
  note.duration:
    displayName: Minutes
  note.description:
    displayName: Description
  note.status:
    displayName: Status
  note.difficulty:
    displayName: Difficulty
  note.audience:
    displayName: Audience
views:
  - type: table
    name: Courses
    filters: 'type == "course"'
    order:
      - file.name
      - students
      - students_level
      - dates
  - type: table
    name: Plan
    filters:
      and:
        - or:
{_STEPS}
        - 'status == "chosen"'
    sort:
      - property: day
        direction: ASC
      - property: half_day
        direction: DESC
      - property: order
        direction: ASC
    order:
      - day
      - half_day
      - order
      - formula.step
      - formula.kind
      - duration
      - status
      - course
  - type: table
    name: Extra activities
    filters:
      and:
        - or:
{_STEPS}
        - 'status == "proposed"'
    sort:
      - property: day
        direction: ASC
    order:
      - day
      - half_day
      - formula.step
      - formula.kind
      - duration
      - description
      - status
      - course
  - type: table
    name: Dropped steps
    filters:
      and:
        - or:
{_STEPS}
        - 'status == "dropped"'
    order:
      - day
      - formula.step
      - formula.kind
      - status
      - course
  - type: table
    name: Exams
    filters:
      and:
        - or:
            - 'type == "quiz"'
            - 'type == "deliverable"'
            - 'type == "presentation"'
        - 'status == "chosen"'
    sort:
      - property: day
        direction: ASC
    order:
      - day
      - formula.step
      - formula.kind
      - difficulty
      - course
  - type: table
    name: Day notes
    filters: 'type == "instructions"'
    sort:
      - property: day
        direction: ASC
    order:
      - day
      - file.name
      - course
  - type: table
    name: Helpers
    filters: 'type == "helper"'
    order:
      - file.name
      - audience
      - description
      - course
"""

PROFILE_LINK = "[[teacher|🧑‍🏫 Your profile]] : your defaults and the rules of your school."
"""Shown once `teacher.md` exists : the profile is written at the end of the first course context."""

TEACHER_HOME = """# 🏠 Home

## 🎓 Courses

![[teacher.base#Courses]]

## 🗺️ Plan

Every chosen step, day by day. Change a cell to move a step : its `day`, its `half_day`, its `#` (2.5 goes between 2 and 3), its minutes; or its `status` to drop it. Your own activity : a new note, then *Templates : Insert template*.

![[teacher.base#Plan]]

## 🧺 Extra activities

Set the `status` of an extra to *chosen* to pick it, then check its `day`, `half_day` and `order`.

![[teacher.base#Extra activities]]

### Dropped steps

![[teacher.base#Dropped steps]]

## 🎓 Exams

![[teacher.base#Exams]]

## 🧑‍🏫 Day notes

![[teacher.base#Day notes]]

## 🧰 Helpers

![[teacher.base#Helpers]]"""


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M")


def write_home(root: Path) -> list[str]:
    """Writes `bases/teacher.base` and `Home.md` when missing or changed, keeping what the teacher wrote outside the views.
    Returns the files written, relative to the vault."""
    changes = []
    base = root / BASE
    if not base.is_file() or base.read_text(encoding="utf-8") != TEACHER_BASE:
        base.parent.mkdir(parents=True, exist_ok=True)
        base.write_text(TEACHER_BASE, encoding="utf-8", newline="\n")
        changes.append(BASE)
    path = root / HOME
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        try:
            properties, body = markdown.parse_frontmatter(text)
        except yaml.YAMLError:
            return changes  # the teacher's Home.md, broken by hand : never overwritten
    else:
        text, properties, body = "", {"type": "home", "audience": "teacher", "created_at": _now()}, ""
    views = TEACHER_HOME.replace("\n\n## 🎓 Courses", f"\n\n{PROFILE_LINK}\n\n## 🎓 Courses", 1) if (root / "teacher.md").is_file() else TEACHER_HOME
    new_body = blocks.ensure_notes(blocks.replace(body.strip("\n"), BLOCK, views, _now().replace("T", " "), first=True))
    if path.is_file() and new_body.strip("\n") == body.strip("\n"):
        return changes
    properties.setdefault("audience", "teacher")
    properties.setdefault("cssclasses", ["teach-me", "teach-me-home"])
    new_text = "---\n" + yaml.safe_dump(properties, sort_keys=False, allow_unicode=True, width=10_000).strip() + "\n---\n\n" + new_body.strip("\n") + "\n"
    if new_text != text:
        path.write_text(new_text, encoding="utf-8", newline="\n")
        changes.append(HOME)
    return changes
