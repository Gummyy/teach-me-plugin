"""The entry point of a `teach-them` vault : `Home.md`, with the views of `bases/teacher.base`.

    Guide.md              how to prepare and run a course with the vault, step by step, for the teacher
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
GUIDE = "Guide.md"
GUIDE_BLOCK = "teacher-guide"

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

New here ? [[Guide|🧭 The guide]] : preparing a course, picking its activities, exporting it, and running it.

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


TEACHER_GUIDE = """# 🧭 Guide

How to prepare and run a course with this vault. You work in Obsidian; the agent (Claude Code, Codex, ...) with the
teach-me plugin writes the notes and keeps the tables up to date : ask it in your own words.

## Preparing a course

### 1. The context

Ask the agent : *"Prepare a 10-day course on <subject> for my group of <students>"*. It asks about your group, your room,
your dates and the material you already have, then writes the course note, the project, the skills and the plan.

### 2. Finding activities

- The **Extra activities** of [[Home]] are the activities the agent proposed beyond the plan : open one to read its goal,
  its run sheet and its debrief.
- Ask for more : *"Propose 3 activities for day 4 morning, something more playful"*.

### 3. Choosing the plan

Everything happens in the cells of the views of [[Home]] (or in the properties of a note) :

| To | Change |
| --- | --- |
| pick an extra | its `status` to *chosen*, then its `day`, `half_day` and `#` |
| drop a step | its `status` to *dropped* : it moves to **Dropped steps**, to pick again later |
| move a step | its `day`, `half_day` (*morning*, *afternoon*, or *day* for the whole day) and `#` |
| insert a step between the 2nd and the 3rd | its `#` to 2.5 (0 to put it first) : the steps are numbered 1, 2, 3 again |
| swap two steps | their `day`, `half_day` and `#`, or ask the agent to swap them |
| say a step takes longer | its `Minutes` : the agent warns you about a half day too full or too empty, nothing blocks |

**Your own activity** (a visit, a guest, a game you love) : create a note in the course folder, open the command palette
(Ctrl/Cmd+P), run *Templates : Insert template* and pick its kind, then fill its `course`, `day`, `half_day` and `#`. Ask
the agent to complete it, or write it yourself.

The views of Home follow at once. The tables and the flowchart of the course note follow when the agent updates the plan
(at the end of each of its answers, or ask it *"update the plan"*).

### 4. Preparing the content

Ask the agent to write or rewrite a step : *"Rewrite the class on joins, with an example from a library"*. In a note, the
lines between `%% teacher:start %%` and `%% teacher:end %%` are for you only : questions to ask, run sheets, debriefs,
corrections. The students never get them. The notes of the `instructions` folder (the day notes, ...) are yours only.

### 5. Exporting

- **For the students** : ask *"Export the student version into <folder>, up to day 2"*. They get the chosen steps only,
  without your blocks, laid out like a teach-me vault, and the quizzes of the days to come without their questions :
  export again as the course goes.
- **For another teacher** : ask *"Export the teacher version into <folder>"*. The course as you chose it, with your notes
  and blocks, without the extras, the dropped steps and your profile.

## Running the course

- **Each day** : open its day note (**Day notes** in [[Home]]) : the steps of the day, what to prepare, what to watch.
- **An activity** : its note holds the run sheet, the debrief and the variations, in your blocks.
- **A class** : the content the students read afterwards, and in your blocks the questions to ask the room.
- **The project, the deliverables, the presentation** : the students have the instructions; you have the expected outcome,
  the correction, the tips to unlock a team and the grading grid (**Exams** in [[Home]]).
- **Autonomy** : the students have the goal, the suggested steps and how to get unstuck alone; read their team log at the
  next half day with them.
- **After a step** : write how it went under a `## How it went` heading of its note : the agent relies on it to improve
  the course next time.

## Shortcuts

| Shortcut | What |
| --- | --- |
| Ctrl/Cmd+Shift+H | Home (needs the *Homepage* community plugin) |
| Ctrl/Cmd+P | every command |
| Ctrl/Cmd+O | open a note by its name |
| Ctrl/Cmd+E | reading view ↔ editing view |
| Ctrl/Cmd+/ | the markdown of the note, unrendered |
| Ctrl/Cmd+Shift+I | the properties of the note |
| Ctrl/Cmd+Shift+G | the right sidebar : the links of the note |
| Ctrl/Cmd+Shift+S | the note as slides |
| Alt+↑ / Alt+↓ | move a line up or down |
| Ctrl/Cmd+\\ | split the note in two, side by side |"""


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
    views = TEACHER_HOME.replace("\n\n## 🎓 Courses", f"\n\n{PROFILE_LINK}\n\n## 🎓 Courses", 1) if (root / "teacher.md").is_file() else TEACHER_HOME
    changes += _write_note(root / HOME, BLOCK, views)
    changes += _write_note(root / GUIDE, GUIDE_BLOCK, TEACHER_GUIDE)
    return changes


def _write_note(path: Path, block: str, content: str) -> list[str]:
    """Writes the generated block of a note of the teacher (Home.md, Guide.md), keeping what the teacher wrote around it."""
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        try:
            properties, body = markdown.parse_frontmatter(text)
        except yaml.YAMLError:
            return []  # the teacher's note, broken by hand : never overwritten
    else:
        text, properties, body = "", {"type": "home", "audience": "teacher", "created_at": _now()}, ""
    new_body = blocks.ensure_notes(blocks.replace(body.strip("\n"), block, content, _now().replace("T", " "), first=True))
    if path.is_file() and new_body.strip("\n") == body.strip("\n"):
        return []
    properties.setdefault("audience", "teacher")
    properties.setdefault("cssclasses", ["teach-me", "teach-me-home"])
    new_text = "---\n" + yaml.safe_dump(properties, sort_keys=False, allow_unicode=True, width=10_000).strip() + "\n---\n\n" + new_body.strip("\n") + "\n"
    if new_text != text:
        path.write_text(new_text, encoding="utf-8", newline="\n")
        return [path.name]
    return []
