"""Parsing of the Obsidian notes : frontmatter, wikilinks, headings and teacher blocks.

Shared by the `teach-me` tools (teach_me.database.vault) and the `teach-vault` command.
Nothing here touches the disk.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional

import yaml

FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)(.*)\Z", re.DOTALL)
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1[ \t]*$", re.MULTILINE | re.DOTALL)
INLINE_CODE = re.compile(r"`[^`\n]*`")
LINK = re.compile(r"!?\[\[([^\]\n]+?)\]\]")
HEADING = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t#]*$", re.MULTILINE)
TEACHER_BLOCK = re.compile(r"^[ \t]*%% teacher:start %%[ \t]*$.*?^[ \t]*%% teacher:end %%[ \t]*$\n?", re.MULTILINE | re.DOTALL)
"""A teacher block : its markers alone on their lines, indented or not (a block inside a list item)."""
UNCLOSED_TEACHER_BLOCK = re.compile(r"^[ \t]*%% teacher:start %%[ \t]*$.*\Z", re.MULTILINE | re.DOTALL)
"""What follows a start marker that no end marker closes : the teacher's too, to the end of the note."""
TEACHER_MARKER = re.compile(r"%%[ \t]*teacher[ \t]*:[ \t]*(start|end)[ \t]*%%", re.IGNORECASE)
TEACHER_START = "%% teacher:start %%"
TEACHER_END = "%% teacher:end %%"


def split_frontmatter(text: str) -> tuple[Optional[str], str]:
    """'---\\nkey: value\\n---\\nbody' -> ('key: value', 'body'). (None, text) when there is no frontmatter."""
    match = FRONTMATTER.match(text)
    if not match:
        return None, text
    return match.group(1), match.group(2)


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """The properties and the body of a note.

    Raises:
        yaml.YAMLError: when the frontmatter isn't valid YAML
    """
    raw, body = split_frontmatter(text)
    if raw is None:
        return {}, text
    metadata = yaml.safe_load(raw) or {}
    return (metadata if isinstance(metadata, dict) else {}), body


def set_property(text: str, key: str, value: Any) -> str:
    """The note with one top-level property set (None removes it), the other lines of the frontmatter kept as they are."""
    raw, body = split_frontmatter(text)
    lines = raw.split("\n") if raw else []
    start = next((index for index, line in enumerate(lines) if re.match(rf"{re.escape(key)}\s*:", line)), None)
    new = [] if value is None else yaml.safe_dump({key: value}, sort_keys=False, allow_unicode=True, width=10_000).rstrip("\n").split("\n")
    if start is None:
        lines += new
    else:
        end = start + 1
        while end < len(lines) and (lines[end].startswith((" ", "\t", "- ")) or lines[end] == "-"):
            end += 1
        lines[start:end] = new
    if raw is None:
        body = text
    return "---\n" + "\n".join(lines) + "\n---\n" + body


def strip_code(text: str) -> str:
    """Removes the fenced blocks and the inline code, where a `[[...]]` is not a link."""
    return INLINE_CODE.sub("", FENCE.sub("", text))


@dataclass(frozen=True)
class Link:
    note: str
    """The target note, without the folder ('' for a link to a heading of the same note)."""
    heading: Optional[str]
    """The heading anchor, or None. Block references (`#^id`) are kept with their '^'."""
    alias: Optional[str]
    raw: str
    """The whole `[[...]]` or `![[...]]`, as written."""
    start: int
    """Offset of the link in the text it was found in."""


def parse_link(inside: str) -> tuple[str, Optional[str], Optional[str]]:
    """'folder/note#Heading\\|Alias' -> ('note', 'Heading', 'Alias'). The path of an attachment ('img/a.png') keeps its name ('a.png')."""
    target, _, alias = inside.replace("\\|", "|").partition("|")
    note, _, heading = target.partition("#")
    note = note.strip().rsplit("/", 1)[-1]
    if note.endswith(".md"):
        note = note[:-3]
    return note, (heading.strip() or None), (alias.strip() or None)


def links(text: str) -> list[Link]:
    """The wikilinks and embeds of a text, outside code."""
    found = []
    for match in LINK.finditer(_blank_code(text)):
        note, heading, alias = parse_link(match.group(1))
        found.append(Link(note, heading, alias, match.group(0), match.start()))
    return found


def _blank_code(text: str) -> str:
    """The text with its code replaced by spaces, so that the offsets of the links stay those of the original."""
    blank = lambda match: re.sub(r"[^\n]", " ", match.group(0))  # noqa: E731
    return INLINE_CODE.sub(blank, FENCE.sub(blank, text))


def headings(text: str) -> set[str]:
    return set(HEADING.findall(strip_code(text)))


def teacher_spans(text: str) -> list[tuple[int, int]]:
    """The (start, end) offsets of the teacher blocks of a note, an unclosed one running to the end of the note."""
    spans = [(m.start(), m.end()) for m in TEACHER_BLOCK.finditer(text)]
    rest = UNCLOSED_TEACHER_BLOCK.search(TEACHER_BLOCK.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text))
    return spans + ([(rest.start(), rest.end())] if rest else [])


def remove_teacher_blocks(text: str) -> str:
    """The text without its teacher blocks. A start marker that nothing closes hides the rest of the note : a forgotten end
    marker must never show the teacher's text to the students."""
    return UNCLOSED_TEACHER_BLOCK.sub("", TEACHER_BLOCK.sub("", text))


def teacher_marker_issues(body: str, first_line: int = 1) -> list[str]:
    """What breaks the teacher blocks of a note, as Obsidian and the student version read them : a marker that isn't alone on
    its line (in a sentence, misspelt), a block opened inside another one, an end marker without a start, a block never
    closed. `first_line` is the number of the first line of `body` in its file. Code is left out."""
    issues, opened = [], None
    for number, line in enumerate(_blank_code(body).split("\n"), start=first_line):
        found = TEACHER_MARKER.search(line)
        if not found:
            continue
        kind = found.group(1).lower()
        if line.strip() != f"%% teacher:{kind} %%":
            issues.append(f"line {number} : `{line.strip()}` : a teacher marker is alone on its line, written `%% teacher:{kind} %%`")
            continue
        if kind == "start":
            if opened is not None:
                issues.append(f"line {number} : a teacher block starts inside the one of line {opened} : close it first with `{TEACHER_END}`")
            opened = number
        elif opened is None:
            issues.append(f"line {number} : `{TEACHER_END}` closes no teacher block")
        else:
            opened = None
    if opened is not None:
        issues.append(f"line {opened} : this teacher block is never closed : add `{TEACHER_END}` where it ends (until then, the students don't see the rest of the note)")
    return issues


def title(body: str, default: str) -> str:
    """The first level 1 heading of a note, else `default`."""
    match = re.search(r"^# (.+?)\s*$", FENCE.sub("", body), re.MULTILINE)
    return match.group(1).strip() if match else default


def unlink(value: Any) -> str:
    """'[[skill-sql|SQL]]' -> 'skill-sql'. Plain strings are returned unchanged."""
    text = str(value).strip()
    if text.startswith("[[") and text.endswith("]]"):
        return parse_link(text[2:-2])[0]
    return text


TABLE_SEPARATOR = re.compile(r"^\|?[ \t]*:?-{3,}:?[ \t]*(\|[ \t]*:?-{3,}:?[ \t]*)*\|?[ \t]*$")
ATX_HEADING = re.compile(r"^(#{1,6})[ \t]+\S")
BOLD_LINE = re.compile(r"^(\*\*|__)(?![^*_\n]*:[ \t]*\1)[^*_\n]+\1[ \t]*$")
"""A line of bold text alone, but not a label ending with a colon (`**Your answer :**`), which introduces what follows."""
TEACH_THEM_BLOCKS = ("plan", "extras", "skills", "dropped", "day", "flowchart")
"""The blocks `teach-vault plan` generates, between `%% <name>:start %%` and `%% <name>:end %%`."""
GENERATED_BLOCKS = (
    re.compile(r"(^%% teach-me:([\w-]+) start %%[ \t]*\n)(.*?)(^%% teach-me:\2 end[^\n%]*%%[ \t]*$)", re.MULTILINE | re.DOTALL),
    re.compile(rf"(^%% ({'|'.join(TEACH_THEM_BLOCKS)}):start %%[ \t]*\n)(.*?)(^%% \2:end %%[ \t]*$)", re.MULTILINE | re.DOTALL),
)
"""The blocks the tools generate, named : the teach-me ones (`%% teach-me:<name> start %%`) and the teach-them ones. Their
content is the tools', never the author's. A teacher block isn't one of them : the teacher writes its content."""


def blank_generated(text: str) -> str:
    """The text with the content of the generated blocks (not their comments) replaced by spaces, keeping its lines."""
    for pattern in GENERATED_BLOCKS:
        text = pattern.sub(lambda m: m.group(1) + re.sub(r"[^\n]", " ", m.group(3)) + m.group(4), text)
    return text


HAND_DRAWN_FLOWCHART = re.compile(r"^```mermaid[ \t]*\n\s*(?:flowchart|graph)\b.*?^```[ \t]*\n?", re.MULTILINE | re.DOTALL)


def hand_drawn_flowcharts(body: str) -> list[tuple[int, int]]:
    """The spans of the mermaid flowcharts outside the generated blocks."""
    return [(found.start(), found.end()) for found in HAND_DRAWN_FLOWCHART.finditer(blank_generated(body))]


def remove_hand_drawn_flowcharts(body: str) -> str:
    for start, end in reversed(hand_drawn_flowcharts(body)):
        body = body[:start] + body[end:]
    return body


def _table_starts(lines: list[str]) -> list[int]:
    """The indexes of the lines that start a table : a row followed by its `| --- |` separator."""
    return [
        index
        for index in range(len(lines) - 1)
        if lines[index].lstrip().startswith("|") and TABLE_SEPARATOR.match(lines[index + 1].strip()) and not (index and lines[index - 1].lstrip().startswith("|"))
    ]


def blank_line_before_tables(text: str) -> str:
    """The text with a blank line before each table that has none : Obsidian renders a table only after a blank line, even
    after a comment. Code and the content of the generated blocks are left as they are."""
    lines = text.split("\n")
    blanked = blank_generated(_blank_code(text)).split("\n")
    for index in reversed(_table_starts(blanked)):
        if index and blanked[index - 1].strip():
            lines.insert(index, "")
    return "\n".join(lines)


def layout_issues(body: str, first_line: int = 1) -> list[str]:
    """What breaks the layout of a note in Obsidian, or its outline :
    - a table without a blank line before it doesn't render;
    - a heading more than one level below the one before it (a `###` with no `##` above) : headings go down one level at a time,
      from `#` (or `##`, under the title of the note) to `######`;
    - a line of bold text alone, used as a title : a title is a heading, bold is for words inside the text, or a label
      ending with a colon (`**Your answer :**`) that introduces what follows.
    Code and the content of the generated blocks are left out : the tools write them. `first_line` is the number of the
    first line of `body` in its file, so that the line numbers are those of the file."""
    shift = first_line - 1
    issues = []
    lines = blank_generated(_blank_code(body)).split("\n")
    for index in _table_starts(lines):
        if index and lines[index - 1].strip():
            issues.append(f"line {index + 1 + shift} : a table needs a blank line before it, even after a comment")
    previous = 1  # the title of the note, shown by Obsidian above its body
    for number, line in enumerate(lines, start=1):
        heading = ATX_HEADING.match(line)
        if heading:
            level = len(heading.group(1))
            if level > previous + 1:
                issues.append(f"line {number + shift} : a heading {'#' * level} comes under a heading {'#' * previous} : go down one level at a time")
            previous = level
        elif BOLD_LINE.match(line.strip()) and not line.startswith((" ", "\t", ">", "- ", "* ", "+ ")):
            before = lines[number - 2].strip() if number > 1 else ""
            after = lines[number].strip() if number < len(lines) else ""
            if not before and not after:
                issues.append(f"line {number + shift} : {line.strip()} is a title in bold : make it a heading")
    return issues
