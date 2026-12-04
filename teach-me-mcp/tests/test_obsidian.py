"""teach_me.obsidian : the Obsidian settings of a vault, which never overwrite the user's."""

import json

import pytest

from teach_me import obsidian


def read(root, name):
    return json.loads((root / ".obsidian" / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("scheme", list(obsidian.SCHEMES))
@pytest.mark.parametrize("mode", ["light", "dark"])
def test_every_colour_is_readable_as_text(scheme, mode):
    colours = getattr(obsidian.SCHEMES[scheme], mode)
    for name, colour in {**colours.colors, "accent": colours.accent}.items():
        for background in (colours.background, colours.background_secondary):
            assert obsidian.contrast(colour, background) >= 4.5, f"{scheme} {mode} {name} on {background}"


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


def test_the_settings_of_a_community_plugin_are_written_once_it_is_installed(tmp_path):
    obsidian.apply(tmp_path)
    for plugin in ("obsidian-git", "homepage"):
        folder = tmp_path / ".obsidian" / "plugins" / plugin
        folder.mkdir(parents=True)
        (folder / "manifest.json").write_text("{}")  # what `obsidian plugin:install` writes ; it sets an earlier data.json aside
    (tmp_path / ".obsidian" / "plugins" / "obsidian-git" / "data.json").write_text(json.dumps({"autoPullInterval": 0}))
    assert obsidian.apply(tmp_path) == [".obsidian/plugins/obsidian-git/data.json", ".obsidian/plugins/homepage/data.json"]
    git = read(tmp_path, "plugins/obsidian-git/data.json")
    assert git["autoPullInterval"] == 0 and git["autoPullOnBoot"] is True  # the user's choice is kept
    assert read(tmp_path, "plugins/homepage/data.json")["homepages"]["Main Homepage"]["value"] == "Home.md"
