"""Migration 8 and the session log : a course note shows its activity, plan, projects and exams, then its "Previous sessions",
then the student's "My notes", always last."""

from datetime import timedelta

from teach_me.database import migration_8, objects
from teach_me.database import vault as vault_io
from teach_me.tools import log_session, migrate_vault

VERSION_7 = """%% teach-me:dashboard start %%
## 📍 Where you are

![[course.base#Last steps]]
%% teach-me:dashboard end 00000000 %%

## ✏️ My notes

Mine, with a line.

### My own subsection

## 2026-11-20 10:00

- Course created
- Class [[class-convolution|Kernels]]

## 2026-11-22 14:00

- Session in the app
"""


def test_the_sessions_move_before_my_notes():
    body = migration_8.move_sessions(VERSION_7)
    assert body.index("## 🗓️ Previous sessions") < body.index("### 2026-11-20 10:00") < body.index("- Course created")
    assert body.index("### 2026-11-22 14:00") < body.index("- Session in the app") < body.index("## ✏️ My notes")
    assert body.index("## ✏️ My notes") < body.index("Mine, with a line.") < body.index("### My own subsection")
    assert "\n## 2026" not in body
    assert [label for label, _ in objects.parse_sessions(body)] == ["2026-11-20 10:00", "2026-11-22 14:00"]
    assert migration_8.move_sessions(body) == body


def test_migration_8_writes_the_new_layout(course, vault):
    path = objects.course_file(course)
    document = vault_io.read(path)
    document.body = VERSION_7
    vault_io.write(document)
    (vault / ".teach-me").mkdir(exist_ok=True)
    (vault / ".teach-me" / "version").write_text("7\n")
    result = migrate_vault()
    assert f"{vault_io.relative(path)} : views and session log" in result["changes"]
    body = objects.get_course(course).body
    assert body.index("![[course.base#Last steps]]") < body.index("![[course.base#Plan]]") < body.index("![[course.base#All skills]]")
    assert body.index("## 🗓️ Previous sessions") < body.index("## ✏️ My notes") and "Mine, with a line." in body
    assert "![[home.base#Deliverables in progress]]" in (vault / "Home.md").read_text(encoding="utf-8")
    assert migrate_vault()["changes"] == []


def test_a_new_session_goes_before_my_notes(course, vault, monkeypatch):
    document = objects.get_course(course)
    document.body = document.body.replace("## ✏️ My notes", "## ✏️ My notes\n\nMine.")
    vault_io.write(document)
    later = vault_io.now() + timedelta(hours=5)
    monkeypatch.setattr(vault_io, "now", lambda: later)
    label = log_session(course, "Recalled the kernels")
    body = objects.get_course(course).body
    assert label == vault_io.format_session(later)
    assert body.index(f"### {label}") < body.index("- Recalled the kernels") < body.index("## ✏️ My notes") < body.index("Mine.")
    log_session(course, "Second entry")
    body = objects.get_course(course).body
    assert body.index("- Recalled the kernels\n- Second entry") < body.index("## ✏️ My notes")
    assert len(objects.parse_sessions(body)) == 2


def test_migration_8_puts_back_the_blank_line_before_a_table(course, vault):
    from teach_me.tools import save_class

    path = vault / save_class(course, "Kernels", "", "# Kernels\n\nSome text.", planned="convolution")["path"]
    document = vault_io.read(path)
    document.body = document.body.replace("Some text.", "The sizes :\n| a | b |\n| --- | --- |")
    vault_io.write(document)
    mine = vault / "courses" / "computer-vision" / "mine.md"
    mine.write_text("Mine :\n| a |\n| --- |\n", encoding="utf-8")
    (vault / ".teach-me").mkdir(exist_ok=True)
    (vault / ".teach-me" / "version").write_text("7\n")
    result = migrate_vault()
    assert f"{vault_io.relative(path)} : blank line before a table" in result["changes"]
    assert "The sizes :\n\n| a | b |" in vault_io.read(path).body
    assert mine.read_text(encoding="utf-8") == "Mine :\n| a |\n| --- |\n"


def test_the_notes_the_tools_write_follow_the_layout_rules(course, vault):
    from teach_me.tools import create_deliverable, save_class
    from teach_me.vault import markdown
    from tests.test_deliverables import MILESTONES
    from tests.test_exams import GRADES, _correct, _create

    save_class(course, "Kernels", "", "# Kernels\n\n## Sizes\n\n| a | b |\n| --- | --- |\n| 1 | 2 |", planned="convolution")
    exam = _create(course, planned="convolution-quiz")
    _correct(exam["slug"], ["A", "A, B", "x"], GRADES)
    create_deliverable(course, "First CNN", "Pitch.", "A CNN", "pet-classifier", "standard", 3, MILESTONES, planned="first-cnn")
    log_session(course, "Done")
    notes = [path for folder in ("users", "projects", "skills", "courses") for path in (vault / folder).rglob("*.md")] + [vault / "Home.md"]
    for path in notes:
        assert markdown.layout_issues(vault_io.read(path).body) == [], path.name
