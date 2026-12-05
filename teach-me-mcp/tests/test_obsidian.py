"""teach_me.obsidian : the Obsidian settings of a vault, which never overwrite the user's."""

import colorsys
import itertools
import json

import pytest
import yaml

from teach_me import obsidian
from teach_me.database import dashboards


def read(root, name):
    return json.loads((root / ".obsidian" / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("scheme", list(obsidian.SCHEMES))
@pytest.mark.parametrize("mode", ["light", "dark"])
def test_every_colour_is_readable_as_text(scheme, mode):
    """The colours of the notes, and every heading between them and the second colour, on both backgrounds."""
    colours = getattr(obsidian.SCHEMES[scheme], mode)
    for name, colour in {**colours.colors, "accent": colours.accent}.items():
        for weight in obsidian.HEADING_WEIGHTS:
            heading = obsidian.mix(colour, colours.second, weight)
            for background in (colours.background, colours.background_secondary):
                assert obsidian.contrast(heading, background) >= 4.5, f"{scheme} {mode} {name} at {weight} on {background}"


def test_the_snippet_mixes_the_headings_as_the_contrast_test_does():
    snippet = obsidian.snippet_css()
    for level, weight in enumerate(obsidian.HEADING_WEIGHTS, start=1):
        expected = "var(--tm-note)" if weight == 1 else "var(--tm-second)" if weight == 0 else f"color-mix(in srgb, var(--tm-note) {round(weight * 100)}%, var(--tm-second))"
        assert f"--tm-h{level}: {expected};" in snippet
    assert "80cqw" in snippet and ".mermaid" in snippet


def test_every_view_of_the_bases_has_a_colour_in_the_snippet():
    snippet = obsidian.snippet_css()
    for name, content in dashboards.BASES.items():
        for view in yaml.safe_load(content)["views"]:
            assert f'[src$="#{view["name"]}"]' in snippet, f"{name} : the view '{view['name']}' has no colour"


def test_the_band_has_one_colour_and_the_pictures_are_centred():
    snippet = obsidian.snippet_css()
    assert "linear-gradient(var(--tm-note), var(--tm-note))" in snippet and "var(--tm-second)) left bottom" not in snippet
    assert "no-repeat center bottom / contain" in snippet
    assert ".image-embed { display: flex; justify-content: center; margin-inline: auto; }" in snippet


def test_a_new_vault_gets_the_whole_student_profile(tmp_path):
    changes = obsidian.apply(tmp_path)
    assert read(tmp_path, "core-plugins.json")["bases"] is True
    assert read(tmp_path, "app.json")["alwaysUpdateLinks"] is True
    assert read(tmp_path, "hotkeys.json")["homepage:open-homepage"] == [{"modifiers": ["Mod", "Shift"], "key": "H"}]
    assert read(tmp_path, "bookmarks.json")["items"][0]["path"] == "Home.md"
    assert read(tmp_path, "appearance.json")["enabledCssSnippets"] == ["teach-me", "teach-me-scheme-bear"]
    assert {group["query"] for group in read(tmp_path, "graph.json")["colorGroups"]} == {f"[type:{kind}]" for kind in obsidian.TYPES}
    assert not (tmp_path / ".obsidian" / "plugins").exists()  # the settings of a community plugin wait for the plugin
    snippet = (tmp_path / ".obsidian" / "snippets" / "teach-me.css").read_text(encoding="utf-8")
    assert "data:image/png;base64," in snippet and 'url("logo.png")' not in snippet
    for name in obsidian.SCHEMES:
        assert "body.theme-dark" in (tmp_path / ".obsidian" / "snippets" / f"teach-me-scheme-{name}.css").read_text(encoding="utf-8")
    assert ".obsidian/workspace*.json" in (tmp_path / ".gitignore").read_text()
    assert ".obsidian/app.json" in changes and obsidian.is_set_up(tmp_path)
    assert obsidian.apply(tmp_path) == []  # nothing left to write


def test_the_settings_of_the_user_are_kept(tmp_path):
    folder = tmp_path / ".obsidian"
    folder.mkdir()
    (folder / "app.json").write_text(json.dumps({"alwaysUpdateLinks": False, "vimMode": True}))
    (folder / "core-plugins.json").write_text(json.dumps({"daily-notes": True}))
    (folder / "hotkeys.json").write_text(json.dumps({"editor:toggle-bold": [{"modifiers": ["Mod", "Shift"], "key": "G"}], "properties:open-local": []}))
    (folder / "appearance.json").write_text(json.dumps({"cssTheme": "Minimal", "enabledCssSnippets": ["mine", "teach-me-scheme-forest"]}))
    (folder / "graph.json").write_text(json.dumps({"colorGroups": [{"query": "tag:#idea", "color": {"a": 1, "rgb": 1}}]}))
    (folder / "bookmarks.json").write_text("{ not json")
    (tmp_path / ".gitignore").write_text("node_modules/\n")
    changes = obsidian.apply(tmp_path)
    assert read(tmp_path, "app.json")["alwaysUpdateLinks"] is False and read(tmp_path, "app.json")["vimMode"] is True
    assert read(tmp_path, "core-plugins.json")["daily-notes"] is True
    hotkeys = read(tmp_path, "hotkeys.json")
    assert "graph:open-local" not in hotkeys  # Mod+Shift+G is the user's
    assert hotkeys["properties:open-local"] == []  # removed by the user on purpose
    assert hotkeys["homepage:open-homepage"]
    appearance = read(tmp_path, "appearance.json")
    assert appearance["cssTheme"] == "Minimal" and appearance["enabledCssSnippets"] == ["mine", "teach-me-scheme-forest", "teach-me"]
    assert read(tmp_path, "graph.json")["colorGroups"][0]["query"] == "tag:#idea"
    assert ".obsidian/bookmarks.json : left as is, it isn't valid JSON" in changes
    assert (tmp_path / ".gitignore").read_text().startswith("node_modules/\n")


def test_set_scheme_replaces_the_scheme_and_the_graph_colours(tmp_path):
    obsidian.apply(tmp_path)
    obsidian.set_scheme(tmp_path, "ocean")
    assert read(tmp_path, "appearance.json")["enabledCssSnippets"] == ["teach-me", "teach-me-scheme-ocean"]
    assert obsidian.current_scheme(tmp_path) == "ocean"
    groups = read(tmp_path, "graph.json")["colorGroups"]
    assert len(groups) == len(obsidian.TYPES)
    red, green, blue = obsidian.rgb(obsidian.SCHEMES["ocean"].light.colors["lesson"])
    assert {"query": "[type:class]", "color": {"a": 1, "rgb": (red << 16) + (green << 8) + blue}} in groups
    with pytest.raises(ValueError, match="Unknown scheme"):
        obsidian.set_scheme(tmp_path, "pink")


def install(root, *plugins):
    """What `obsidian plugin:install` leaves : the plugin's folder with its manifest (and an earlier data.json set aside)."""
    for plugin in plugins:
        folder = root / ".obsidian" / "plugins" / plugin
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "manifest.json").write_text("{}")


def add_remote(root):
    (root / ".git").mkdir(exist_ok=True)
    (root / ".git" / "config").write_text('[core]\n\tbare = false\n[remote "origin"]\n\turl = git@github.com:me/vault.git\n')


def test_the_settings_of_a_community_plugin_are_written_once_it_is_installed(tmp_path):
    obsidian.apply(tmp_path)
    install(tmp_path, "obsidian-git", "homepage")
    assert obsidian.apply(tmp_path) == [".obsidian/plugins/obsidian-git/data.json", ".obsidian/plugins/homepage/data.json"]
    assert read(tmp_path, "plugins/obsidian-git/data.json")["autoSaveInterval"] == 5
    assert read(tmp_path, "plugins/homepage/data.json")["homepages"]["Main Homepage"]["value"] == "Home.md"


def test_without_a_remote_git_only_commits(tmp_path):
    install(tmp_path, "obsidian-git")
    obsidian.apply(tmp_path)
    git = read(tmp_path, "plugins/obsidian-git/data.json")
    assert git["disablePush"] is True and git["pullBeforePush"] is False and git["autoPullInterval"] == 0 and git["autoPullOnBoot"] is False
    assert git["autoSaveInterval"] == 5 and git["autoBackupAfterFileChange"] is True


def test_git_pulls_and_pushes_once_the_vault_has_a_remote_and_back(tmp_path):
    install(tmp_path, "obsidian-git")
    obsidian.apply(tmp_path)
    add_remote(tmp_path)
    assert obsidian.apply(tmp_path) == [".obsidian/plugins/obsidian-git/data.json"]
    git = read(tmp_path, "plugins/obsidian-git/data.json")
    assert git["disablePush"] is False and git["pullBeforePush"] is True and git["autoPullInterval"] == 3 and git["autoPullOnBoot"] is True
    (tmp_path / ".git" / "config").write_text("[core]\n")
    obsidian.apply(tmp_path)
    assert read(tmp_path, "plugins/obsidian-git/data.json")["disablePush"] is True


def test_the_git_settings_of_the_user_are_kept(tmp_path):
    install(tmp_path, "obsidian-git")
    (tmp_path / ".obsidian" / "plugins" / "obsidian-git" / "data.json").write_text(json.dumps({"autoPullInterval": 10, "commitMessage": "mine"}))
    add_remote(tmp_path)
    obsidian.apply(tmp_path)
    git = read(tmp_path, "plugins/obsidian-git/data.json")
    assert git["autoPullInterval"] == 10 and git["commitMessage"] == "mine" and git["disablePush"] is False


def _hls(color):
    return colorsys.rgb_to_hls(*(value / 255 for value in obsidian.rgb(color)))


@pytest.mark.parametrize("name", list(obsidian.SCHEMES))
def test_the_light_colours_are_vivid_and_far_apart(name):
    colours = obsidian.SCHEMES[name].light.colors
    for slot, colour in colours.items():
        assert _hls(colour)[2] >= 0.4, f"{name} {slot} : too grey on a light background"
    hues = {slot: _hls(colour)[0] * 360 for slot, colour in colours.items()}
    for first, second in itertools.combinations(hues, 2):
        gap = abs(hues[first] - hues[second])
        assert min(gap, 360 - gap) >= 25, f"{name} : {first} and {second} look alike"


def test_links_take_the_colour_of_the_note_they_lead_to():
    snippet = obsidian.snippet_css()
    for kind, slot in obsidian.TYPES.items():
        if slot and kind not in ("home", "course"):
            assert f'[data-href^="{kind}-"], [data-href*="/{kind}-"]' in snippet and f"--tm-link: var(--tm-{slot})" in snippet, kind


def test_a_new_vault_gets_a_coloured_local_graph_in_its_sidebar(tmp_path):
    obsidian.apply(tmp_path)
    layout = read(tmp_path, "workspace.json")
    graph = layout["right"]["children"][0]["children"][0]["state"]
    assert graph["type"] == "localgraph" and graph["state"]["options"]["colorGroups"] == obsidian.graph_groups(obsidian.SCHEMES["bear"])
    assert layout["main"]["children"][0]["children"][0]["state"]["state"]["file"] == "Home.md"
    (tmp_path / ".obsidian" / "workspace.json").write_text('{"main": {}}', encoding="utf-8")
    assert ".obsidian/workspace.json" not in obsidian.apply(tmp_path, scheme="ocean")  # Obsidian's own, once it ran


def test_the_former_local_graph_hotkey_gives_way_to_the_sidebar(tmp_path):
    (tmp_path / ".obsidian").mkdir()
    (tmp_path / ".obsidian" / "hotkeys.json").write_text(json.dumps(obsidian.FORMER_HOTKEYS), encoding="utf-8")
    obsidian.apply(tmp_path)
    hotkeys = read(tmp_path, "hotkeys.json")
    assert "graph:open-local" not in hotkeys and hotkeys["app:toggle-right-sidebar"] == [{"modifiers": ["Mod", "Shift"], "key": "G"}]
    mine = {"graph:open-local": [{"modifiers": ["Alt"], "key": "G"}]}
    (tmp_path / ".obsidian" / "hotkeys.json").write_text(json.dumps(mine), encoding="utf-8")
    obsidian.apply(tmp_path)
    assert read(tmp_path, "hotkeys.json")["graph:open-local"] == mine["graph:open-local"]


def test_the_setup_reference_holds_the_script_of_the_local_graph():
    from pathlib import Path

    setup = (Path(__file__).resolve().parents[2] / "skills" / "shared" / "setup.md").read_text(encoding="utf-8")
    assert f'eval code="{obsidian.LOCAL_GRAPH_SCRIPT}"' in setup and '"' not in obsidian.LOCAL_GRAPH_SCRIPT


def test_a_new_vault_gets_the_shortcuts_to_navigate_and_edit(tmp_path):
    obsidian.apply(tmp_path)
    hotkeys = read(tmp_path, "hotkeys.json")
    assert hotkeys["editor:toggle-source"] == [{"modifiers": ["Mod"], "key": "/"}] and hotkeys["editor:toggle-comments"] == []
    assert hotkeys["editor:swap-line-up"] == [{"modifiers": ["Alt"], "key": "ArrowUp"}]
    assert hotkeys["workspace:split-vertical"] == [{"modifiers": ["Mod"], "key": "\\"}]
    assert hotkeys["editor:focus-left"] == [{"modifiers": ["Mod"], "key": "1"}] and hotkeys["workspace:goto-tab-1"] == []
    assert hotkeys["editor:focus-right"] == [{"modifiers": ["Mod"], "key": "2"}] and hotkeys["workspace:goto-tab-2"] == []
    assert "editor:delete-paragraph" not in hotkeys and "editor:toggle-checklist-status" not in hotkeys  # Mod+D, Mod+L : Obsidian's, without the plugin
    assert not any(command.startswith("obsidian-editor-shortcuts:") for command in hotkeys)


def test_the_code_editor_shortcuts_get_their_keys_once_the_plugin_is_installed(tmp_path):
    obsidian.apply(tmp_path)  # a vault set up by an earlier version : the plugin comes later
    install(tmp_path, obsidian.EDITOR_SHORTCUTS_PLUGIN)
    assert obsidian.apply(tmp_path) == [".obsidian/hotkeys.json"]
    hotkeys = read(tmp_path, "hotkeys.json")
    assert hotkeys["obsidian-editor-shortcuts:goToPrevHeading"] == [{"modifiers": ["Mod", "Shift"], "key": "ArrowUp"}]
    assert hotkeys["obsidian-editor-shortcuts:goToNextHeading"] == [{"modifiers": ["Mod", "Shift"], "key": "ArrowDown"}]
    assert hotkeys["editor:delete-paragraph"] == [] and hotkeys["editor:toggle-checklist-status"] == []  # Mod+D, Mod+L : the plugin's
    assert hotkeys["obsidian-editor-shortcuts:insertLineBelow"] == []  # Mod+Enter : Obsidian's link in a new tab
    assert obsidian.apply(tmp_path) == []


def test_the_shortcuts_of_the_user_are_kept(tmp_path):
    (tmp_path / ".obsidian").mkdir()
    mine = {
        "editor:toggle-bold": [{"modifiers": ["Mod"], "key": "1"}],  # Mod+1 is taken : no focus-left, goto-tab-1 keeps it
        "editor:toggle-source": [{"modifiers": ["Alt"], "key": "S"}],  # their own key : toggle-comments keeps Mod+/
        "obsidian-editor-shortcuts:selectLine": [{"modifiers": ["Alt"], "key": "L"}],  # Mod+L stays Obsidian's
        "editor:delete-paragraph": [{"modifiers": ["Mod"], "key": "D"}],  # chosen by the user
    }
    (tmp_path / ".obsidian" / "hotkeys.json").write_text(json.dumps(mine), encoding="utf-8")
    install(tmp_path, obsidian.EDITOR_SHORTCUTS_PLUGIN)
    obsidian.apply(tmp_path)
    hotkeys = read(tmp_path, "hotkeys.json")
    assert {command: hotkeys[command] for command in mine} == mine
    assert "editor:focus-left" not in hotkeys and "workspace:goto-tab-1" not in hotkeys
    assert "editor:toggle-comments" not in hotkeys and "editor:toggle-checklist-status" not in hotkeys
    assert hotkeys["editor:focus-right"] and hotkeys["workspace:goto-tab-2"] == []


def test_the_teacher_gets_the_same_shortcuts(tmp_path):
    install(tmp_path, obsidian.EDITOR_SHORTCUTS_PLUGIN)
    obsidian.apply(tmp_path, "teacher")
    hotkeys = read(tmp_path, "hotkeys.json")
    assert hotkeys["slides:start"] and hotkeys["editor:toggle-source"] and hotkeys["obsidian-editor-shortcuts:goToNextHeading"]
