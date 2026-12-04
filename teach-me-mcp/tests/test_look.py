"""The Obsidian settings of a teach-me vault : written into a new vault, offered once for an existing one."""

import json
import shutil

import pytest

from teach_me.database import migrations, vault as vault_io
from teach_me.errors import ToolError
from teach_me.tools import create_user, migrate_vault, save_class, setup_obsidian, start_session


def test_a_new_vault_has_the_settings_and_its_notes_the_cssclasses(course, vault):
    assert (vault / ".obsidian" / "snippets" / "teach-me.css").is_file()
    session = start_session("terminal")
    assert session["obsidian"] == {"set_up": True, "scheme": "bear", "declined": False}
    assert "setup_obsidian" not in session["next_step"]
    assert vault_io.read(vault / "users" / "user-alice.md").metadata["cssclasses"] == ["teach-me", "teach-me-user"]
    assert vault_io.read(vault / "Home.md").metadata["cssclasses"] == ["teach-me", "teach-me-home"]
    saved = save_class(course, "Kernels", "Kernels and feature maps", "A kernel slides over the image.", planned="convolution")
    assert vault_io.read(vault / saved["path"]).metadata["cssclasses"] == ["teach-me", "teach-me-class"]


def test_the_cssclasses_removed_by_the_student_come_back(course, vault):
    path = vault / "users" / "user-alice.md"
    document = vault_io.read(path)
    document.metadata["cssclasses"] = ["wide"]
    vault_io.write(document)
    assert vault_io.read(path).metadata["cssclasses"] == ["wide", "teach-me", "teach-me-user"]


def test_an_existing_vault_is_offered_the_settings_once(course, vault):
    shutil.rmtree(vault / ".obsidian")
    session = start_session("terminal")
    assert session["obsidian"]["set_up"] is False and "setup_obsidian" in session["next_step"]
    declined = setup_obsidian(decline=True)
    assert declined["changes"] == [] and not (vault / ".obsidian").exists()
    assert "setup_obsidian" not in start_session("terminal")["next_step"]
    accepted = setup_obsidian(scheme="forest")
    assert ".obsidian/app.json" in accepted["changes"] and accepted["scheme"] == "forest"
    assert start_session("terminal")["obsidian"] == {"set_up": True, "scheme": "forest", "declined": False}


def test_setup_obsidian_changes_the_colours(course, vault):
    result = setup_obsidian(scheme="plum")
    assert result["changes"] == [".obsidian/appearance.json", ".obsidian/graph.json"] and result["scheme"] == "plum"
    assert set(result["schemes"]) == {"bear", "forest", "ocean", "plum"}
    appearance = json.loads((vault / ".obsidian" / "appearance.json").read_text())
    assert appearance["enabledCssSnippets"] == ["teach-me", "teach-me-scheme-plum"]
    assert setup_obsidian(scheme="plum")["changes"] == []
    with pytest.raises(ToolError, match="Unknown scheme"):
        setup_obsidian(scheme="pink")


def test_migration_7_gives_the_notes_their_cssclasses(course, vault):
    path = vault / "skills" / "skill-convolution.md"
    text = path.read_text(encoding="utf-8")
    assert "cssclasses:\n- teach-me\n- teach-me-skill\n" in text
    vault_io.write_text(path, path.read_text(encoding="utf-8").replace("cssclasses:\n- teach-me\n- teach-me-skill\n", ""))
    (vault / "skills" / "my-own-note.md").write_text("---\ntopic: mine\n---\n\nMine", encoding="utf-8")
    (vault / ".teach-me").mkdir(exist_ok=True)
    (vault / ".teach-me" / "version").write_text(f"{migrations.current_version() - 1}\n")
    result = migrate_vault()
    assert "skills/skill-convolution.md : cssclasses" in result["changes"]
    assert vault_io.read(path).metadata["cssclasses"] == ["teach-me", "teach-me-skill"]
    assert (vault / "skills" / "my-own-note.md").read_text(encoding="utf-8") == "---\ntopic: mine\n---\n\nMine"
