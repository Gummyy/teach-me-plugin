"""The `teach-me` tools in a student vault exported by `teach-vault export` : the teacher's course is shown apart, refused by
the course tools, and never changed by a migration."""

from pathlib import Path

import pytest

from teach_me.database import migrations
from teach_me.database.vault import VAULT_ENV
from teach_me.errors import ToolError
from teach_me.tools import create_user, start_session
from teach_me.vault.export import export

FIXTURE = Path(__file__).parent / "fixtures" / "teach_them_vault"


@pytest.fixture
def student(tmp_path, monkeypatch) -> Path:
    """The student version of the fixture course, as the vault of the teach-me tools."""
    destination = tmp_path / "student"
    export(FIXTURE, destination, until_day=2)
    monkeypatch.setenv(VAULT_ENV, str(destination))
    return destination


def notes(root: Path) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8") for path in root.rglob("*.md") if ".teach-me" not in path.parts}


def test_an_exported_vault_is_at_the_current_version(student):
    assert migrations.vault_version() == migrations.current_version()


def test_start_session_shows_the_teachers_course_apart(student):
    result = start_session("terminal")
    assert result["teacher_courses"] == [{"slug": "sql", "name": "SQL in three days", "path": "courses/sql/course-sql.md"}]
    assert "prepared by the student's teacher" in result["next_step"]
    create_user("Bob", {"language": "english"}, "")
    result = start_session("terminal", "bob")
    assert result["courses"] == [] and result["teacher_courses"][0]["slug"] == "sql"
    with pytest.raises(ToolError, match="prepared by the student's teacher"):
        start_session("terminal", "bob", "sql")


def test_a_migration_never_changes_the_teachers_notes(student):
    before = notes(student)
    teacher = {path: text for path, text in before.items() if "source: teach-them" in text}
    assert "courses/sql/exams/presentation-final.md" in teacher
    (student / ".teach-me/version").write_text("0\n")  # every migration runs again
    migrations.migrate()
    after = notes(student)
    assert {path: after[path] for path in teacher} == teacher


def test_a_student_adopts_the_teachers_course_and_expands_it(student):
    from teach_me.tools import adopt_course, get_course_state, save_class, update_class

    create_user("Bob", {"language": "english"}, "")
    result = adopt_course("sql", "bob")
    assert "autonomy-first-queries → class-autonomy-first-queries" in result["converted"]
    assert "presentation-final → class-presentation-final" in result["converted"]
    session = start_session("terminal", "bob", "sql")
    assert "teacher_courses" not in session and [course["slug"] for course in session["courses"]] == ["sql"]
    course = (student / "courses/sql/course-sql.md").read_text(encoding="utf-8")
    assert "user: '[[user-bob]]'" in course and "source:" not in course and "adopted_from: teach-them" in course
    assert "teach-me:class-dashboard" not in course and "teach-me:dashboard start" in course
    assert "[[skill-" in course.split("---")[1]  # the skills of its steps
    assert "user: '[[user-bob]]'" in (student / "projects/project-bookshop.md").read_text(encoding="utf-8")
    assert not (student / "courses/sql/autonomy").exists()
    converted = (student / "courses/sql/classes/class-autonomy-first-queries.md").read_text(encoding="utf-8")
    assert "type: class" in converted and "teacher_type: autonomy" in converted and "- autonomy-first-queries" in converted
    assert not any("[[autonomy-first-queries" in path.read_text(encoding="utf-8") for path in student.rglob("*.md"))
    update_class("sql", "autonomy-first-queries", "read")
    save_class("sql", "Subqueries", "Queries inside queries.", "# Subqueries\n\nContent.")
    state = get_course_state("sql")
    assert state["plan"]["total"] == 6 and state["plan"]["done"] == 1
    assert adopt_course("sql", "bob")["converted"] == []  # already adopted


def test_a_student_adopts_a_course_from_the_vault_the_teacher_exported(tmp_path, monkeypatch):
    from teach_me.tools import adopt_course

    exported = tmp_path / "exported"
    export(FIXTURE, exported)
    monkeypatch.setenv(VAULT_ENV, str(tmp_path / "mine"))
    create_user("Ann", {"language": "english"}, "")
    result = adopt_course("sql", "ann", str(exported))
    assert "courses/sql/" in result["copied"] and "projects/project-bookshop.md" in result["copied"]
    assert start_session("terminal", "ann", "sql")["course"]["slug"] == "sql"
    with pytest.raises(ToolError, match="already has a course 'sql'"):
        adopt_course("sql", "ann", str(exported))
