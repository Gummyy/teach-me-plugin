"""The `teach-vault` command, on the fixture vault of tests/fixtures/teach_them_vault."""

import shutil
from pathlib import Path

import pytest

from teach_me.vault import markdown, plan
from teach_me.vault.cli import main
from teach_me.vault.notes import find_vault

FIXTURE = Path(__file__).parent / "fixtures" / "teach_them_vault"
COURSE = "courses/sql/course-sql.md"


@pytest.fixture
def vault(tmp_path) -> Path:
    """A copy of the fixture vault : its plan is up to date and every check passes."""
    copy = tmp_path / "vault"
    shutil.copytree(FIXTURE, copy)
    return copy


def edit(vault: Path, note: str, old: str, new: str) -> None:
    path = vault / note
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} not in {note}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def check(vault: Path, capsys) -> tuple[int, str]:
    code = main(["check", str(vault)])
    return code, capsys.readouterr().out


# --------------------------------------------------------------------------- #
# markdown
# --------------------------------------------------------------------------- #


def test_links_ignore_code_and_parse_aliases_and_headings():
    text = "[[a]] `[[b]]` [[folder/c#Head\\|Alias]] ![[img/d.png]]\n```\n[[e]]\n```\n[[#Local]]"
    found = [(link.note, link.heading, link.alias) for link in markdown.links(text)]
    assert found == [("a", None, None), ("c", "Head", "Alias"), ("d.png", None, None), ("", "Local", None)]


def test_teacher_blocks_are_removed_indented_or_unclosed():
    text = "a\n- item\n\t%% teacher:start %%\n\tsecret 1\n\t%% teacher:end %%\nb\n%% teacher:start %%\nsecret 2\n"
    assert markdown.remove_teacher_blocks(text) == "a\n- item\nb\n"
    assert [text[start:end].count("secret") for start, end in markdown.teacher_spans(text)] == [1, 1]


def test_teacher_marker_issues():
    assert markdown.teacher_marker_issues("%% teacher:start %%\nx\n%% teacher:end %%\n") == []
    assert markdown.teacher_marker_issues("- item\n  %% teacher:start %%\n  x\n  %% teacher:end %%\n") == []  # in a list item
    issues = markdown.teacher_marker_issues("See %% teacher:start %%\n%%teacher:end%%\n%% teacher:start %%\n%% teacher:start %%\n", first_line=10)
    assert issues[0].startswith("line 10 : `See %% teacher:start %%`") and issues[1].startswith("line 11 : `%%teacher:end%%`")
    assert issues[2].startswith("line 13 : a teacher block starts inside the one of line 12")
    assert issues[3].startswith("line 13 : this teacher block is never closed")
    assert markdown.teacher_marker_issues("%% teacher:end %%\n```\n%% teacher:start %%\n```\n") == ["line 1 : `%% teacher:end %%` closes no teacher block"]


def test_the_layout_is_checked_inside_a_teacher_block_but_not_inside_a_generated_one():
    teacher = "%% teacher:start %%\n\n**Questions**\n\n%% teacher:end %%\n"
    generated = "%% plan:start %%\n\n**Questions**\n\n%% plan:end %%\n%% teach-me:home start %%\n\n**Questions**\n\n%% teach-me:home end 1a2b3c4d %%\n"
    assert len(markdown.layout_issues(teacher)) == 1
    assert markdown.layout_issues(generated) == []
    assert len(markdown.layout_issues("%% teacher:start %%\n\n**A**\n\n%% plan:end %%\n")) == 1  # not a pair : checked


def test_title_keeps_inline_code():
    assert markdown.title("# Write an `AGENTS.md`\n", "x") == "Write an `AGENTS.md`"


# --------------------------------------------------------------------------- #
# plan
# --------------------------------------------------------------------------- #


def test_plan_check_passes_on_an_up_to_date_vault(vault, capsys):
    assert main(["plan", "--check", str(vault)]) == 0
    assert "up to date" in capsys.readouterr().out


def test_plan_follows_the_properties_of_the_steps(vault, capsys):
    edit(vault, "courses/sql/classes/class-joins.md", "duration: 35", "duration: 50")
    edit(vault, "courses/sql/activities/activity-joins-kata.md", "status: proposed", "status: chosen")
    assert main(["plan", "--check", str(vault)]) == 1
    before = (vault / COURSE).read_text(encoding="utf-8")

    assert main(["plan", str(vault)]) == 0
    text = (vault / COURSE).read_text(encoding="utf-8")
    plan = text[text.index("%% plan:start %%") : text.index("%% plan:end %%")]
    extras = text[text.index("%% extras:start %%") : text.index("%% extras:end %%")]
    assert "| 📖 class | 50 |" in plan
    assert "activity-joins-kata" in plan and "activity-joins-kata" not in extras
    assert text.split("%% skills:start %%")[0] == before.split("%% skills:start %%")[0]  # nothing else changes
    assert main(["plan", "--check", str(vault)]) == 0


def test_plan_orders_the_steps_of_a_half_day(vault):
    edit(vault, "courses/sql/exams/quiz-day-2-recall.md", "order: 1", "order: 9")
    main(["plan", str(vault)])
    plan = (vault / COURSE).read_text(encoding="utf-8").split("%% plan:start %%")[1]
    assert plan.index("class-joins") < plan.index("quiz-day-2-recall")


def order(vault: Path, note: str):
    import yaml

    return yaml.safe_load((vault / note).read_text(encoding="utf-8").split("---")[1]).get("order")


QUIZ, JOINS, KATA = "courses/sql/exams/quiz-day-2-recall.md", "courses/sql/classes/class-joins.md", "courses/sql/activities/activity-joins-kata.md"


def test_set_property_keeps_the_other_lines():
    text = "---\ntype: activity\norder: 2\nskills:\n  - '[[a]]'\nstatus: proposed\n---\n\n# X\n"
    assert markdown.set_property(text, "order", 2.5) == text.replace("order: 2", "order: 2.5")
    assert markdown.set_property(text, "skills", None) == "---\ntype: activity\norder: 2\nstatus: proposed\n---\n\n# X\n"
    assert markdown.set_property(text, "day", 3).startswith("---\ntype: activity\norder: 2\nskills:\n  - '[[a]]'\nstatus: proposed\nday: 3\n---")


def test_plan_numbers_the_steps_of_a_half_day_again(vault, capsys):
    edit(vault, KATA, "status: proposed", "status: chosen")
    edit(vault, KATA, "order: 3", "order: 1.5")  # between the quiz and the class
    assert main(["plan", str(vault)]) == 0
    assert (order(vault, QUIZ), order(vault, KATA), order(vault, JOINS)) == (1, 2, 3)
    day = (vault / COURSE).read_text(encoding="utf-8").split("%% plan:start %%")[1]
    assert day.index("quiz-day-2-recall") < day.index("activity-joins-kata") < day.index("class-joins")
    edit(vault, QUIZ, "order: 1\n", "")  # without an order : at the end of its half day
    assert main(["plan", str(vault)]) == 0
    assert (order(vault, KATA), order(vault, JOINS), order(vault, QUIZ)) == (1, 2, 3)
    assert main(["plan", str(vault), "--check"]) == 0


def test_a_step_without_status_is_chosen(vault):
    edit(vault, KATA, "status: proposed\n", "")
    main(["plan", str(vault)])
    plan = (vault / COURSE).read_text(encoding="utf-8").split("%% plan:start %%")[1].split("%% plan:end %%")[0]
    assert "activity-joins-kata" in plan


def test_set_places_a_step_and_rebuilds_the_plan(vault, capsys):
    assert main(["set", str(vault), "Joins kata", "status=chosen", "day=2", "half_day=morning", "order=0", "duration=50"]) == 0
    assert "courses/sql/activities/activity-joins-kata.md: status = chosen, day = 2, half_day = morning, order = 0, duration = 50" in capsys.readouterr().out
    assert (order(vault, KATA), order(vault, QUIZ), order(vault, JOINS)) == (1, 2, 3)
    assert "activity-joins-kata" in (vault / COURSE).read_text(encoding="utf-8").split("%% plan:start %%")[1].split("%% plan:end %%")[0]
    assert main(["set", str(vault), "activity-joins-kata", "status=maybe"]) == 1
    assert "use one of chosen, proposed, dropped" in capsys.readouterr().err
    assert main(["set", str(vault), "join", "day=2"]) == 1
    assert "Did you mean : activity-joins-kata, class-joins" in capsys.readouterr().err
    assert main(["set", str(vault), "class-joins", "teacher=me"]) == 1


def test_swap_exchanges_the_places_of_two_steps(vault, capsys):
    assert main(["swap", str(vault), "class-select", "autonomy-first-queries"]) == 0
    text = (vault / "courses/sql/classes/class-select.md").read_text(encoding="utf-8")
    assert "day: 2" in text and "half_day: afternoon" in text
    assert "day: 1" in (vault / "courses/sql/autonomy/autonomy-first-queries.md").read_text(encoding="utf-8")


def test_init_writes_the_templates_of_a_new_step_which_check_ignores(vault, capsys):
    import json

    assert main(["init", str(vault)]) == 0
    assert "written : templates/activity.md" in capsys.readouterr().out
    assert json.loads((vault / ".obsidian/templates.json").read_text())["folder"] == "templates"
    (vault / "templates/activity.md").write_text("mine")
    assert main(["init", str(vault)]) == 0
    assert (vault / "templates/activity.md").read_text() == "mine"  # the teacher's version is kept
    code, out = check(vault, capsys)
    assert code == 0 and "templates/" not in out


def test_a_step_written_from_a_template_passes_the_check(vault, capsys):
    from teach_me.vault.editing import template

    for kind in ("activity", "quiz"):
        path = vault / f"My own {kind}.md"
        path.write_text(template(kind).replace("{{title}}", f"My own {kind}").replace("day:", "day: 2").replace("order:", "order: 9"))
    main(["plan", str(vault)])
    code, out = check(vault, capsys)
    assert code == 0, out
    assert "My own activity" in (vault / COURSE).read_text(encoding="utf-8")


HAND_DRAWN = "```mermaid\nflowchart LR\n\tA[Day 1] --> B[Day 2]\n\tB -.-> X[Extra · the kata]\n```\n"


def test_plan_draws_the_flowchart_of_the_plan_and_check_warns_about_one_drawn_by_hand(vault, capsys):
    edit(vault, COURSE, "%% plan:start %%", f"%% flowchart:start %%\n%% flowchart:end %%\n\n{HAND_DRAWN}\n%% plan:start %%")
    assert main(["plan", str(vault)]) == 0
    chart = (vault / COURSE).read_text(encoding="utf-8").split("%% flowchart:start %%")[1].split("%% flowchart:end %%")[0]
    assert "flowchart LR" in chart and '["Day 1 AM · ' in chart and '("Day 2 PM · ' in chart and '((("' in chart
    assert 'X0["Extra · Joins kata"]' in chart and '-.-> X0' in chart  # the proposed kata
    code, out = check(vault, capsys)
    assert code == 0 and "a flowchart drawn by hand" in out and out.count("drawn by hand") == 1


def test_the_exports_keep_the_flowchart_of_the_chosen_steps_only(vault, tmp_path):
    edit(vault, COURSE, "%% plan:start %%", f"%% flowchart:start %%\n%% flowchart:end %%\n\n{HAND_DRAWN}\n%% plan:start %%")
    main(["plan", str(vault)])
    main(["export", str(vault), str(tmp_path / "students")])
    text = (tmp_path / "students" / COURSE).read_text(encoding="utf-8")
    assert "Extra" not in text and "A[Day 1]" not in text and '["Day 1 AM · ' in text


def test_plan_leaves_out_a_missing_block(vault, capsys):
    edit(vault, COURSE, "%% skills:start %%\n", "")
    assert main(["plan", str(vault)]) == 0
    assert "no '%% skills:start %%'" in capsys.readouterr().out
    edit(vault, COURSE, "%% extras:start %%\n", "")  # optional : a course exported for a teacher has no extras
    assert main(["plan", str(vault)]) == 0
    assert "extras" not in capsys.readouterr().out


def test_export_for_a_teacher_keeps_the_chosen_course_with_its_teacher_parts(vault, tmp_path, capsys):
    import json

    edit(vault, COURSE, "%% plan:start %%", f"%% flowchart:start %%\n%% flowchart:end %%\n\n{HAND_DRAWN}\n%% plan:start %%")
    edit(vault, "courses/sql/classes/class-joins.md", "the first class]]", "the first class]]. Then try [[activity-joins-kata|the kata]]")
    main(["init", str(vault)])
    main(["plan", str(vault)])
    capsys.readouterr()
    teacher = tmp_path / "teacher"
    assert main(["export", str(vault), str(teacher), "--teacher"]) == 0
    out = capsys.readouterr().out
    assert "1 steps not chosen left out, 2 links to them turned into text" in out and "Teacher vault : " in out and "0 failure(s)" in out
    assert not (teacher / "courses/sql/activities/activity-joins-kata.md").exists() and not (teacher / "teacher.md").exists()
    assert "Then try the kata" in (teacher / "courses/sql/classes/class-joins.md").read_text(encoding="utf-8")
    course = (teacher / COURSE).read_text(encoding="utf-8")
    assert "Extra activities" not in course and "Extra ·" not in course and "A[Day 1]" not in course
    assert "%% teacher:start %%" in course and "class-joins" in course.split("%% plan:start %%")[1]
    assert (teacher / "courses/sql/instructions").is_dir()  # the teacher's notes
    assert (teacher / "Home.md").is_file() and (teacher / "templates/activity.md").is_file()
    assert (teacher / ".teach-them/version").read_text().strip() != "0"
    assert json.loads((teacher / ".obsidian/core-plugins.json").read_text())["slides"] is True  # the teacher profile
    assert main(["plan", str(teacher), "--check"]) == 0
    code, out = check(teacher, capsys)
    assert code == 0 and "drawn by hand" not in out and "version" not in out and "dropped" not in out


def test_plan_reports_a_note_it_cannot_read(vault, capsys):
    edit(vault, "courses/sql/classes/class-joins.md", 'description: "Inner and outer joins."', "description: Joins : inner and outer.")
    assert main(["plan", str(vault)]) == 1
    out = capsys.readouterr().out
    assert "courses/sql/classes/class-joins.md: invalid YAML frontmatter" in out and "left out of the tables" in out


def test_plan_shows_the_dates_of_the_course(vault):
    edit(vault, COURSE, "dates: []", "dates:\n  - 2027-01-11\n  - 2027-01-13\n  - 2027-01-15")
    edit(vault, "courses/sql/classes/class-joins.md", "day: 2", "day: 2\ndate: 2027-01-14")
    main(["plan", str(vault)])
    plan = (vault / COURSE).read_text(encoding="utf-8").split("%% plan:start %%")[1]
    assert "| 1 · 2027-01-11 | morning | [[class-select" in plan
    assert "| 2 · 2027-01-14 | morning | [[class-joins" in plan  # the step's own date first
    assert "| 2 · 2027-01-13 | afternoon | [[autonomy-first-queries" in plan


def test_plan_lists_the_dropped_steps_and_the_steps_of_each_day_note(vault):
    edit(vault, COURSE, "## Helpers", "## Dropped steps\n\n%% dropped:start %%\n%% dropped:end %%\n\n## Helpers")
    edit(vault, "courses/sql/instructions/instructions-day-1.md", "audience: teacher", "audience: teacher\nday: 2")
    edit(vault, "courses/sql/instructions/instructions-day-1.md", "1. [[class-select]]", "%% day:start %%\n%% day:end %%")
    edit(vault, "courses/sql/activities/activity-joins-kata.md", "status: proposed", "status: dropped")
    edit(vault, "courses/sql/autonomy/autonomy-first-queries.md", "duration: 180", "duration: 0")
    main(["plan", str(vault)])
    dropped = (vault / COURSE).read_text(encoding="utf-8").split("%% dropped:start %%")[1]
    assert "[[activity-joins-kata\\|Joins kata]]" in dropped.split("%% dropped:end %%")[0]
    day = (vault / "courses/sql/instructions/instructions-day-1.md").read_text(encoding="utf-8")
    rows = [line for line in day.splitlines() if line.startswith("| ") and "[[" in line]
    assert [row.split(" | ")[2] for row in rows] == ["[[quiz-day-2-recall\\|Recall quiz · day 2]]", "[[class-joins\\|Joins]]", "[[autonomy-first-queries\\|First queries]]"]
    assert "| 🧭 autonomy |  |" in rows[2]  # no duration rather than 0
    assert main(["plan", "--check", str(vault)]) == 0


def test_dropped_steps_leave_the_plan(vault):
    edit(vault, "courses/sql/classes/class-joins.md", "status: chosen", "status: dropped")
    main(["plan", str(vault)])
    assert "class-joins" not in (vault / COURSE).read_text(encoding="utf-8").split("%% plan:start %%")[1].split("%% plan:end %%")[0]


# --------------------------------------------------------------------------- #
# check
# --------------------------------------------------------------------------- #


def test_check_passes_on_the_fixture_and_lists_the_postponed_corrections(vault, capsys):
    code, out = check(vault, capsys)
    assert code == 0, out
    assert "presentation-final.md: expected outcome or correction postponed" in out


def autonomy(vault: Path, slug: str, day: int, half_day: str = "afternoon", order: int = 1) -> None:
    (vault / f"courses/sql/autonomy/autonomy-{slug}.md").write_text(
        f'---\ntype: autonomy\ncourse: "[[course-sql]]"\nday: {day}\nhalf_day: {half_day}\norder: {order}\nstatus: chosen\naudience: student\ncssclasses:\n  - teach-me\n  - teach-me-autonomy\n---\n\n# {slug}\n',
        encoding="utf-8",
    )


def test_check_warns_about_the_rhythm_without_failing(vault, capsys):
    code, out = check(vault, capsys)
    assert code == 0
    assert "warning: courses/sql/course-sql.md: 0 deliverable(s) chosen, plan at least 2 (preferably 3)" in out
    assert "autonomy half days in a row" not in out
    autonomy(vault, "day-1", 1)
    autonomy(vault, "day-2-bis", 2, order=2)  # the same half day as autonomy-first-queries : counted once
    code, out = check(vault, capsys)
    assert "autonomy half days in a row" not in out
    autonomy(vault, "day-3", 3, half_day="morning")
    code, out = check(vault, capsys)
    assert code == 0, out  # the quiz and the class in between don't break the run
    assert "3 autonomy half days in a row without a deliverable or an activity (autonomy-day-1 → autonomy-day-3)" in out
    assert "0 failure(s), 5 warning(s)." in out  # with the 2 half days too short, and the autonomy half days the course note doesn't plan
    edit(vault, "courses/sql/activities/activity-joins-kata.md", "status: proposed", "status: chosen")
    code, out = check(vault, capsys)
    assert "autonomy half days in a row" not in out


def test_check_warns_about_a_half_day_too_full_or_too_empty(vault, capsys):
    code, out = check(vault, capsys)
    assert "day 1 morning holds only 40 minutes of steps, for a half day of 180" in out
    edit(vault, "courses/sql/classes/class-select.md", "duration: 40", "duration: 200")
    code, out = check(vault, capsys)
    assert code == 0 and "day 1 morning holds 200 minutes of steps, for a half day of 180 : move or drop a step" in out
    edit(vault, COURSE, "half_day_hours: 3", "half_day_hours: 4")
    code, out = check(vault, capsys)
    assert "day 1 morning holds" not in out and "day 2 morning holds only 45 minutes of steps, for a half day of 240" in out


def test_check_warns_when_the_plan_differs_from_the_settings(vault, capsys):
    code, out = check(vault, capsys)
    assert "the course note says" not in out
    edit(vault, COURSE, "activity_half_days: 4", "activity_half_days: 6")
    edit(vault, "courses/sql/autonomy/autonomy-first-queries.md", "status: chosen", "status: dropped")
    code, out = check(vault, capsys)
    assert code == 0
    assert "course-sql.md: the plan has 4 activity half days, the course note says 6 (`activity_half_days`)" in out
    assert "the plan has 0 autonomy half days, the course note says 1 (`autonomy_half_days`)" in out


def test_check_warns_about_a_link_to_a_dropped_step(vault, capsys):
    edit(vault, "courses/sql/classes/class-joins.md", "# Joins", "# Joins\n\nNext : [[activity-joins-kata|the kata]].")
    code, out = check(vault, capsys)
    assert "is dropped" not in out
    edit(vault, "courses/sql/activities/activity-joins-kata.md", "status: proposed", "status: dropped")
    code, out = check(vault, capsys)
    assert code == 0 and "class-joins.md: [[activity-joins-kata|the kata]] → activity-joins-kata is dropped" in out


def test_check_reports_a_broken_link(vault, capsys):
    edit(vault, "courses/sql/classes/class-joins.md", "[[class-select#Content|the first class]]", "[[class-selekt]]")
    code, out = check(vault, capsys)
    assert code == 1
    assert "class-joins.md: [[class-selekt]] → no such note" in out


def test_check_reports_a_broken_heading(vault, capsys):
    edit(vault, "courses/sql/classes/class-joins.md", "class-select#Content", "class-select#Contents")
    code, out = check(vault, capsys)
    assert code == 1 and "no heading 'Contents' in class-select" in out


def test_check_reports_a_broken_link_in_the_properties(vault, capsys):
    edit(vault, "courses/sql/classes/class-joins.md", '"[[skill-joins]]"', '"[[skill-join]]"')
    code, out = check(vault, capsys)
    assert code == 1 and "[[skill-join]] → no such note" in out


def test_check_reports_an_unevaluated_skill(vault, capsys):
    edit(vault, "courses/sql/exams/presentation-final.md", '  - "[[skill-joins]]"\n', "")
    code, out = check(vault, capsys)
    assert code == 1 and "skills/skill-joins.md: evaluated by no chosen quiz" in out


def test_check_reports_a_day_without_recall(vault, capsys):
    edit(vault, "courses/sql/exams/quiz-day-2-recall.md", "order: 1", "order: 9")
    code, out = check(vault, capsys)
    assert code == 1 and "day 2 opens with class-joins, not with a recall quiz" in out


def test_check_reports_a_missing_exam_section(vault, capsys):
    edit(vault, "courses/sql/exams/quiz-day-2-recall.md", "## Correction", "## Grading")
    code, out = check(vault, capsys)
    assert code == 1 and "quiz-day-2-recall.md: missing section(s) Correction" in out


def test_check_reports_a_teacher_link_outside_a_teacher_block(vault, capsys):
    edit(vault, COURSE, "- [[helper-cheat-sheet|Cheat sheet]]", "- [[helper-cheat-sheet|Cheat sheet]]\n- [[instructions-day-1]]")
    code, out = check(vault, capsys)
    assert code == 1 and "course-sql.md: [[instructions-day-1]] → instructions-day-1 is a teacher note" in out


def test_check_reports_a_broken_teacher_block_and_export_refuses_it(vault, tmp_path, capsys):
    edit(vault, "courses/sql/classes/class-joins.md", "# Joins", "# Joins\n\n%% teacher:start %%\nThe answer.\n")
    code, out = check(vault, capsys)
    assert code == 1 and "class-joins.md: line" in out and "this teacher block is never closed" in out
    assert main(["export", str(vault), str(tmp_path / "student")]) == 1
    assert "Some teacher blocks are broken" in capsys.readouterr().err and not (tmp_path / "student").exists()


def test_check_reports_an_invalid_frontmatter(vault, capsys):
    edit(vault, "skills/skill-select.md", 'section: "1 · Simple queries"', 'section: "1 · Simple queries')
    code, out = check(vault, capsys)
    assert code == 1 and "skills/skill-select.md: invalid YAML frontmatter" in out


def test_check_reports_a_duplicate_file_name(vault, capsys):
    shutil.copy(vault / "skills/skill-select.md", vault / "projects/skill-select.md")
    code, out = check(vault, capsys)
    assert code == 1 and "same file name as another note" in out


# --------------------------------------------------------------------------- #
# export
# --------------------------------------------------------------------------- #


def test_export_builds_the_student_vault(vault, tmp_path, capsys):
    destination = tmp_path / "student"
    assert main(["export", str(vault), str(destination), "--until-day", "3"]) == 0
    assert "Student vault : 11 notes checked, 0 failure(s)." in capsys.readouterr().out

    assert not (destination / "courses/sql/instructions/instructions-day-1.md").exists()
    assert "localgraph" in (destination / ".obsidian/workspace.json").read_text(encoding="utf-8")  # a layout of its own, not the teacher's
    assert (destination / ".obsidian/app.json").exists()
    assert (destination / "courses/sql/helpers/cheat-sheet/queries.sql").exists()
    quiz = (destination / "courses/sql/exams/quiz-day-2-recall.md").read_text(encoding="utf-8")
    assert "## Instructions for the students" in quiz and "Expected outcome" not in quiz and "teacher:" not in quiz
    course = (destination / COURSE).read_text(encoding="utf-8")
    assert "For the teacher" not in course and "[[helper-cheat-sheet|Cheat sheet]]" in course


def test_export_lays_the_student_vault_out_like_a_teach_me_vault(vault, tmp_path, capsys):
    import yaml

    from teach_me.database import dashboards
    from teach_me.database.migrations import current_version

    destination = tmp_path / "student"
    edit(vault, "courses/sql/classes/class-joins.md", "# Joins", "# Joins\n\nThen [[activity-joins-kata|the kata]].")
    assert main(["export", str(vault), str(destination), "--until-day", "1"]) == 0
    out = capsys.readouterr().out
    assert "sql: given out up to day 1" in out and "courses/sql/exams/quiz-day-2-recall.md" in out

    def note(path: str) -> tuple[dict, str]:
        text = (destination / path).read_text(encoding="utf-8")
        _, raw, body = text.split("---\n", 2)
        return yaml.safe_load(raw), body.strip("\n")

    assert (destination / ".teach-me/version").read_text() == f"{current_version()}\n"
    assert {path.name for path in (destination / "bases").iterdir()} == {*dashboards.BASES, "class.base"}
    home, body = note("Home.md")
    assert home["type"] == "home" and "![[home.base#Courses]]" in body and "## ✏️ My notes" in body

    course, body = note(COURSE)
    assert course["name"] == course["title"] == "SQL in three days" and course["status"] == "active" and course["source"] == "teach-them"
    assert body.startswith("# SQL in three days\n\n%% teach-me:class-dashboard start %%") and "![[class.base#Plan]]" in body
    assert "%% plan:start %%" not in body and "%% extras:start %%" not in body and "[[skill-select" in body  # the skills table stays
    assert "## Plan" not in body and "## Extra activities" not in body and "## Helpers" in body
    assert body.rstrip().endswith("## ✏️ My notes")

    select, _ = note("courses/sql/classes/class-select.md")
    assert (select["id"], select["title"], select["status"], select["order"]) == ("class-select", "SELECT in a nutshell", "new", 1)
    joins, body = note("courses/sql/classes/class-joins.md")
    assert joins["status"] == "planned" and joins["order"] == 3 and "Then the kata." in body
    quiz, body = note("courses/sql/exams/quiz-day-2-recall.md")
    assert quiz["status"] == "planned" and "handed out on day 2" in body and "Instructions for the students" not in body
    skill, _ = note("skills/skill-select.md")
    assert skill["name"] == "Write a SELECT query" and "status" not in skill
    assert not (destination / "courses/sql/activities/activity-joins-kata.md").exists()  # an extra, not chosen


def test_export_removes_the_sections_left_empty_only():
    from teach_me.vault.export import remove_empty_sections

    body = "# T\n\n## Plan\n\n\n## Projects\n\n### A\n\ntext\n\n## Extras\n\n### Empty\n\n## End\n"
    assert remove_empty_sections(body) == "# T\n\n## Projects\n\n### A\n\ntext\n"


def test_export_gives_out_the_days_whose_date_has_come(vault, tmp_path):
    from datetime import date

    from teach_me.vault.export import export

    edit(vault, COURSE, "dates: []", "dates:\n  - 2027-01-11\n  - 2027-01-13\n  - 2027-01-15")
    result = export(vault, tmp_path / "student", today=date(2027, 1, 13))
    assert result.released == {"course-sql": 2} and result.held_back == []
    assert "status: assigned" in (tmp_path / "student/courses/sql/exams/quiz-day-2-recall.md").read_text(encoding="utf-8")
    assert export(vault, tmp_path / "student", force=True, today=date(2027, 1, 1)).released == {"course-sql": 0}


def test_the_teacher_profile_is_checked_but_never_exported(vault, tmp_path, capsys):
    (vault / "teacher.md").write_text(
        "---\ntype: teacher\naudience: teacher\n---\n\n# Teacher profile\n\nWednesday afternoon is free. Uses [[skill-select]] as a first skill.\n",
        encoding="utf-8",
    )
    code, out = check(vault, capsys)
    assert code == 0, out
    destination = tmp_path / "student"
    assert main(["export", str(vault), str(destination)]) == 0
    assert not (destination / "teacher.md").exists()


def test_export_turns_the_links_to_teacher_notes_into_text(vault, tmp_path):
    edit(vault, "courses/sql/autonomy/autonomy-first-queries.md", "Use the", "Read [[instructions-day-1|the plan of day 1]]. Use the")
    main(["export", str(vault), str(tmp_path / "student")])
    text = (tmp_path / "student/courses/sql/autonomy/autonomy-first-queries.md").read_text(encoding="utf-8")
    assert "Read the plan of day 1. Use the [[helper-cheat-sheet|cheat sheet]]." in text


def test_export_reports_a_link_broken_by_a_removed_block(vault, tmp_path, capsys):
    edit(vault, "courses/sql/classes/class-joins.md", "class-select#Content", "class-select#Questions to ask the room")
    assert main(["export", str(vault), str(tmp_path / "student")]) == 1
    assert "no heading 'Questions to ask the room' in class-select" in capsys.readouterr().out


def test_export_refuses_a_destination_inside_the_vault_or_existing(vault, tmp_path, capsys):
    assert main(["export", str(vault), str(vault / "student")]) == 1
    (tmp_path / "student").mkdir()
    assert main(["export", str(vault), str(tmp_path / "student")]) == 1
    assert main(["export", str(vault), str(tmp_path / "student"), "--force"]) == 0
    assert "must be outside" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# vault detection
# --------------------------------------------------------------------------- #


def test_find_vault(vault, tmp_path):
    assert find_vault(vault / "courses/sql/classes/class-select.md") == vault.resolve()
    assert find_vault(vault / "skills/skill-select.md") == vault.resolve()
    (tmp_path / "other/courses/x").mkdir(parents=True)
    (tmp_path / "other/courses/x/notes.md").write_text("---\ntype: class\n---\n", encoding="utf-8")
    assert find_vault(tmp_path / "other/courses/x/notes.md") is None


# --------------------------------------------------------------------------- #
# cssclasses, init, scheme
# --------------------------------------------------------------------------- #


def test_plan_adds_the_cssclasses_and_check_warns_when_they_are_missing(vault, capsys):
    edit(vault, "skills/skill-joins.md", "cssclasses:\n  - teach-me\n  - teach-me-skill\n", "")
    code, out = check(vault, capsys)
    assert code == 0 and "warning: skills/skill-joins.md: its `cssclasses` lack teach-me, teach-me-skill" in out
    assert main(["plan", str(vault)]) == 0
    assert "cssclasses added to 1 note(s) : skills/skill-joins.md" in capsys.readouterr().out
    assert markdown.parse_frontmatter((vault / "skills/skill-joins.md").read_text(encoding="utf-8"))[0]["cssclasses"] == ["teach-me", "teach-me-skill"]
    code, out = check(vault, capsys)
    assert "cssclasses" not in out


def test_plan_keeps_the_cssclasses_of_the_teacher(vault, capsys):
    edit(vault, "skills/skill-joins.md", "  - teach-me-skill\n", "  - wide\n")
    assert main(["plan", str(vault)]) == 0
    assert "skill-joins" not in capsys.readouterr().out
    code, out = check(vault, capsys)
    assert "skills/skill-joins.md: its `cssclasses` lack teach-me-skill" in out


def test_init_writes_the_teacher_settings_and_scheme_changes_the_colours(vault, capsys):
    import json

    assert main(["init", str(vault)]) == 0
    settings = vault / ".obsidian"
    assert json.loads((settings / "core-plugins.json").read_text())["slides"] is True
    assert json.loads((settings / "appearance.json").read_text())["enabledCssSnippets"] == ["teach-me", "teach-me-scheme-bear"]
    assert json.loads((settings / "bookmarks.json").read_text())["items"][0]["path"] == "Home.md"
    assert main(["scheme", str(vault), "ocean"]) == 0
    assert json.loads((settings / "appearance.json").read_text())["enabledCssSnippets"] == ["teach-me", "teach-me-scheme-ocean"]


def test_init_writes_the_teachers_home_which_plan_keeps_and_export_leaves_out(vault, tmp_path, capsys):
    assert main(["init", str(vault)]) == 0
    home = (vault / "Home.md").read_text(encoding="utf-8")
    assert "audience: teacher" in home and "![[teacher.base#Plan]]" in home and "![[teacher.base#Extra activities]]" in home
    assert "[[teacher|" not in home  # no profile yet
    assert "status == \"proposed\"" in (vault / "bases/teacher.base").read_text(encoding="utf-8")
    code, out = check(vault, capsys)
    assert code == 0, out

    edit(vault, "Home.md", "## ✏️ My notes", "## ✏️ My notes\n\nRemember the projector.")
    (vault / "teacher.md").write_text("---\ntype: teacher\naudience: teacher\n---\n\n# Profile\n", encoding="utf-8")
    assert main(["plan", str(vault)]) == 0
    home = (vault / "Home.md").read_text(encoding="utf-8")
    assert "[[teacher|🧑‍🏫 Your profile]]" in home and "Remember the projector." in home
    capsys.readouterr()
    assert main(["init", str(vault)]) == 0
    assert "written : Home.md" not in capsys.readouterr().out  # up to date : left as is

    assert main(["export", str(vault), str(tmp_path / "student")]) == 0
    assert not (tmp_path / "student/bases/teacher.base").exists()
    assert not (tmp_path / "student/Guide.md").exists()


def test_the_guide_explains_each_step_to_the_teacher(vault, tmp_path, capsys):
    assert main(["init", str(vault)]) == 0
    guide = (vault / "Guide.md").read_text(encoding="utf-8")
    assert "audience: teacher" in guide and "[[Guide|🧭 The guide]]" in (vault / "Home.md").read_text(encoding="utf-8")
    for step in ("Finding activities", "Choosing the plan", "Preparing the content", "Exporting", "Running the course", "Templates : Insert template", "2.5"):
        assert step in guide
    edit(vault, "Guide.md", "## ✏️ My notes", "## ✏️ My notes\n\nMy own tips.")
    assert main(["plan", str(vault)]) == 0
    assert "My own tips." in (vault / "Guide.md").read_text(encoding="utf-8")
    assert main(["export", str(vault), str(tmp_path / "teacher"), "--teacher"]) == 0
    assert "My own tips." not in (tmp_path / "teacher/Guide.md").read_text(encoding="utf-8")  # the plugin's guide, not the teacher's notes


def test_migrate_brings_a_vault_written_before_versions_to_the_current_one(vault, tmp_path, capsys):
    import json

    from teach_me.vault import migrations

    (vault / ".teach-them/version").unlink()  # a vault of the first test courses : teacher.md opened with it
    homepage = vault / ".obsidian/plugins/homepage"
    homepage.mkdir(parents=True)
    (homepage / "manifest.json").write_text("{}")
    (homepage / "data.json").write_text(json.dumps({"homepages": {"Main Homepage": {"value": "teacher.md"}}}))
    code, out = check(vault, capsys)
    assert code == 0 and "warning: this vault is at version 0 of teach-them" in out and "run `teach-vault migrate`" in out

    assert main(["migrate", str(vault)]) == 0
    out = capsys.readouterr().out
    assert f"Migrated from version 0 to {migrations.current_version()}" in out
    assert (vault / ".teach-them/version").read_text() == f"{migrations.current_version()}\n"
    assert (vault / "Home.md").is_file() and (vault / "bases/teacher.base").is_file()
    assert (vault / "templates/presentation.md").is_file() and (vault / "Guide.md").is_file()
    assert json.loads((homepage / "data.json").read_text())["homepages"]["Main Homepage"]["value"] == "Home.md"
    backups = list((vault / ".teach-them/backups").iterdir())
    assert len(backups) == 1 and (backups[0] / COURSE).is_file()
    code, out = check(vault, capsys)
    assert code == 0 and "version" not in out
    assert main(["migrate", str(vault)]) == 0 and "nothing to do" in capsys.readouterr().out

    assert main(["export", str(vault), str(tmp_path / "student")]) == 0
    assert not (tmp_path / "student/.teach-them").exists()


def test_init_gives_a_new_vault_the_current_version(tmp_path):
    from teach_me.vault import migrations

    assert main(["init", str(tmp_path / "new")]) == 0
    assert migrations.vault_version(tmp_path / "new") == migrations.current_version()


def test_export_gives_the_students_the_student_settings_in_the_teachers_colours(vault, tmp_path, capsys):
    import json

    assert main(["init", str(vault), "--scheme", "plum"]) == 0
    (vault / ".obsidian" / "workspace.json").write_text("{}")
    assert main(["export", str(vault), str(tmp_path / "students")]) == 0
    settings = tmp_path / "students" / ".obsidian"
    assert json.loads((settings / "workspace.json").read_text()) != {}  # the layout of a new vault, not the teacher's
    assert json.loads((settings / "core-plugins.json").read_text())["slides"] is False  # the student profile, not the teacher's
    assert json.loads((settings / "appearance.json").read_text())["enabledCssSnippets"] == ["teach-me", "teach-me-scheme-plum"]
    assert json.loads((settings / "bookmarks.json").read_text())["items"][0]["path"] == "Home.md"


def plugin(vault: Path, plugin_id: str) -> None:
    folder = vault / ".obsidian" / "plugins" / plugin_id
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(f'{{"id": "{plugin_id}"}}')
    (folder / "main.js").write_text("// the plugin")
    (folder / "data.json").write_text('{"the teacher": "settings"}')


def test_init_says_which_shortcuts_need_a_community_plugin(vault, capsys):
    assert main(["init", str(vault)]) == 0
    out = capsys.readouterr().out
    assert "`homepage` isn't installed" in out and "Ctrl/Cmd+Shift+H" in out
    plugin(vault, "homepage")
    plugin(vault, "obsidian-editor-shortcuts")
    assert main(["init", str(vault)]) == 0
    assert "isn't installed" not in capsys.readouterr().out


def test_export_takes_the_community_plugins_along_but_not_git(vault, tmp_path, capsys):
    import json

    for plugin_id in ("homepage", "obsidian-editor-shortcuts", "obsidian-git"):
        plugin(vault, plugin_id)
    assert main(["export", str(vault), str(tmp_path / "students")]) == 0
    assert "Community plugins copied along : homepage, obsidian-editor-shortcuts" in capsys.readouterr().out
    settings = tmp_path / "students" / ".obsidian"
    assert json.loads((settings / "community-plugins.json").read_text()) == ["homepage", "obsidian-editor-shortcuts"]
    assert (settings / "plugins" / "homepage" / "main.js").is_file() and not (settings / "plugins" / "obsidian-git").exists()
    homepage = json.loads((settings / "plugins" / "homepage" / "data.json").read_text())  # the student's, not the teacher's
    assert homepage["homepages"]["Main Homepage"]["value"] == "Home.md"
    hotkeys = json.loads((settings / "hotkeys.json").read_text())
    assert "homepage:open-homepage" in hotkeys and "obsidian-editor-shortcuts:goToNextHeading" in hotkeys


def test_export_says_when_the_shortcuts_lack_their_plugins(vault, tmp_path, capsys):
    assert main(["export", str(vault), str(tmp_path / "students")]) == 0
    assert "note: the community plugin `homepage` isn't installed" in capsys.readouterr().out


def test_check_warns_about_the_layout_and_plan_puts_the_tables_right(vault, capsys):
    edit(vault, "courses/sql/classes/class-joins.md", "# Joins", "# Joins\n\n%% a comment %%\n| a | b |\n| --- | --- |\n\n### Content\n\n**A title in bold**\n")
    code, out = check(vault, capsys)
    assert code == 0  # written before the turn that checks it : warnings, fixed when the note is next edited
    line = (vault / "courses/sql/classes/class-joins.md").read_text(encoding="utf-8").split("\n").index("**A title in bold**") + 1
    assert "warning: courses/sql/classes/class-joins.md: line" in out and "a table needs a blank line before it" in out
    assert f"line {line} : **A title in bold**" in out  # the line of the file, frontmatter included
    assert "a heading ### comes under a heading #" in out and "**A title in bold** is a title in bold" in out
    assert main(["plan", str(vault)]) == 0
    assert "%% a comment %%\n\n| a | b |" in (vault / "courses/sql/classes/class-joins.md").read_text(encoding="utf-8")


def test_the_generated_blocks_leave_a_blank_line_before_their_tables():
    text, found = plan.replace_block("%% plan:start %%\nold\n%% plan:end %%", "plan", "| a |\n| --- |\n")
    assert found and text == "%% plan:start %%\n\n| a |\n| --- |\n\n%% plan:end %%"
    assert markdown.layout_issues(text) == []
