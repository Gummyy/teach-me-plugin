"""Migration 8 : the new layout of the course notes and of Home.md.

A course note shows its activity first (last and next steps, resources, deliverables in progress), then its plan, its
projects and its exams (the report card, the quizzes and the graded deliverables). Its log moves from `## <date>`
sections at the end of the note to `### <date>` subsections of a "Previous sessions" section, before the student's
"My notes", which becomes the last section. Home.md shows the activity, the courses and the projects.

The bases are written again with their new views, and so are the views of Home.md and of the course notes.
"""

from __future__ import annotations

import re

from teach_me.database import blocks, dashboards, migration_2, objects, vault

_OLD_SESSION = re.compile(r"^## (\d{4}-\d{2}-\d{2} \d{2}:\d{2})[ \t]*$", re.MULTILINE)


def move_sessions(body: str) -> str:
    """The `## <date>` sessions of a version 7 course note, moved to its "Previous sessions" section as `### <date>`.

    A session runs until the next `## ` heading : the sessions were the last sections of the note, so a section the
    student added after them stays where it is, after "My notes"."""
    matches = list(_OLD_SESSION.finditer(body))
    if not matches:
        return body
    sessions, kept, position = [], [], 0
    for match in matches:
        following = re.search(r"^## ", body[match.end():], re.MULTILINE)
        end = match.end() + following.start() if following else len(body)
        kept.append(body[position:match.start()])
        sessions.append(f"### {match.group(1)}\n\n{body[match.end():end].strip(chr(10))}".rstrip())
        position = end
    kept.append(body[position:])
    rest = re.sub(r"\n{3,}", "\n\n", "".join(kept)).strip("\n")
    section = f"{objects.SESSIONS_HEADING}\n\n" + "\n\n".join(sessions)
    bounds = blocks.notes_bounds(rest)
    if bounds is None:
        return f"{rest}\n\n{section}\n".lstrip("\n")
    before, after = rest[:bounds[0]].rstrip(), rest[bounds[0]:].strip("\n")
    return f"{before}\n\n{section}\n\n{after}\n".lstrip("\n")


def course_notes() -> list[str]:
    changed = []
    for course in objects.iter_courses():
        before = course.body
        course.body = move_sessions(course.body)
        dashboards.render_course(course)
        if course.body != before:
            vault.write(course)
            changed.append(f"{vault.relative(course.path)} : views and session log")
    return changed


def run() -> list[str]:
    return migration_2.views() + course_notes()
