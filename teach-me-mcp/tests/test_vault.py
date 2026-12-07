import os
import time
from pathlib import Path

import pytest

from teach_me.database import vault
from teach_me.database import vault as vault_module  # the `vault` fixture shadows the module in the tests below
from teach_me.database.vault import Document
from teach_me.errors import ToolError
from teach_me.tools import repair_note


def vault_module_write(path: Path, metadata: dict) -> None:
    vault_module.write(Document(path, metadata))


@pytest.fixture
def no_setting(tmp_path, monkeypatch):
    """No folder given to the plugin : neither of the variables, and an empty config folder."""
    monkeypatch.delenv(vault.VAULT_ENV, raising=False)
    monkeypatch.delenv(vault.ROOT_ENV, raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    (tmp_path / "config" / "teach-me").mkdir(parents=True)
    return tmp_path


def test_missing_vaults_folder(no_setting):
    with pytest.raises(ToolError, match=vault.ROOT_ENV) as error:
        vault.vault_path()
    assert str(no_setting / "config" / "teach-me" / "config.json") in str(error.value)
    assert '{"vaults": "<folder>"}' in str(error.value)
    assert vault.vaults_root() is None and vault.teacher_vaults() == []


def test_the_teach_me_vault_is_a_folder_of_the_vaults(no_setting, monkeypatch):
    monkeypatch.setenv(vault.ROOT_ENV, str(no_setting / "vaults"))
    assert vault.vault_path() == (no_setting / "vaults" / "teach-me").resolve()
    assert (no_setting / "vaults" / "teach-me" / ".obsidian").is_dir()  # created, as an Obsidian vault
    assert not (no_setting / "vaults" / "teach-them").exists()  # the teacher's side is only made by teach-them


@pytest.mark.parametrize("value", [None, "", "${user_config.vaults_path}", "${TEACHME_VAULTS}"])
def test_vaults_folder_from_the_config_file(no_setting, monkeypatch, value):
    if value is not None:
        monkeypatch.setenv(vault.ROOT_ENV, value)
    vault.config_file().write_text('{"vaults": "%s"}' % (no_setting / "my-vaults").as_posix())
    assert vault.vaults_root() == (no_setting / "my-vaults").resolve()
    assert vault.vault_path() == (no_setting / "my-vaults" / "teach-me").resolve()


def test_the_environment_wins_over_the_config_file(no_setting, monkeypatch):
    monkeypatch.setenv(vault.ROOT_ENV, str(no_setting / "env-vaults"))
    vault.config_file().write_text('{"vaults": "%s"}' % (no_setting / "file-vaults").as_posix())
    assert vault.vault_path() == (no_setting / "env-vaults" / "teach-me").resolve()


def test_a_vault_used_on_its_own(no_setting, monkeypatch):
    """A cloud session : the repository is the vault, given by TEACH_ME_VAULT, whatever else is set."""
    monkeypatch.setenv(vault.VAULT_ENV, str(no_setting / "alone"))
    monkeypatch.setenv(vault.ROOT_ENV, str(no_setting / "vaults"))
    assert vault.vault_path() == (no_setting / "alone").resolve()


@pytest.mark.parametrize("value", [None, "${user_config.vault_path}"])
def test_the_vault_of_an_older_config_file_still_works(no_setting, monkeypatch, value):
    if value is not None:
        monkeypatch.setenv(vault.VAULT_ENV, value)
    vault.config_file().write_text('{"vault": "%s"}' % (no_setting / "my-vault").as_posix())
    assert vault.vault_path() == (no_setting / "my-vault").resolve()
    vault.config_file().write_text('{"vault": "%s", "vaults": "%s"}' % ((no_setting / "my-vault").as_posix(), (no_setting / "all").as_posix()))
    assert vault.vault_path() == (no_setting / "all" / "teach-me").resolve()  # the folder of the vaults wins


def test_a_teach_me_vault_is_refused_as_the_folder_of_the_vaults(no_setting, monkeypatch):
    """Someone who gives the folder they gave before the vaults had a common folder : no second, empty vault inside their vault."""
    (no_setting / "old" / "users").mkdir(parents=True)
    monkeypatch.setenv(vault.ROOT_ENV, str(no_setting / "old"))
    with pytest.raises(ToolError, match="is a teach-me vault itself"):
        vault.vault_path()
    assert not (no_setting / "old" / "teach-me").exists()


def test_unreadable_config_file_counts_as_missing(no_setting):
    vault.config_file().write_text("not json")
    with pytest.raises(ToolError, match="Ask the user"):
        vault.vault_path()


def test_relative_vault_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(vault.VAULT_ENV, ".")
    assert vault.vault_path() == tmp_path.resolve()
    monkeypatch.delenv(vault.VAULT_ENV)
    monkeypatch.setenv(vault.ROOT_ENV, ".")
    assert vault.vault_path() == tmp_path.resolve() / "teach-me"


def test_slugify():
    assert vault.slugify("Réseaux de neurones convolutifs !") == "reseaux-de-neurones-convolutifs"
    assert vault.slugify("???") == "untitled"
    assert len(vault.slugify("word " * 50)) <= vault.MAX_SLUG_LENGTH


def test_unique_slug():
    taken = {"alice", "alice-2"}
    assert vault.unique_slug("alice", taken.__contains__) == "alice-3"
    assert vault.unique_slug("bob", taken.__contains__) == "bob"


def test_links(tmp_path: Path):
    note = tmp_path / "user-alice.md"
    with pytest.raises(vault.LinkError):
        vault.link(note)
    note.write_text("", encoding="utf-8")
    assert vault.link(note) == "[[user-alice]]"
    assert vault.unlink("[[alice|Alice]]") == "alice"
    assert vault.unlink("[[course#2026-10-20 10:30]]") == "course"
    assert vault.unlink("alice") == "alice"


def test_parse_time():
    assert vault.parse_time("2026-10-20T10:30").hour == 10
    assert vault.parse_time("2026-10-20 10:30").minute == 30
    assert vault.parse_time("yesterday") is None
    assert vault.parse_time(None) is None


def test_write_and_read_round_trip(tmp_path: Path):
    path = tmp_path / "notes" / "note.md"
    vault.write(Document(path, {"title": "Été", "user": "[[alice]]", "tags": ["a", "b"]}, "# Body\n\nText"))
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\nid: note\ntitle: Été\n")  # a new note gets its id first, keys keep their order, unicode isn't escaped
    document = vault.read(path)
    assert document.metadata == {"id": "note", "title": "Été", "user": "[[alice]]", "tags": ["a", "b"]}
    assert document.body == "# Body\n\nText"
    assert document.slug == "note"


def test_read_file_without_frontmatter(tmp_path: Path):
    path = tmp_path / "plain.md"
    path.write_text("Just text\n", encoding="utf-8")
    assert vault.read(path).metadata == {}
    assert vault.read(path).body == "Just text"


def test_write_refuses_a_file_changed_since_it_was_read(vault):
    path = vault / "note.md"
    vault_module_write(path, {"a": 1})
    document = vault_module.read(path)
    os.utime(path, ns=(document.mtime_ns + 10_000_000, document.mtime_ns + 10_000_000))  # edited in Obsidian
    document.metadata["a"] = 2
    with pytest.raises(vault_module.ConflictError, match="changed outside this tool call"):
        vault_module.write(document)
    fresh = vault_module.read(path)
    fresh.metadata["a"] = 2
    vault_module.write(fresh)
    vault_module.write(fresh)  # the same document can be written twice
    assert vault_module.read(path).metadata == {"id": "note", "a": 2}


def test_serialized_runs_again_when_nothing_was_written(vault):
    path = vault / "note.md"
    vault_module_write(path, {"count": 0})
    calls = []

    def tool():
        document = vault_module.read(path)
        if not calls:  # someone else edits the note between the read and the write of the first call
            os.utime(path, ns=(document.mtime_ns + 10_000_000, document.mtime_ns + 10_000_000))
        calls.append(1)
        document.metadata["count"] += 1
        vault_module.write(document)
        return document.metadata["count"]

    assert vault_module.serialized(tool)() == 1 and len(calls) == 2
    assert not (vault / ".teach-me" / "lock").exists()  # released


def test_serialized_doesnt_run_again_after_a_write(vault):
    first, second = vault / "first.md", vault / "second.md"
    vault_module_write(second, {})

    def tool():
        document = vault_module.read(second)
        vault_module_write(first, {})
        os.utime(second, ns=(document.mtime_ns + 10_000_000, document.mtime_ns + 10_000_000))
        vault_module.write(document)

    with pytest.raises(ToolError, match="already written : first.md"):
        vault_module.serialized(tool)()


def test_lock_waits_then_gives_up(vault, monkeypatch):
    monkeypatch.setattr(vault_module, "LOCK_TIMEOUT", 0.2)
    with vault_module.locked():
        with pytest.raises(ToolError, match="vault is busy"):
            with vault_module.locked():
                pass
    with vault_module.locked():  # released
        pass


def test_stale_lock_is_removed(vault):
    lock = vault / ".teach-me" / "lock"
    lock.parent.mkdir()
    lock.write_text("1234\n")
    old = time.time() - vault_module.STALE_LOCK - 1
    os.utime(lock, (old, old))
    with vault_module.locked():
        assert lock.read_text() != "1234\n"


def test_broken_frontmatter_is_repaired(vault):
    path = vault / "users" / "user-alice.md"
    path.parent.mkdir()
    path.write_text("---\nname: Alice\npreferences: {language: french\n---\n\nLikes photography\n", encoding="utf-8")
    with pytest.raises(ToolError, match=r"(?s)not valid YAML.*repair_note\(path=\"users/user-alice.md\".*preferences: \{language: french"):
        vault_module.read(path)
    with pytest.raises(ToolError, match="isn't valid YAML either"):
        repair_note("users/user-alice.md", "name: [Alice")
    assert repair_note("users/user-alice.md", "name: Alice\npreferences: {language: french}") == {"path": "users/user-alice.md", "keys": ["name", "preferences"]}
    document = vault_module.read(path)
    assert document.metadata == {"name": "Alice", "preferences": {"language": "french"}} and document.body == "Likes photography"
    with pytest.raises(ToolError, match="nothing to repair"):
        repair_note("users/user-alice.md", "name: Bob")
    with pytest.raises(ToolError, match="no note at '../outside.md'"):
        repair_note("../outside.md", "a: 1")


def test_files_are_written_atomically(vault):
    path = vault / ".teach-me" / "exams" / "quiz.json"
    vault_module.write_json(path, {"questions": []})
    vault_module.write_text(vault / "bases" / "course.base", "views: []\n")
    assert vault_module.read_json(path) == {"questions": []}
    assert (vault / "bases" / "course.base").read_text(encoding="utf-8") == "views: []\n"
    assert not list(vault.rglob("*.tmp"))
    assert vault_module.read_json(vault / "missing.json", {}) == {}


def test_a_broken_json_file_names_its_path_and_how_to_restore_it(vault):
    path = vault / ".teach-me" / "exams" / "quiz.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"questions": [', encoding="utf-8")
    with pytest.raises(ToolError, match=r"\.teach-me/exams/quiz\.json.*git"):
        vault_module.read_json(path)


CONFLICT = "<<<<<<< HEAD\nstatus: done\n=======\nstatus: planned\n>>>>>>> origin/main\n"


def test_merge_conflict_markers_are_reported(vault):
    note = vault / "note.md"
    note.write_text(f"---\ntitle: Note\n---\n\n{CONFLICT}", encoding="utf-8")
    with pytest.raises(ToolError, match=r"note\.md.*merge conflict.*git reset --hard @\{u\}"):
        vault_module.read(note)
    data = vault / "data.json"
    data.write_text(CONFLICT, encoding="utf-8")
    with pytest.raises(ToolError, match="merge conflict"):
        vault_module.read_json(data)


def test_a_line_of_equal_signs_alone_is_not_a_conflict(vault):
    note = vault / "note.md"
    note.write_text("---\ntitle: Note\n---\n\nTitle\n=======\n", encoding="utf-8")
    assert vault_module.read(note).metadata == {"title": "Note"}


def test_a_new_vault_is_an_obsidian_vault(tmp_path, monkeypatch):
    monkeypatch.setenv(vault.VAULT_ENV, str(tmp_path / "new"))
    assert (vault.vault_path() / ".obsidian").is_dir()
    (tmp_path / "empty").mkdir()
    monkeypatch.setenv(vault.VAULT_ENV, str(tmp_path / "empty"))
    assert (vault.vault_path() / ".obsidian").is_dir()


def test_a_folder_with_files_gets_no_obsidian_folder(tmp_path, monkeypatch):
    (tmp_path / "notes.md").write_text("Mine")
    monkeypatch.setenv(vault.VAULT_ENV, str(tmp_path))
    assert vault.vault_path() == tmp_path.resolve()
    assert not (tmp_path / ".obsidian").exists()
