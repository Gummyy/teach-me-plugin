from datetime import timedelta

import pytest

from teach_me.database import objects
from teach_me.database import vault as vault_io
from teach_me.errors import ToolError
from tests.conftest import ONE_STEP
from teach_me.tools import (
    create_course,
    create_project,
    create_skills,
    create_user,
    get_course_state,
    list_courses,
    list_projects,
    list_users,
    log_session,
    save_class,
    start_session,
    update_class,
    update_project,
)


def test_create_course(course, vault):
    assert course == "computer-vision"
    document = objects.get_course(course)
    assert document.path == vault / "courses" / "computer-vision" / "course-computer-vision.md"
    assert document.metadata["user"] == "[[user-alice]]"
    assert document.metadata["projects"] == ["[[project-pet-classifier]]"]
    assert document.metadata["skills"] == ["[[skill-convolution]]", "[[skill-cnn-architecture]]"]
    assert document.metadata["status"] == "active"
    assert "plan" not in document.metadata  # each step is a note of its own
    assert document.body.startswith("%% teach-me:dashboard start %%") and "![[course.base#Plan]]" in document.body
    assert document.body.index("## 🗓️ Previous sessions") < document.body.index("### 20") < document.body.index("- Course created") < document.body.index("## ✏️ My notes")
    assert document.body.rstrip().endswith("## ✏️ My notes")
    assert (vault / "bases" / "course.base").is_file()
    assert len(objects.parse_sessions(document.body)) == 1


def test_course_slug_defaults_to_the_subject(vault):
    create_user("Alice", {"language": "english"})
    create_skills("alice", [{"name": "arima", "description": ""}])
    slug = create_course("alice", "Machine learning for time series forecasting.", "", ["arima"], plan=ONE_STEP)["slug"]
    assert slug == "machine-learning-for-time-series"


def test_course_needs_skills(vault):
    create_user("Alice", {"language": "english"})
    with pytest.raises(ToolError, match="ALL the skills"):
        create_course("alice", "Subject", "Level", skills=[], plan=ONE_STEP)


def test_course_skills_must_exist_and_belong_to_the_user(vault):
    create_user("Alice", {"language": "english"})
    create_user("Bob", {"language": "english"})
    create_skills("bob", [{"name": "Welding", "description": ""}])
    with pytest.raises(ToolError, match="Unknown skill 'nope'.*create_skills"):
        create_course("alice", "Subject", "Level", ["nope"], plan=ONE_STEP)
    with pytest.raises(ToolError, match="belongs to 'bob'"):
        create_course("alice", "Subject", "Level", ["welding"], plan=ONE_STEP)


def test_course_project_must_exist_and_belong_to_the_user(vault):
    create_user("Alice", {"language": "english"})
    create_user("Bob", {"language": "english"})
    create_project("bob", "Robot", "A robot")
    create_skills("alice", [{"name": "a", "description": ""}])
    skills = ["a"]
    with pytest.raises(ToolError, match="Unknown project"):
        create_course("alice", "Subject", "Level", skills, projects=["nope"], plan=ONE_STEP)
    with pytest.raises(ToolError, match="belongs to 'bob'"):
        create_course("alice", "Subject", "Level", skills, projects=["robot"], plan=ONE_STEP)


def test_list_courses_and_users_activity(course):
    create_course("alice", "Second course", "", ["convolution"], name="Second", plan=ONE_STEP)  # skills are shared by the courses of a user
    assert {c["slug"] for c in list_courses("alice")} == {"computer-vision", "second"}
    assert list_users()[0]["last_activity"] is not None


def test_log_session_appends_to_the_current_session(course):
    label = log_session(course, "Prefers visual explanations")
    assert log_session(course, "Struggled with the integral limits") == label
    sessions = get_course_state(course)["sessions"]
    assert len(sessions) == 1
    assert sessions[0]["entries"].endswith("- Prefers visual explanations\n- Struggled with the integral limits")


def test_new_session_after_inactivity(course):
    log_session(course, "First session")
    document = objects.get_course(course)
    document.metadata["updated_at"] = vault_io.format_time(vault_io.now() - objects.SESSION_TIMEOUT - timedelta(minutes=1))
    vault_io.write(document)
    log_session(course, "Second session")
    sessions = get_course_state(course)["sessions"]
    assert len(sessions) == 2
    assert sessions[0]["entries"] == "- Second session"  # most recent first


def test_a_recall_opens_a_session_after_a_few_days(course):
    log_session(course, "First session")
    progress = get_course_state(course)["progress"]
    assert progress["days_since_last_session"] == 0 and not any("recall" in line for line in progress["advice"])
    document = objects.get_course(course)
    document.metadata["updated_at"] = vault_io.format_time(vault_io.now() - timedelta(days=3, minutes=1))
    vault_io.write(document)
    progress = get_course_state(course)["progress"]
    assert progress["days_since_last_session"] == 3
    assert any(line.startswith("3 days since the last session : open with a recall") for line in progress["advice"])
    log_session(course, "Recall : the student remembered the kernels, not the padding")  # the new session started
    assert not any("recall" in line for line in get_course_state(course)["progress"]["advice"])


def test_save_class(course, vault):
    saved = save_class(course, "Convolution", "Definition and kernels", "# Convolution\n\nContent", planned="convolution")
    assert saved == {"slug": "convolution", "path": "courses/computer-vision/classes/class-convolution.md", "warnings": []}
    document = vault_io.read(vault / saved["path"])
    assert document.metadata["title"] == "Convolution" and document.metadata["description"] == "Definition and kernels"
    assert document.metadata["status"] == "new" and document.metadata["order"] == 1 and document.metadata["started_at"]
    assert document.metadata["skills"] == ["[[skill-convolution]]"]  # from the plan
    assert document.body == "# Convolution\n\nContent"
    assert "Class [[class-convolution|Convolution]]" in get_course_state(course)["sessions"][0]["entries"]
    state = get_course_state(course)
    assert state["plan"]["done"] == 0 and state["classes_to_read"][0]["slug"] == "convolution"  # not read yet
    assert "convolution" not in [step["slug"] for step in state["plan"]["next_steps"]]
    assert update_class(course, "convolution", "read") == "convolution"
    state = get_course_state(course)
    assert state["plan"]["done"] == 1 and state["classes_to_read"] == []


def test_same_class_title_gets_a_new_slug(course):
    first = save_class(course, "Convolution", "", "Content", planned="convolution")
    second = save_class(course, "Convolution", "", "Content")  # outside the plan
    assert first["path"] != second["path"] and second["path"].endswith("/class-convolution-2.md")


def test_update_project_keeps_its_history(course):
    update_project("pet-classifier", progress="Dataset collected : 2000 pictures")
    project = update_project("pet-classifier", progress="First CNN trained", description="Classify cats, dogs and rabbits.")
    assert project["description"] == "Classify cats, dogs and rabbits."
    assert [entry.split(" : ", 1)[1] for entry in project["last_progress"]] == ["Dataset collected : 2000 pictures", "First CNN trained"]
    assert get_course_state(course)["projects"][0]["name"] == "Pet classifier"
    with pytest.raises(ToolError, match="Nothing to update"):
        update_project("pet-classifier")


def test_start_session(course, vault):
    create_user("Bob", {"language": "english"})
    several = start_session("terminal")
    assert several["vault"] == str(vault.resolve())  # for the notices in Obsidian, and the setup
    assert {u["slug"] for u in several["users"]} == {"alice", "bob"} and "who they are" in several["next_step"]

    without_course = start_session("app", user="alice")
    assert [c["slug"] for c in without_course["courses"]] == ["computer-vision"]
    assert without_course["course"] is None and "start_session again with `course`" in without_course["next_step"]

    session = start_session("terminal", user="alice", course=course)
    assert session["course"]["slug"] == course
    assert "Session in the terminal" in session["course"]["sessions"][0]["entries"]
    with pytest.raises(ToolError, match="belongs to 'alice'"):
        start_session("terminal", user="bob", course=course)
    with pytest.raises(ToolError, match="Unknown interface"):
        start_session("phone")


def test_start_session_merges_the_preferences_of_the_interface(vault):
    create_user("Alice", {"language": "french", "tone": "casual"}, interface_preferences={"terminal": {"quizzes": "vault"}, "app": {"quizzes": "chat"}})
    assert start_session("terminal")["preferences"] == {"language": "french", "tone": "casual", "quizzes": "vault"}
    assert start_session("app")["preferences"] == {"language": "french", "tone": "casual", "quizzes": "chat"}
    assert "no course yet" in start_session("app")["next_step"]
    vault_empty = vault / "users" / "user-alice.md"
    assert vault_empty.is_file()


def test_list_projects(course):
    create_user("Bob", {"language": "english"})
    create_project("bob", "Robot", "A robot")
    create_project("alice", "Photo album", "Sort my pictures.")
    update_project("pet-classifier", progress="Dataset collected")
    projects = list_projects("alice")
    assert {project["slug"] for project in projects} == {"pet-classifier", "photo-album"}
    pet = next(project for project in projects if project["slug"] == "pet-classifier")
    assert pet["description"] == "Classify the pictures of my cats and dogs."
    assert pet["last_progress"][0].endswith("Dataset collected")
    assert list_projects("bob")[0]["name"] == "Robot"


def test_save_class_refuses_a_broken_link(course, vault):
    with pytest.raises(ToolError, match=r"\[\[class-nowhere\]\]"):
        save_class(course, "Kernels", "", "See [[class-nowhere]] and `[[code]]`.", planned="convolution")
    path = save_class(course, "Kernels", "", "# Kernels\n\nSee [[skill-convolution|convolution]] and `[[code]]`.", planned="convolution")["path"]
    second = save_class(course, "Feature maps", "", f"After [[{path.rsplit('/', 1)[-1][:-3]}#Kernels]]...", planned=None)
    assert second["path"]


def test_log_session_refuses_a_broken_heading(course):
    with pytest.raises(ToolError, match="no heading 'Nope'"):
        log_session(course, "Reviewed [[skill-convolution#Nope]]")


def test_every_note_has_a_type(course, vault):
    save_class(course, "Kernels", "", "A class")
    types = {path.relative_to(vault).as_posix(): vault_io.read(path).metadata.get("type") for path in vault.rglob("*.md")}
    assert types["users/user-alice.md"] == "user"
    assert types["projects/project-pet-classifier.md"] == "project"
    assert types["skills/skill-convolution.md"] == "skill"
    assert types["courses/computer-vision/course-computer-vision.md"] == "course"
    assert types["courses/computer-vision/classes/class-kernels.md"] == "class"
    assert vault_io.read(vault / "courses/computer-vision/classes/class-kernels.md").metadata["course"] == "[[course-computer-vision]]"


def test_save_class_puts_a_blank_line_before_a_table_and_warns_about_the_headings(course, vault):
    content = "# Kernels\n\n### Too deep\n\n**A bold title**\n\nThe sizes :\n| Kernel | Size |\n| --- | --- |\n| blur | 3 |\n\n```\nkeep\n| a |\n| --- |\n```"
    result = save_class(course, "Kernels", "", content, planned="convolution")
    body = vault_io.read(vault / result["path"]).body
    assert "The sizes :\n\n| Kernel | Size |" in body and "keep\n| a |" in body
    warnings = " ".join(result["warnings"])
    assert "a heading ### comes under a heading #" in warnings and "**A bold title** is a title in bold" in warnings
