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
