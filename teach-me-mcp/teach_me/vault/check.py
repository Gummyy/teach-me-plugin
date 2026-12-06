"""`teach-vault check` : what a `teach-them` vault must hold before the teacher uses it."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Optional

from teach_me import rules
from teach_me.vault import markdown
from teach_me.vault.notes import EXAMS, STEPS, Note, Vault

EXAM_SECTIONS = {
    "instructions for the students": "Instructions for the students",
    "expected outcome": "Expected outcome",
    "correction": "Correction",
    "tips": "Tips to guide the students",
}
"""The 4 sections of an exam : the start of their heading, and its full name for the messages."""
AUTONOMY_PER_DELIVERY = 2
"""No more than 2 autonomy half days in a row without a deliverable or an activity (see `teach_me.rules`)."""
MIN_DELIVERABLES = 2
DEFAULT_HALF_DAY_HOURS = 3
LEAST_FILLED = 0.5
"""A half day whose steps all have a duration, and fill less than this share of it, is probably missing a step."""
HALVES = ("morning", "afternoon")
POSTPONED = re.compile(r"^>\s*\[!todo\]", re.IGNORECASE | re.MULTILINE)


def broken_links(vault: Vault) -> list[str]:
    """Every wikilink and heading anchor resolves, in the properties and the body (code is ignored)."""
    errors = []
    for note in vault.notes.values():
        for found in markdown.links(note.text):
            target = vault.notes.get(found.note) if found.note else note
            if target is None:
                if found.note not in vault.attachments:
                    errors.append(f"{note.relative}: {found.raw} → no such note")
                continue
            heading = (found.heading or "").split("#")[-1].strip()
            if heading and not heading.startswith("^") and heading not in markdown.headings(target.body):
                errors.append(f"{note.relative}: {found.raw} → no heading '{heading}' in {target.stem}")
    return errors


def teacher_links(vault: Vault) -> list[str]:
    """No student note links to a teacher note outside a teacher block."""
    errors = []
    for note in vault.notes.values():
        if note.teacher_only:
            continue
        spans = markdown.teacher_spans(note.body)
        for found in markdown.links(note.body):
            target = vault.notes.get(found.note)
            if target is None or not target.teacher_only:
                continue
            if not any(start <= found.start < end for start, end in spans):
                errors.append(f"{note.relative}: {found.raw} → {target.stem} is a teacher note : move the link into a %% teacher:start %% block")
    return errors


def teacher_markers(vault: Vault) -> list[str]:
    """Every teacher block is well formed : a broken one shows the teacher's text to the students, or hides theirs."""
    return [
        f"{note.relative}: {issue}"
        for note in sorted(vault.notes.values(), key=lambda n: n.relative)
        if not note.error
        for issue in markdown.teacher_marker_issues(note.body, note.first_body_line)
    ]


def unevaluated_skills(vault: Vault) -> list[str]:
    errors = []
    for course in vault.courses():
        exams = [step.links_to("skills") for step in vault.steps(course, ("chosen",)) if step.type in EXAMS]
        for stem in rules.unevaluated((skill.stem for skill in vault.skills(course)), exams):
            errors.append(f"{vault.notes[stem].relative}: evaluated by no chosen quiz, deliverable or presentation of {course.stem}")
    return errors


def missing_recalls(vault: Vault) -> list[str]:
    """Every day but the first and the last opens with a quiz, when the teacher is there that day.

    A deliverable handed in at the start of the day may come before the quiz.
    """
    errors = []
    for course in vault.courses():
        days: dict[int, list[Note]] = defaultdict(list)
        for step in vault.steps(course, ("chosen",)):
            if step.day() != 99:
                days[step.day()].append(step)
        if len(days) < 3:
            continue
        first, last = min(days), max(days)
        for day in sorted(days):
            with_teacher = [s for s in days[day] if s.type not in ("autonomy", "deliverable")]
            if first < day < last and with_teacher and with_teacher[0].type != "quiz":
                errors.append(f"{course.relative}: day {day} opens with {with_teacher[0].stem}, not with a recall quiz")
    return errors


def missing_sections(vault: Vault) -> list[str]:
    errors = []
    for exam in vault.of_type(*EXAMS):
        if exam.status == "dropped":
            continue
        found = [h.lower() for h in markdown.headings(exam.body)]
        missing = [name for start, name in EXAM_SECTIONS.items() if not any(h.startswith(start) for h in found)]
        if missing:
            errors.append(f"{exam.relative}: missing section(s) {', '.join(missing)}")
    return errors


def layout(vault: Vault, notes: Optional[Iterable[Path]] = None) -> list[str]:
    """Headings one level at a time, no title in bold, tables after a blank line (see `markdown.layout_issues`), in `notes`
    (absolute paths), or in every note. A failure for the notes written in a turn, a warning for the others : the notes
    written before these rules keep working, and get fixed when they are next edited."""
    wanted = None if notes is None else {Path(path).resolve() for path in notes}
    return [
        f"{note.relative}: {issue}"
        for note in sorted(vault.notes.values(), key=lambda n: n.relative)
        if wanted is None or note.path.resolve() in wanted
        for issue in markdown.layout_issues(note.body, note.first_body_line)
    ]


def note_errors(vault: Vault) -> list[str]:
    errors = [f"{note.relative}: {note.error}" for note in vault.notes.values() if note.error]
    errors += [f"{path}: same file name as another note, Obsidian can't tell them apart" for path in vault.duplicates]
    if not vault.courses():
        errors.append("no note with `type: course` in the vault")
    return errors


def postponed(vault: Vault) -> list[str]:
    """The exams whose expected outcome or correction is still a `> [!todo]` : not a failure, listed for the review."""
    return [exam.relative for exam in vault.of_type(*EXAMS) if exam.status != "dropped" and POSTPONED.search(exam.body)]


def half_days(steps: list[Note]) -> list[Note]:
    """The chosen steps in order, with the autonomy steps of the same half day counted once."""
    kept: list[Note] = []
    for step in steps:
        previous = kept[-1] if kept else None
        same_half_day = previous is not None and (previous.day(), previous.get("half_day")) == (step.day(), step.get("half_day"))
        if not (step.type == "autonomy" and previous is not None and previous.type == "autonomy" and same_half_day):
            kept.append(step)
    return kept


def plan_warnings(vault: Vault) -> list[str]:
    """What a good plan should have, but the teacher may decide otherwise : listed, never a failure."""
    found = []
    for course in vault.courses():
        steps = half_days(vault.steps(course, ("chosen",)))
        kinds = [step.type for step in steps]
        for first, last in rules.long_runs(kinds, ("autonomy",), ("deliverable", "activity"), AUTONOMY_PER_DELIVERY):
            count = kinds[first : last + 1].count("autonomy")
            found.append(
                f"{course.relative}: {count} autonomy half days in a row without a deliverable or an activity "
                f"({steps[first].stem} → {steps[last].stem}) : plan one of them at least every {AUTONOMY_PER_DELIVERY} autonomy half days"
            )
        lacking = rules.missing(kinds, "deliverable", MIN_DELIVERABLES)
        if lacking:
            found.append(f"{course.relative}: {kinds.count('deliverable')} deliverable(s) chosen, plan at least {MIN_DELIVERABLES} (preferably 3)")
    return found


def _minutes(step: Note) -> Optional[int]:
    try:
        return int(step.get("duration"))
    except (TypeError, ValueError):
        return None


def _halves(step: Note) -> tuple[str, ...]:
    """The half days a step takes : both for a step of the whole day."""
    half = str(step.get("half_day") or "")
    return HALVES if half == "day" else (half,) if half in HALVES else ()


def half_day_warnings(vault: Vault) -> list[str]:
    """Each half day holds what its length allows : over it, the plan can't be run ; well under it, a step is missing."""
    found = []
    for course in vault.courses():
        try:
            length = round(float(course.get("half_day_hours") or DEFAULT_HALF_DAY_HOURS) * 60)
        except (TypeError, ValueError):
            length = DEFAULT_HALF_DAY_HOURS * 60
        loads: dict[tuple[int, str], list[Optional[float]]] = defaultdict(list)
        for step in vault.steps(course, ("chosen",)):
            halves = _halves(step)
            minutes = _minutes(step)
            for half in halves:
                loads[(step.day(), half)].append(None if minutes is None else minutes / len(halves))
        for (day, half), minutes in sorted(loads.items()):
            if day == 99:
                continue
            total = round(sum(m for m in minutes if m))
            if total > length:
                found.append(f"{course.relative}: day {day} {half} holds {total} minutes of steps, for a half day of {length} : move or drop a step, or shorten one")
            elif None not in minutes and total < length * LEAST_FILLED:
                found.append(f"{course.relative}: day {day} {half} holds only {total} minutes of steps, for a half day of {length} : a step may be missing")
    return found


def settings_warnings(vault: Vault) -> list[str]:
    """The plan matches the settings of the course note : its activity and autonomy half days, its deliverables."""
    found = []
    for course in vault.courses():
        activity, autonomy, deliverables = set(), set(), 0
        for step in vault.steps(course, ("chosen",)):
            if step.type == "deliverable":
                deliverables += 1
                continue
            for half in _halves(step):
                (autonomy if step.type == "autonomy" else activity).add((step.day(), half))
        autonomy -= activity  # a half day with the teacher, even partly, isn't one of autonomy
        for name, label, count in (
            ("activity_half_days", "activity half days", len(activity)),
            ("autonomy_half_days", "autonomy half days", len(autonomy)),
            ("deliverables", "deliverables", deliverables),
        ):
            wanted = course.get(name)
            if isinstance(wanted, int) and not isinstance(wanted, bool) and wanted != count:
                found.append(f"{course.relative}: the plan has {count} {label}, the course note says {wanted} (`{name}`) : change the plan, or the setting")
    return found


def dropped_links(vault: Vault) -> list[str]:
    """No note still sends to a dropped step : a class whose *Next* is an activity the teacher dropped, a day note listing it."""
    dropped = {note.stem for note in vault.of_type(*STEPS) if note.status == "dropped"}
    found = []
    for note in sorted(vault.notes.values(), key=lambda n: n.relative):
        if note.status == "dropped" or note.error:
            continue
        for link in markdown.links(markdown.blank_generated(note.body)):
            if link.note in dropped:
                found.append(f"{note.relative}: {link.raw} → {link.note} is dropped : remove the link, or pick the step again")
    return list(dict.fromkeys(found))


def hand_drawn_plans(vault: Vault) -> list[str]:
    """A mermaid flowchart in a course note, outside the generated blocks : a plan drawn by hand, which goes stale."""
    warnings = []
    for course in vault.courses():
        for start, _ in markdown.hand_drawn_flowcharts(course.body):
            line = course.first_body_line + course.body[:start].count("\n")
            warnings.append(
                f"{course.relative}: line {line} : a flowchart drawn by hand, which doesn't follow the plan when it changes, and "
                "the exports leave out : put an empty '%% flowchart:start %%' … '%% flowchart:end %%' block instead, teach-vault plan draws it"
            )
    return warnings


def check(vault: Vault) -> list[str]:
    return note_errors(vault) + teacher_markers(vault) + broken_links(vault) + teacher_links(vault) + unevaluated_skills(vault) + missing_recalls(vault) + missing_sections(vault)


def check_links(vault: Vault) -> list[str]:
    """The checks that make sense on a student vault, where the teacher parts are gone."""
    return [e for e in note_errors(vault) if "type: course" not in e] + broken_links(vault) + teacher_links(vault)
