"""The Obsidian settings of a vault : what makes a teach-me or a teach-them vault a comfortable place to study.

Obsidian keeps the settings of a vault in its `.obsidian/` folder, as JSON files it reads when it opens the vault.
This module writes them, for two profiles :

- `student` : a `teach-me` vault, and the student version of a `teach-them` course (`teach-vault export`) ;
- `teacher` : a `teach-them` vault, with the core plugins to present a class and write templates.

It never overwrites a setting of the user : it only adds the keys, bookmarks, hotkeys and snippets that are missing.
Its own files (the CSS snippets, the colour groups of the graph) are its own, and written again when they changed.

The look comes from two CSS snippets : `teach-me.css` (the layout, the same for every vault) and one
`teach-me-scheme-<name>.css` (the colours, in a light and a dark version). Every note written by the plugin has
`cssclasses: [teach-me, teach-me-<type>]`, which the snippet styles.
"""

from __future__ import annotations

import base64
import colorsys
import json
import shutil
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

FOLDER = ".obsidian"
SNIPPET = "teach-me"
SCHEME_PREFIX = "teach-me-scheme-"
PROFILES = ("student", "teacher")
HERE = Path(__file__).resolve().parent

SLOTS = ("lesson", "practice", "exam", "work", "skill", "resource")
"""The colours of a scheme, one per family of notes."""
TYPES = {
    "class": "lesson",
    "activity": "practice",
    "autonomy": "practice",
    "quiz": "exam",
    "presentation": "exam",
    "deliverable": "work",
    "project": "work",
    "skill": "skill",
    "resource": "resource",
    "helper": "resource",
    "course": None,
    "home": None,
    "user": None,
    "teacher": None,
    "instructions": None,
}
"""The types of the notes of both skills, and the colour of each (None : the accent colour)."""


@dataclass(frozen=True)
class Mode:
    """The colours of a scheme in the light or the dark theme of Obsidian."""

    accent: str
    background: str
    background_secondary: str
    colors: dict[str, str]
    """One colour per slot of SLOTS."""
    second: str
    """The second colour of the scheme, far from the first in hue : the subsections (h3 to h6), the hints, and the sections of the pages that mostly link to other notes (Home, the courses, the projects)."""


@dataclass(frozen=True)
class Scheme:
    name: str
    description: str
    light: Mode
    dark: Mode


SCHEMES: dict[str, Scheme] = {
    scheme.name: scheme
    for scheme in (
        Scheme(
            "bear",
            "the caramel and cream of the teach-me bear, with the slate blue of its laptop, on a warm paper : soft on the eyes for long reading",
            Mode("#a3552b", "#fdfaf6", "#f5ede4", {"lesson": "#9d5525", "practice": "#ac398a", "exam": "#c03043", "work": "#2d7637", "skill": "#814ebc", "resource": "#23718b"}, "#465378"),
            Mode("#d9935f", "#1f1917", "#181311", {"lesson": "#e0a070", "practice": "#e39acb", "exam": "#ec8a85", "work": "#a8b88a", "skill": "#b9a0d6", "resource": "#8bbdc8"}, "#a9b6dc"),
        ),
        Scheme(
            "forest",
            "greens and ochre, calm and natural",
            Mode("#2f6b4f", "#f8fbf7", "#edf3eb", {"lesson": "#28774c", "practice": "#706c10", "exam": "#ad4d25", "work": "#3d6ab8", "skill": "#9c46a4", "resource": "#1e7376"}, "#86561a"),
            Mode("#7cc29d", "#161c19", "#111613", {"lesson": "#7cc29d", "practice": "#cfcf6a", "exam": "#e39a74", "work": "#9bb6cc", "skill": "#c79ccb", "resource": "#7cc6c9"}, "#e0b36a"),
        ),
        Scheme(
            "ocean",
            "blues and coral, the classic colours of a notebook, warmed up",
            Mode("#2b5c9e", "#f7f9fc", "#ecf1f8", {"lesson": "#2c69ba", "practice": "#197676", "exam": "#be3b2d", "work": "#935f10", "skill": "#7d53c6", "resource": "#32762d"}, "#a3442e"),
            Mode("#7fb0ec", "#141922", "#10141b", {"lesson": "#7fb0ec", "practice": "#6fcaca", "exam": "#ec8c80", "work": "#e0b36a", "skill": "#b59ce6", "resource": "#93c98f"}, "#f0a08a"),
        ),
        Scheme(
            "plum",
            "plum and teal, vivid without being loud",
            Mode("#7b3f86", "#fbf8fc", "#f3ecf5", {"lesson": "#9e42ae", "practice": "#9c5716", "exam": "#c03059", "work": "#21736d", "skill": "#3d64c7", "resource": "#5a6f20"}, "#22696a"),
            Mode("#cf9ad8", "#1c1620", "#16111a", {"lesson": "#cf9ad8", "practice": "#e3a56a", "exam": "#ee8aa6", "work": "#7ecdc6", "skill": "#9db1ee", "resource": "#b9cb80"}, "#7fcdc9"),
        ),
    )
}
DEFAULT_SCHEME = "bear"


# --------------------------------------------------------------------------- #
# Colours
# --------------------------------------------------------------------------- #


def rgb(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def mix(first: str, second: str, weight: float) -> str:
    """`weight` of `first` and the rest of `second`, mixed in sRGB like CSS's color-mix(in srgb, ...)."""
    return "#" + "".join(f"{round(a * weight + b * (1 - weight)):02x}" for a, b in zip(rgb(first), rgb(second)))


HEADING_WEIGHTS = (1.0, 1.0, 0.0, 0.0, 0.0, 0.0)
"""The share of the note's colour in the headings h1 to h6, the rest being the second colour of the scheme : the title and the
sections (h1, h2) in the colour of the note, the subsections and below (h3 to h6) in the second colour. Two distinct colours
rather than a mix : halfway between two far hues, a mix turns grey."""


def contrast(foreground: str, background: str) -> float:
    """The WCAG contrast ratio of two colours, from 1 to 21 : 4.5 is enough for text."""

    def luminance(color: str) -> float:
        channels = [value / 255 for value in rgb(color)]
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _mode_css(selector: str, mode: Mode) -> str:
    red, green, blue = (value / 255 for value in rgb(mode.accent))
    hue, lightness, saturation = colorsys.rgb_to_hls(red, green, blue)
    lines = [
        f"--accent-h: {round(hue * 360)};",
        f"--accent-s: {round(saturation * 100)}%;",
        f"--accent-l: {round(lightness * 100)}%;",
        f"--background-primary: {mode.background};",
        f"--background-secondary: {mode.background_secondary};",
    ]
    lines.append(f"--tm-second: {mode.second};")
    for slot in SLOTS:
        lines.append(f"--tm-{slot}: {mode.colors[slot]};")
        lines.append(f"--tm-{slot}-rgb: {', '.join(str(value) for value in rgb(mode.colors[slot]))};")
    return f"{selector} {{\n" + "".join(f"  {line}\n" for line in lines) + "}\n"


def scheme_css(scheme: Scheme) -> str:
    return (
        f"/* teach-me scheme '{scheme.name}' : {scheme.description}.\n"
        "   Enable one scheme at a time, in Settings → Appearance → CSS snippets, or ask the agent to change it.\n"
        "   Written by the teach-me plugin : your changes are lost when it writes it again. */\n\n"
        + _mode_css("body.theme-light", scheme.light)
        + "\n"
        + _mode_css("body.theme-dark", scheme.dark)
    )


def snippet_css() -> str:
    logo = base64.b64encode((HERE / "logo.png").read_bytes()).decode("ascii")
    return (HERE / "teach-me.css").read_text(encoding="utf-8").replace('url("logo.png")', f'url("data:image/png;base64,{logo}")')


def graph_groups(scheme: Scheme) -> list[dict]:
    """The colour groups of the graph view : one per type of note, in the light colours of the scheme."""
    groups = []
    for kind, slot in TYPES.items():
        color = scheme.light.colors[slot] if slot else scheme.light.accent
        red, green, blue = rgb(color)
        groups.append({"query": f"[type:{kind}]", "color": {"a": 1, "rgb": (red << 16) + (green << 8) + blue}})
    return groups


def _is_ours(group: dict) -> bool:
    return str(group.get("query", "")).startswith("[type:") and str(group.get("query", "")).removeprefix("[type:").rstrip("]") in TYPES


# --------------------------------------------------------------------------- #
# Profiles
# --------------------------------------------------------------------------- #

CORE_PLUGINS = {
    "file-explorer": True,
    "global-search": True,
    "switcher": True,
    "graph": True,
    "backlink": True,
    "outgoing-link": True,
    "canvas": True,
    "properties": True,
    "page-preview": True,
    "bookmarks": True,
    "outline": True,
    "word-count": True,
    "command-palette": True,
    "editor-status": True,
    "file-recovery": True,
    "bases": True,
    "daily-notes": False,
    "slides": False,
    "templates": False,
}
TEACHER_CORE_PLUGINS = {**CORE_PLUGINS, "slides": True, "templates": True}

APP = {
    "alwaysUpdateLinks": True,
    "attachmentFolderPath": "attachments",
    "newLinkFormat": "shortest",
    "readableLineLength": True,
    "propertiesInDocument": "visible",
    "showInlineTitle": True,
    "userIgnoreFilters": ["bases/", "_drafts/"],
    "mobileToolbarCommands": [
        "homepage:open-homepage",
        "editor:toggle-checklist-status",
        "markdown:toggle-preview",
        "editor:attach-file",
        "editor:undo",
        "editor:redo",
        "editor:indent-list",
        "editor:unindent-list",
        "editor:configure-toolbar",
    ],
}

def _key(*keys: str) -> list[dict]:
    """One shortcut : the modifiers, then the key."""
    return [{"modifiers": list(keys[:-1]), "key": keys[-1]}]


HOTKEYS = {
    "homepage:open-homepage": _key("Mod", "Shift", "H"),
    "app:toggle-right-sidebar": _key("Mod", "Shift", "G"),
    "properties:open-local": _key("Mod", "Shift", "I"),
    "editor:toggle-source": _key("Mod", "/"),
    "editor:swap-line-up": _key("Alt", "ArrowUp"),
    "editor:swap-line-down": _key("Alt", "ArrowDown"),
    "workspace:split-vertical": _key("Mod", "\\"),
    "editor:focus-left": _key("Mod", "1"),
    "editor:focus-right": _key("Mod", "2"),
}
"""Shortcuts free in a new vault : Home, the right sidebar (on top of it, the local graph of the note, in the colours of the
scheme : its skills, its course), and its properties ; the source of the note (its markdown, unrendered) ; a line moved up
or down ; the note split in two side by side, and the focus on the left or the right one. Obsidian's own already give the
command palette (Mod+P), the quick switcher (Mod+O), the settings (Mod+,) and the reading view (Mod+E)."""
FREED_HOTKEYS: dict[str, tuple[str, ...]] = {
    "editor:toggle-source": ("editor:toggle-comments",),
    "editor:focus-left": ("workspace:goto-tab-1",),
    "editor:focus-right": ("workspace:goto-tab-2",),
}
"""The commands of Obsidian that give their default shortcut up to a command of HOTKEYS, when that command has it."""
FORMER_HOTKEYS = {"graph:open-local": [{"modifiers": ["Mod", "Shift"], "key": "G"}]}
"""Shortcuts of an earlier version, replaced when the user didn't change them : a local graph opened by `graph:open-local`
has no colour groups, as Obsidian keeps none for the local graph but those of an open view."""
TEACHER_HOTKEYS = {**HOTKEYS, "slides:start": [{"modifiers": ["Mod", "Shift"], "key": "S"}]}

GIT_PLUGIN = "obsidian-git"
HOMEPAGE_PLUGIN = "homepage"
EDITOR_SHORTCUTS_PLUGIN = "obsidian-editor-shortcuts"
SPACED_REPETITION_PLUGIN = "obsidian-spaced-repetition"
COMMUNITY_PLUGINS = (GIT_PLUGIN, HOMEPAGE_PLUGIN, EDITOR_SHORTCUTS_PLUGIN, SPACED_REPETITION_PLUGIN)
"""The community plugins the setup proposes, installed with the Obsidian command line : `apply` writes the settings of the
first two once they are installed (installing a plugin sets an earlier data.json aside, as data.json.bak), and the
hotkeys of the third."""

EDITOR_SHORTCUTS_HOTKEYS = {
    f"{EDITOR_SHORTCUTS_PLUGIN}:goToPrevHeading": _key("Mod", "Shift", "ArrowUp"),
    f"{EDITOR_SHORTCUTS_PLUGIN}:goToNextHeading": _key("Mod", "Shift", "ArrowDown"),
}
"""The shortcuts of Code Editor Shortcuts that have none by default : the previous and the next heading. Its own defaults
are those of VS Code : a line copied up or down (Alt+Shift+↑/↓), deleted (Mod+Shift+K) or selected (Mod+L), the word
selected then its next occurrence (Mod+D), every occurrence (Mod+Shift+L), a line inserted above (Mod+Shift+Enter)."""
EDITOR_SHORTCUTS_FREED = {
    f"{EDITOR_SHORTCUTS_PLUGIN}:selectWordOrNextOccurrence": ("editor:delete-paragraph",),
    f"{EDITOR_SHORTCUTS_PLUGIN}:selectLine": ("editor:toggle-checklist-status",),
    "editor:open-link-in-new-leaf": (f"{EDITOR_SHORTCUTS_PLUGIN}:insertLineBelow",),
}
"""Where its defaults and Obsidian's clash : Mod+D and Mod+L go to the plugin (Obsidian deletes the paragraph, and toggles
a checkbox, also on the toolbar of the phone), Mod+Enter stays Obsidian's (the link under the cursor, in a new tab)."""

GIT = {
    "commitMessage": "teach-me: {{date}}",
    "autoCommitMessage": "teach-me (auto): {{date}}",
    "commitDateFormat": "YYYY-MM-DD HH:mm",
    "autoSaveInterval": 5,
    "autoBackupAfterFileChange": True,
    "disablePopupsForNoChanges": True,
    "showErrorNotices": True,
}
"""The settings of the Git community plugin : it commits 5 minutes after the last change."""
GIT_WITH_REMOTE = {"disablePush": False, "pullBeforePush": True, "autoPullInterval": 3, "autoPullOnBoot": True}
"""With a remote, it also pulls when Obsidian starts and every 3 minutes (what the cloud sessions pushed), and pushes after each commit."""
GIT_WITHOUT_REMOTE = {"disablePush": True, "pullBeforePush": False, "autoPullInterval": 0, "autoPullOnBoot": False}
"""Without a remote, it only commits : a pull or a push would ask for a remote, again and again, in a window that takes the focus."""


def has_remote(root: Path) -> bool:
    """Whether the vault is a git repository with a remote."""
    config = root / ".git" / "config"
    try:
        return '[remote "' in config.read_text(encoding="utf-8")
    except OSError:
        return False


def _git(root: Path) -> Callable[[Any], Optional[dict]]:
    """The settings of the Git plugin. The ones that depend on a remote follow it, unless the user changed them."""
    wanted, other = (GIT_WITH_REMOTE, GIT_WITHOUT_REMOTE) if has_remote(root) else (GIT_WITHOUT_REMOTE, GIT_WITH_REMOTE)

    def add(current: Any) -> Optional[dict]:
        if current is not None and not isinstance(current, dict):
            return None
        current = {**GIT, **(current or {})}
        ours = all(current.get(key, value) == value for key, value in other.items())  # still the other mode of ours : not the user's choice
        return {**current, **wanted} if ours else {**wanted, **current}

    return add


def homepage(note: str) -> dict:
    """The settings of the Homepage community plugin : `note` opens when the vault opens, on desktop and on the phone."""
    return {
        "version": 5,
        "homepages": {
            "Main Homepage": {
                "value": note,
                "kind": "File",
                "openOnStartup": True,
                "openMode": "Replace all open notes",
                "manualOpenMode": "Keep open notes",
                "view": "Reading view",
                "revertView": True,
                "openWhenEmpty": True,
                "openOnNewTab": False,
                "refreshDataview": False,
                "autoCreate": False,
                "autoScroll": False,
                "pin": False,
                "commands": [],
                "alwaysApply": False,
                "hideReleaseNotes": False,
            }
        },
        "separateMobile": False,
    }


def _bookmark(path: str) -> dict:
    return {"type": "file", "ctime": 0, "path": path, "title": Path(path).stem}


@dataclass(frozen=True)
class Profile:
    name: str
    home: str
    """The note that opens with the vault."""
    core_plugins: dict[str, bool]
    hotkeys: dict[str, list]


PROFILE: dict[str, Profile] = {
    "student": Profile("student", "Home.md", CORE_PLUGINS, HOTKEYS),
    "teacher": Profile("teacher", "Home.md", TEACHER_CORE_PLUGINS, TEACHER_HOTKEYS),
}

GITIGNORE = [".obsidian/workspace*.json", ".trash/", "_drafts/", ".teach-me/lock"]
"""What git never keeps : the open tabs of each device, the deleted notes, the drafts of cloud sessions, the lock of the server."""


# --------------------------------------------------------------------------- #
# Writing the settings
# --------------------------------------------------------------------------- #


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def _merge_file(path: Path, add: Callable[[Any], Optional[Any]], changes: list[str], root: Path) -> None:
    """Calls `add` with the content of a JSON file (None when missing or unreadable) ; writes what it returns, if anything."""
    current = _read(path)
    if path.is_file() and current is None:
        changes.append(f"{path.relative_to(root).as_posix()} : left as is, it isn't valid JSON")
        return
    updated = add(current)
    if updated is not None and updated != current:
        _write(path, updated)
        changes.append(path.relative_to(root).as_posix())


def _missing_keys(defaults: dict) -> Callable[[Any], Optional[dict]]:
    def add(current: Any) -> Optional[dict]:
        if current is not None and not isinstance(current, dict):
            return None
        return {**defaults, **(current or {})}

    return add


def _hotkeys(defaults: dict, freed: dict[str, tuple[str, ...]]) -> Callable[[Any], Optional[dict]]:
    """Adds the shortcuts of `defaults` that are free. A command of `freed` that has its shortcut (ours, or its own default
    when the user didn't change it) takes it from the commands it lists : they get no shortcut, unless the user chose one."""

    def add(current: Any) -> Optional[dict]:
        if current is not None and not isinstance(current, dict):
            return None
        current = dict(current or {})
        for command, keys in FORMER_HOTKEYS.items():
            if current.get(command) == keys:
                del current[command]
        taken = {(tuple(sorted(key.get("modifiers", []))), key.get("key")) for keys in current.values() if isinstance(keys, list) for key in keys if isinstance(key, dict)}
        for command, keys in defaults.items():
            if command in current:
                continue  # the user chose its shortcut, or removed it on purpose
            if any((tuple(sorted(key["modifiers"])), key["key"]) in taken for key in keys):
                continue
            current[command] = keys
        for command, others in freed.items():
            if current.get(command) != defaults.get(command):  # a default of Obsidian or a plugin, when it isn't in the file
                continue  # the user gave it another shortcut, or one of theirs kept ours from it
            for other in others:
                current.setdefault(other, [])
        return current

    return add


def _bookmarks(paths: list[str]) -> Callable[[Any], Optional[dict]]:
    def add(current: Any) -> Optional[dict]:
        if current is not None and not isinstance(current, dict):
            return None
        current = dict(current or {})
        items = list(current.get("items") or [])
        known = {item.get("path") for item in items if isinstance(item, dict)}
        items += [_bookmark(path) for path in paths if path not in known]
        return {**current, "items": items}

    return add


def _appearance(scheme: Optional[str]) -> Callable[[Any], Optional[dict]]:
    """Enables the layout snippet and, when `scheme` is given, that scheme only (none : keeps the scheme already enabled, or the default)."""

    def add(current: Any) -> Optional[dict]:
        if current is not None and not isinstance(current, dict):
            return None
        current = dict(current or {})
        enabled = [name for name in current.get("enabledCssSnippets") or [] if isinstance(name, str)]
        enabled_schemes = [name for name in enabled if name.startswith(SCHEME_PREFIX)]
        chosen = scheme or (enabled_schemes[0].removeprefix(SCHEME_PREFIX) if enabled_schemes else DEFAULT_SCHEME)
        enabled = [name for name in enabled if not name.startswith(SCHEME_PREFIX) or scheme is None and name == SCHEME_PREFIX + chosen]
        for name in (SNIPPET, SCHEME_PREFIX + chosen):
            if name not in enabled:
                enabled.append(name)
        return {**current, "enabledCssSnippets": enabled}

    return add


def _graph(scheme: Scheme) -> Callable[[Any], Optional[dict]]:
    def add(current: Any) -> Optional[dict]:
        if current is not None and not isinstance(current, dict):
            return None
        current = dict(current or {})
        others = [group for group in current.get("colorGroups") or [] if isinstance(group, dict) and not _is_ours(group)]
        return {**current, "colorGroups": others + graph_groups(scheme)}

    return add


def current_scheme(root: Path) -> str:
    """The scheme enabled in a vault, or the default one."""
    appearance = _read(root / FOLDER / "appearance.json")
    enabled = appearance.get("enabledCssSnippets") if isinstance(appearance, dict) else None
    for name in enabled or []:
        if isinstance(name, str) and name.startswith(SCHEME_PREFIX) and name.removeprefix(SCHEME_PREFIX) in SCHEMES:
            return name.removeprefix(SCHEME_PREFIX)
    return DEFAULT_SCHEME


def write_snippets(root: Path, changes: list[str]) -> None:
    snippets = root / FOLDER / "snippets"
    files = {f"{SNIPPET}.css": snippet_css(), **{f"{SCHEME_PREFIX}{name}.css": scheme_css(scheme) for name, scheme in SCHEMES.items()}}
    for name, text in files.items():
        path = snippets / name
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
            changes.append(path.relative_to(root).as_posix())


def write_gitignore(root: Path, changes: list[str]) -> None:
    path = root / ".gitignore"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    missing = [line for line in GITIGNORE if line not in lines]
    if missing:
        path.write_text("\n".join(lines + missing) + "\n", encoding="utf-8", newline="\n")
        changes.append(".gitignore")


LOCAL_GRAPH_OPTIONS = {
    "collapse-filter": True,
    "search": "",
    "localJumps": 1,
    "localBacklinks": True,
    "localForelinks": True,
    "localInterlinks": False,
    "showTags": False,
    "showAttachments": False,
    "hideUnresolved": False,
    "collapse-color-groups": True,
    "collapse-display": True,
    "showArrow": False,
    "textFadeMultiplier": 0,
    "nodeSizeMultiplier": 1,
    "lineSizeMultiplier": 1,
    "collapse-forces": True,
    "centerStrength": 0.5,
    "repelStrength": 10,
    "linkStrength": 1,
    "linkDistance": 250,
    "scale": 1,
    "close": False,
}
"""The options of Obsidian's local graph, but its colour groups."""

LOCAL_GRAPH_SCRIPT = (
    "const groups=app.internalPlugins.plugins.graph.instance.options.colorGroups||[];"
    "const leaf=app.workspace.getLeavesOfType('localgraph').find(l=>l.getRoot()===app.workspace.rightSplit)||app.workspace.getRightLeaf(true);"
    "const state=leaf.view.getViewType()==='localgraph'?leaf.view.getState():{};"
    "leaf.setViewState({type:'localgraph',state:{...state,options:{...(state.options||{}),colorGroups:groups}}}).then(()=>app.workspace.revealLeaf(leaf));"
    "'local graph'"
)
"""For `obsidian eval`, in a vault already open : the local graph of the right sidebar (added when missing) takes the colour
groups of the graph. Obsidian keeps a local graph's options only in the layout of the open views, in workspace.json, which
it rewrites while it runs : a new vault gets them in the file, an open one through this script."""


def _leaf(view: str, state: dict, title: str, icon: str) -> dict:
    return {"id": secrets.token_hex(8), "type": "leaf", "state": {"type": view, "state": state, "icon": icon, "title": title}}


def workspace(scheme: Scheme, home: str) -> dict:
    """The layout of a new vault : Obsidian's own, `home` open, and on top of the right sidebar, the local graph of the
    note in the colours of the scheme."""
    graph = _leaf("localgraph", {"file": home, "options": {**LOCAL_GRAPH_OPTIONS, "colorGroups": graph_groups(scheme)}}, "Graph", "lucide-git-fork")
    note = _leaf("markdown", {"file": home, "mode": "preview", "source": False}, Path(home).stem, "lucide-file")
    left = [
        _leaf("file-explorer", {"sortOrder": "alphabetical", "autoReveal": False}, "Files", "lucide-folder-closed"),
        _leaf("search", {"query": "", "matchingCase": False, "explainSearch": False, "collapseAll": False, "extraContext": False, "sortOrder": "alphabetical"}, "Search", "lucide-search"),
        _leaf("bookmarks", {}, "Bookmarks", "lucide-bookmark"),
    ]
    right = [
        _leaf("backlink", {"file": home, "collapseAll": False, "extraContext": False, "sortOrder": "alphabetical", "showSearch": False, "searchQuery": "", "backlinkCollapsed": False, "unlinkedCollapsed": True}, "Backlinks", "links-coming-in"),
        _leaf("outgoing-link", {"file": home, "linksCollapsed": False, "unlinkedCollapsed": True}, "Outgoing links", "links-going-out"),
        _leaf("outline", {"file": home, "followCursor": False, "showSearch": False, "searchQuery": ""}, "Outline", "lucide-list"),
    ]

    def split(children: list[dict], **extra: Any) -> dict:
        return {"id": secrets.token_hex(8), "type": "split", "children": children, **extra}

    def tabs(children: list[dict]) -> dict:
        return {"id": secrets.token_hex(8), "type": "tabs", "children": children}

    return {
        "main": split([tabs([note])], direction="vertical"),
        "left": split([tabs(left)], direction="horizontal", width=300, collapsed=True),
        "right": split([tabs([graph]), tabs(right)], direction="horizontal", width=300, collapsed=False),
        "active": note["id"],
        "lastOpenFiles": [],
    }


def apply(root: Path, profile: str = "student", scheme: Optional[str] = None, home: Optional[str] = None) -> list[str]:
    """Writes the settings of `profile` into the vault at `root`, keeping every setting of the user.

    `scheme` changes the colours ; None keeps the scheme of the vault (the default one in a new vault).
    `home` is the note that opens with the vault, relative to it ; None : the profile's (`Home.md`).
    Returns the files written, relative to the vault.
    """
    if profile not in PROFILE:
        raise ValueError(f"Unknown profile '{profile}' : use one of {', '.join(PROFILES)}.")
    if scheme is not None and scheme not in SCHEMES:
        raise ValueError(f"Unknown scheme '{scheme}' : use one of {', '.join(SCHEMES)}.")
    settings = PROFILE[profile]
    home = home or settings.home
    folder = root / FOLDER
    changes: list[str] = []
    _merge_file(folder / "core-plugins.json", _missing_keys(settings.core_plugins), changes, root)
    _merge_file(folder / "app.json", _missing_keys(APP), changes, root)
    hotkeys, freed = settings.hotkeys, FREED_HOTKEYS
    if (folder / "plugins" / EDITOR_SHORTCUTS_PLUGIN / "manifest.json").is_file():  # without it, Mod+D and Mod+L stay Obsidian's
        hotkeys, freed = {**hotkeys, **EDITOR_SHORTCUTS_HOTKEYS}, {**freed, **EDITOR_SHORTCUTS_FREED}
    _merge_file(folder / "hotkeys.json", _hotkeys(hotkeys, freed), changes, root)
    _merge_file(folder / "bookmarks.json", _bookmarks([home]), changes, root)
    _merge_file(folder / "appearance.json", _appearance(scheme), changes, root)
    _merge_file(folder / "graph.json", _graph(SCHEMES[scheme or current_scheme(root)]), changes, root)
    _merge_file(folder / "workspace.json", lambda current: workspace(SCHEMES[scheme or current_scheme(root)], home) if current is None else None, changes, root)
    for plugin, add in ((GIT_PLUGIN, _git(root)), (HOMEPAGE_PLUGIN, lambda current: homepage(home) if current is None else None)):
        if (folder / "plugins" / plugin / "manifest.json").is_file():  # installing a plugin sets its data.json aside : written once it is there
            _merge_file(folder / "plugins" / plugin / "data.json", add, changes, root)
    write_snippets(root, changes)
    write_gitignore(root, changes)
    return changes


def set_scheme(root: Path, scheme: str) -> list[str]:
    """Changes the colours of a vault : the scheme snippet enabled, and the colour groups of the graph."""
    if scheme not in SCHEMES:
        raise ValueError(f"Unknown scheme '{scheme}' : use one of {', '.join(SCHEMES)}.")
    changes: list[str] = []
    write_snippets(root, changes)
    _merge_file(root / FOLDER / "appearance.json", _appearance(scheme), changes, root)
    _merge_file(root / FOLDER / "graph.json", _graph(SCHEMES[scheme]), changes, root)
    return changes


def is_set_up(root: Path) -> bool:
    """Whether the vault has the teach-me look : its snippet, enabled."""
    appearance = _read(root / FOLDER / "appearance.json")
    enabled = appearance.get("enabledCssSnippets") if isinstance(appearance, dict) else None
    return (root / FOLDER / "snippets" / f"{SNIPPET}.css").is_file() and SNIPPET in (enabled or [])


PLUGIN_SHORTCUTS = {
    HOMEPAGE_PLUGIN: "Ctrl/Cmd+Shift+H (Home), and Home opening with the vault",
    EDITOR_SHORTCUTS_PLUGIN: "the shortcuts of VS Code : Ctrl/Cmd+D, Ctrl/Cmd+Shift+↑/↓, Alt+Shift+↑/↓, ...",
}
"""The shortcuts that only work once a community plugin is installed : Obsidian ignores the shortcut of a command it doesn't know."""
SHARED_PLUGINS = (HOMEPAGE_PLUGIN, EDITOR_SHORTCUTS_PLUGIN, SPACED_REPETITION_PLUGIN)
"""The community plugins a copy of the vault takes along when they are installed : not Git, whose settings belong to the
repository of the vault."""
PLUGIN_FILES = ("manifest.json", "main.js", "styles.css")


def installed_plugins(root: Path) -> list[str]:
    return sorted(path.parent.name for path in (root / FOLDER / "plugins").glob("*/manifest.json"))


def missing_plugins(root: Path) -> dict[str, str]:
    """The community plugins some shortcuts of the vault need and that aren't installed : {id : what they bring}."""
    installed = set(installed_plugins(root))
    return {plugin: shortcuts for plugin, shortcuts in PLUGIN_SHORTCUTS.items() if plugin not in installed}


def copy_plugins(source: Path, destination: Path) -> list[str]:
    """Copies the community plugins of SHARED_PLUGINS installed in `source` into `destination`, and enables them : their
    code only, `apply` writes their settings. Obsidian asks the user to trust them the first time the vault opens.
    Returns the plugins copied."""
    copied = []
    for plugin in SHARED_PLUGINS:
        folder = source / FOLDER / "plugins" / plugin
        if not (folder / "manifest.json").is_file():
            continue
        target = destination / FOLDER / "plugins" / plugin
        target.mkdir(parents=True, exist_ok=True)
        for name in PLUGIN_FILES:
            if (folder / name).is_file():
                shutil.copy2(folder / name, target / name)
        copied.append(plugin)
    if copied:
        path = destination / FOLDER / "community-plugins.json"
        current = _read(path)
        enabled = current if isinstance(current, list) else []
        _write(path, enabled + [plugin for plugin in copied if plugin not in enabled])
    return copied


def plugins_advice(root: Path) -> list[str]:
    """What to tell the user about the community plugins their shortcuts need, one line per missing plugin."""
    return [
        f"the community plugin `{plugin}` isn't installed in {root.name} : without it, {shortcuts} don't work. "
        "Install it (see 'Community plugins' in the setup reference)"
        for plugin, shortcuts in missing_plugins(root).items()
    ]


def css_classes(kind: str) -> list[str]:
    """The `cssclasses` of a note of this type, which the snippet styles."""
    return [SNIPPET, f"{SNIPPET}-{kind}"]
