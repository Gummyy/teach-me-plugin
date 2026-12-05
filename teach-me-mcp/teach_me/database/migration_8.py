"""Migration 8 : the new layout of the course notes and of Home.md.

A course note shows its activity first (last and next steps, resources, deliverables in progress), then its plan, its
projects and its exams (the report card, the quizzes and the graded deliverables). Its log moves from `## <date>`
sections at the end of the note to `### <date>` subsections of a "Previous sessions" section, before the student's
"My notes", which becomes the last section. Home.md shows the activity, the courses and the projects.

The bases are written again with their new views, and so are the views of Home.md and of the course notes. Every note of
the tools gets back the blank line Obsidian needs before a table, outside the generated blocks. The other layout rules
(headings one level at a time, no title in bold) can't be fixed without guessing : `save_class` warns about them in new classes.
"""

from __future__ import annotations

import re

from teach_me import obsidian
from teach_me.database import blocks, dashboards, migration_2, objects, vault
from teach_me.vault import markdown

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


def tables() -> list[str]:
    root = vault.vault_path()
    paths = [path for folder in ("users", "projects", "skills", "courses") for path in sorted((root / folder).rglob("*.md"))]
    if dashboards.home_file().is_file():
        paths.append(dashboards.home_file())
    changed = []
    for document in vault.read_all(paths):
        if document.metadata.get("type") not in obsidian.TYPES:
            continue  # a note of the student : left as it is
        body = markdown.blank_line_before_tables(document.body)
        if body != document.body:
            document.body = body
            vault.write(document)
            changed.append(f"{vault.relative(document.path)} : blank line before a table")
    return changed


def run() -> list[str]:
    return migration_2.views() + course_notes() + tables()
