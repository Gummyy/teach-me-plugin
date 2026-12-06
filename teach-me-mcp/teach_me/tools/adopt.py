"""A course prepared by a teacher (`teach-vault export`), made a course of the student : the tools then manage it like
the others, so the student keeps learning with it and expands it (new classes, quizzes, deliverables, resources).

The teacher's notes become notes of `teach-me` :

- every note of the course loses `source: teach-them` (the mark of a note the tools never change) for
  `adopted_from: teach-them`, and the course note gets the student as its `user` ;
- an activity and a half day of autonomy become classes (`classes/class-<their file name>.md`) : steps to read or to do,
  `new` then `read` ; the presentation becomes a deliverable (`exams/deliverable-<its file name>.md`). The links of the
  vault follow the new names, the note keeps its old name as an alias, and its kind as `teacher_type` ;
- the views of the teacher's course leave the course note, for those of a `teach-me` course (written by start_session).

To practise, the student asks for quizzes and deliverables of `teach-me` : they join the plan of the course like in any
other course.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Optional

from teach_me.database import blocks, objects, vault
from teach_me.database.vault import Document
from teach_me.errors import ToolError

ADOPTED = "adopted_from"
TEACHER_DASHBOARD = "class-dashboard"
"""The views of a course of the teacher, at the top of its note (see `teach_me.vault.export`)."""
CONVERTED = ("activity", "autonomy", "quiz", "deliverable", "presentation")
"""The steps that become classes : what `teach-me` doesn't know (activities, autonomy, presentations), and the teacher's
exams, which hold none of the hidden data of the exams of `teach-me` (their questions, their grades) : the teacher grades
them in class."""
CLASS_STATUSES = ("planned", "new", "read")


def _bring_in(source: Path, course: str) -> list[str]:
    """Copies a course of an exported vault into the student's vault, with its projects and skills (a note already there
    is kept). Returns the files copied, relative to the vault."""
    root = vault.vault_path()
    folder = source / "courses" / course
    if not (folder / f"{objects.PREFIXES['course']}{course}.md").is_file():
        raise ToolError(f"No course '{course}' in {source} : give the folder of the vault the teacher exported, and the slug of its course (its folder in courses/).")
    if (objects.courses_dir() / course).exists():
        raise ToolError(f"The vault already has a course '{course}' : adopt it without from_vault, or rename one of them.")
    copied = []
    shutil.copytree(folder, objects.courses_dir() / course)
    copied.append(f"courses/{course}/")
    for kind in ("projects", "skills"):
        for path in sorted((source / kind).glob("*.md")) if (source / kind).is_dir() else []:
            target = root / kind / path.name
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
                copied.append(f"{kind}/{path.name}")
    return copied


def _course_notes(course: str, document: Document) -> list[Document]:
    """The notes of the course from the teacher : those of its folder, its projects and the skills its steps use."""
    notes = [read for read in vault.read_all(sorted((objects.courses_dir() / course).rglob("*.md"))) if objects.from_teacher(read)]
    names = {vault.unlink(project) for project in objects.as_list(document.metadata.get("projects"))}
    for note in notes:
        names.update(vault.unlink(skill) for skill in objects.as_list(note.metadata.get("skills")))
    root = vault.vault_path()
    others = [path for kind in ("projects", "skills") for path in sorted((root / kind).glob("*.md")) if path.stem in names]
    return notes + [read for read in vault.read_all(others) if objects.from_teacher(read)]


def _relink(text: str, renamed: dict[str, str]) -> str:
    if not renamed:
        return text
    pattern = re.compile(r"(!?\[\[)(" + "|".join(re.escape(old) for old in renamed) + r")(?=[\]|#\\])")  # \| : the alias of a link in a table
    return pattern.sub(lambda found: found.group(1) + renamed[found.group(2)], text)


def adopt_course(course: str, user: str, from_vault: Optional[str] = None) -> dict:
    """Makes a course prepared by the student's teacher (one of `teacher_courses` in start_session) a course of the student :
    the tools then manage it like their own, so they can keep learning with it and expand it. Ask the student first.

    Args:
        course (str): The slug of the course (its folder in courses/)
        user (str): The slug of the student
        from_vault (Optional[str]): The folder of the vault the teacher exported, when the course isn't in the student's
            vault yet : the course is copied in first, with its projects and skills (the notes already there are kept)

    Returns:
        dict: {"course", "copied", "converted", "next_step"} : the files copied in, and the notes whose kind changed (old name → new name)
    """
    objects.get_user(user)
    copied = _bring_in(Path(from_vault).expanduser(), course) if from_vault else []
    document = objects.get_course(course, teacher=True)
    owner = objects.unlink(document.metadata.get("user", ""))
    if not objects.from_teacher(document):
        if owner == user:
            return {"course": course, "copied": copied, "converted": [], "next_step": "The course is already the student's : call start_session with it."}
        raise ToolError(f"'{course}' isn't a course prepared by a teacher : nothing to adopt.")
    if owner and owner != user:
        raise ToolError(f"The course '{course}' belongs to '{owner}', not to '{user}'.")

    notes = _course_notes(course, document)
    skill_names = {vault.unlink(skill) for note in notes for skill in objects.as_list(note.metadata.get("skills"))}
    renamed: dict[str, str] = {}
    moves: list[tuple[Document, Path]] = []
    for note in notes:
        kind = str(note.metadata.get("type") or "")
        if kind not in CONVERTED:
            continue
        target = objects.courses_dir() / course / "classes" / f"{objects.PREFIXES['class']}{note.path.stem}.md"
        if target.exists():
            raise ToolError(f"Can't adopt '{course}' : {vault.relative(target)} already exists.")
        renamed[note.path.stem] = target.stem
        moves.append((note, target))
        note.metadata["teacher_type"] = kind
        note.metadata["type"] = "class"
        if note.metadata.get("status") not in CLASS_STATUSES:
            note.metadata["status"] = "new"
        note.metadata["aliases"] = list(dict.fromkeys([*objects.as_list(note.metadata.get("aliases")), note.path.stem]))
        note.metadata["id"] = target.stem
    for note in notes:
        note.metadata.pop("source", None)
        note.metadata[ADOPTED] = objects.TEACHER_SOURCE
        if note.path == document.path:
            note.metadata["user"] = f"[[{objects.PREFIXES['user']}{user}]]"
            skills = [f"[[{name}]]" for name in sorted(skill_names) if (vault.vault_path() / "skills" / f"{name}.md").is_file()]
            note.metadata["skills"] = list(dict.fromkeys([*objects.as_list(note.metadata.get("skills")), *skills]))
            note.metadata.setdefault("subject", str(note.metadata.get("description") or note.metadata.get("name") or course))
            note.body = blocks.remove(note.body, TEACHER_DASHBOARD)
        if note.metadata.get("type") == "project":
            note.metadata["user"] = f"[[{objects.PREFIXES['user']}{user}]]"
        note.body = _relink(note.body, renamed)
    moved = []
    for note, target in moves:
        old = note.path
        moved.append(old)
        target.parent.mkdir(parents=True, exist_ok=True)
        old.rename(target)
        note.path = target
        note.mtime_ns = target.stat().st_mtime_ns
    for note in notes:
        vault.write(note)
    for folder in {old.parent for old in moved}:
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()  # the folders of the kinds that became classes
    if renamed:  # the links of the other notes of the vault (the student's own notes, a resource ...)
        written = {note.path for note in notes}
        for path in sorted(vault.vault_path().rglob("*.md")):
            if path in written or any(part.startswith(".") for part in path.relative_to(vault.vault_path()).parts):
                continue
            text = path.read_text(encoding="utf-8")
            new_text = _relink(text, renamed)
            if new_text != text:
                vault.write_text(path, new_text)
    return {
        "course": course,
        "copied": copied,
        "converted": [f"{old} → {new}" for old, new in renamed.items()],
        "next_step": f"The course is the student's now : call start_session with course=\"{course}\", then continue it like their other courses. "
        "Its activities, half days of autonomy and the teacher's exams are classes to read or to do (the teacher grades their exams in class) : "
        "propose quizzes and deliverables of your own to practise, as in any course.",
    }
