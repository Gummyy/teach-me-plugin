"""The plugin's hooks : `teach-vault hook record` and `teach-vault hook stop`."""

import io
import json
import shutil

import pytest

from teach_me.vault import hooks
from tests.test_teach_vault import COURSE, FIXTURE, edit


@pytest.fixture
def vault(tmp_path, monkeypatch):
    monkeypatch.setenv(hooks.DATA_ENV, str(tmp_path / "data"))
    copy = tmp_path / "vault"
    shutil.copytree(FIXTURE, copy)
    return copy


def event(**fields) -> io.StringIO:
    return io.StringIO(json.dumps({"session_id": "s1", "cwd": "/", **fields}))


def record(path) -> int:
    return hooks.record(event(tool_name="Edit", tool_input={"file_path": str(path)}))


def stop(active=False) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = hooks.stop(event(stop_hook_active=active), out, err)
    return code, out.getvalue(), err.getvalue()


def pending(tmp_path) -> list[str]:
    file = tmp_path / "data" / "teach-them" / "pending-s1.txt"
    lines = file.read_text().splitlines() if file.exists() else []
    return [line for line in lines if line.strip() and not line.startswith("note\t")]  # the vaults ; the notes written are tested apart


def test_record_ignores_files_outside_a_teach_them_vault(vault, tmp_path):
    (tmp_path / "notes.md").write_text("# Notes\n")
    assert record(tmp_path / "notes.md") == 0
    assert record(vault / "courses/sql/helpers/cheat-sheet/queries.sql") == 0
    assert pending(tmp_path) == []
    assert stop() == (0, "", "")


def test_record_remembers_the_vault_once(vault, tmp_path):
    record(vault / "courses/sql/classes/class-joins.md")
    record(vault / "skills/skill-select.md")
    assert pending(tmp_path) == [str(vault.resolve())]


def test_record_without_plugin_data_does_nothing(vault, tmp_path, monkeypatch):
    monkeypatch.delenv(hooks.DATA_ENV)
    assert record(vault / "skills/skill-select.md") == 0
    assert hooks.stop(event(), io.StringIO(), io.StringIO()) == 0


def test_stop_rebuilds_the_plan_and_clears_the_list(vault, tmp_path):
    edit(vault, "courses/sql/classes/class-joins.md", "duration: 35", "duration: 50")
    record(vault / "courses/sql/classes/class-joins.md")
    assert stop() == (0, "", "")
    assert "| 📖 class | 50 |" in (vault / COURSE).read_text(encoding="utf-8")
    assert pending(tmp_path) == []


def test_stop_blocks_once_on_a_failure_then_reports_it(vault, tmp_path):
    edit(vault, "courses/sql/classes/class-joins.md", "[[class-select#Content|the first class]]", "[[class-selekt]]")
    record(vault / "courses/sql/classes/class-joins.md")

    code, out, err = stop()
    assert code == 2 and "[[class-selekt]] → no such note" in err and out == ""
    assert pending(tmp_path) == [str(vault.resolve())]  # checked again at the next stop

    code, out, err = stop(active=True)
    assert code == 0 and err == ""
    assert "[[class-selekt]]" in json.loads(out)["systemMessage"]
    assert pending(tmp_path) == []


def test_stop_passes_once_the_model_fixed_the_failure(vault, tmp_path):
    edit(vault, "courses/sql/classes/class-joins.md", "[[class-select#Content|the first class]]", "[[class-selekt]]")
    record(vault / "courses/sql/classes/class-joins.md")
    assert stop()[0] == 2
    edit(vault, "courses/sql/classes/class-joins.md", "[[class-selekt]]", "[[class-select]]")
    assert stop(active=True) == (0, "", "")


# --------------------------------------------------------------------------- #
# Codex and Antigravity
# --------------------------------------------------------------------------- #


def test_record_reads_the_files_of_a_codex_patch(vault, tmp_path):
    patch = (
        "*** Begin Patch\n"
        f"*** Update File: {vault / 'courses/sql/classes/class-joins.md'}\n"
        "@@\n-a\n+b\n"
        "*** Add File: notes.txt\n+hello\n"
        "*** End Patch\n"
    )
    assert hooks.record(event(tool_name="apply_patch", tool_input={"command": patch})) == 0
    assert pending(tmp_path) == [str(vault.resolve())]


def test_record_reads_a_relative_path_from_the_cwd(vault, tmp_path):
    patch = "*** Begin Patch\n*** Add File: skills/skill-new.md\n+x\n*** End Patch\n"
    hooks.record(io.StringIO(json.dumps({"session_id": "s1", "cwd": str(vault), "tool_input": {"input": patch}})))
    assert pending(tmp_path) == [str(vault.resolve())]


def test_record_with_the_data_folder_of_codex_or_antigravity(vault, tmp_path, monkeypatch):
    monkeypatch.delenv(hooks.DATA_ENV)
    monkeypatch.setenv(hooks.OTHER_DATA_ENV, str(tmp_path / "data"))
    record(vault / "skills/skill-select.md")
    assert pending(tmp_path) == [str(vault.resolve())]


def antigravity(**fields) -> io.StringIO:
    return io.StringIO(json.dumps({"conversationId": "s1", "workspacePaths": ["/"], "hookEventName": "PostToolUse", **fields}))


def test_antigravity_record_answers_json(vault, tmp_path):
    out = io.StringIO()
    # the arguments of edit_file in Antigravity 1.5.24
    args = {"Path": str(vault / "skills/skill-select.md"), "Target": "old", "Replacement": "new"}
    call = {"id": "call_1", "name": "edit_file", "args": args}
    assert hooks.record(antigravity(toolCall=call), out, agent="antigravity") == 0
    assert json.loads(out.getvalue()) == {}
    assert pending(tmp_path) == [str(vault.resolve())]


def antigravity_stop(active=False) -> tuple[int, dict]:
    out = io.StringIO()
    code = hooks.stop(antigravity(hookEventName="Stop", continuationActive=active), out, io.StringIO(), agent="antigravity")
    return code, json.loads(out.getvalue())


def test_antigravity_stop_continues_once_on_a_failure_then_reports_it(vault, tmp_path):
    edit(vault, "courses/sql/classes/class-joins.md", "[[class-select#Content|the first class]]", "[[class-selekt]]")
    call = {"name": "write_file", "args": {"path": str(vault / "courses/sql/classes/class-joins.md")}}
    hooks.record(antigravity(toolCall=call), io.StringIO(), agent="antigravity")

    code, answer = antigravity_stop()
    assert code == 0 and answer["decision"] == "continue" and "[[class-selekt]] → no such note" in answer["reason"]
    assert pending(tmp_path) == [str(vault.resolve())]

    code, answer = antigravity_stop(active=True)
    assert code == 0 and "decision" not in answer and "[[class-selekt]]" in answer["systemMessage"]
    assert pending(tmp_path) == []


def test_antigravity_stop_without_edits_answers_an_empty_object(vault):
    assert antigravity_stop() == (0, {})


def test_stop_checks_the_layout_of_the_notes_written_in_the_turn_only(vault, tmp_path):
    edit(vault, "skills/skill-select.md", "\n---\n", "\n---\n\n**An old title in bold**\n\n", )
    edit(vault, "courses/sql/classes/class-joins.md", "# Joins", "# Joins\n\n### Too deep\n\nThe sizes :\n| a | b |\n| --- | --- |")
    record(vault / "courses/sql/classes/class-joins.md")
    code, out, err = stop()
    assert code == 2 and "class-joins.md: line" in err and "a heading ### comes under a heading #" in err
    assert "skill-select.md" not in err  # written before : a warning of teach-vault check, not a failure of the turn
    assert "The sizes :\n\n| a | b |" in (vault / "courses/sql/classes/class-joins.md").read_text(encoding="utf-8")
    assert "a table needs a blank line" not in err  # put back by the hook
