"""The `cssclasses` of the notes of a `teach-them` vault : `[teach-me, teach-me-<type>]`, which the teach-me snippet styles.

`teach-vault plan` adds them to the notes that have a known `type` and no `cssclasses` ; `teach-vault check` warns
about a note whose `cssclasses` lack them (the teacher wrote their own : they are kept).
"""

from __future__ import annotations

from teach_me import obsidian
from teach_me.vault import markdown
from teach_me.vault.notes import Note, Vault


def _expected(note: Note) -> list[str]:
    return obsidian.css_classes(note.type) if note.type in obsidian.TYPES else []


def _current(note: Note) -> list[str]:
    value = note.properties.get("cssclasses")
    values = value if isinstance(value, list) else str(value or "").replace(",", " ").split()
    return [str(item) for item in values]


def add_css_classes(vault: Vault) -> list[str]:
    """Adds `cssclasses` to the notes of a known type that have none. Returns the notes changed, relative to the vault."""
    changed = []
    for note in vault.notes.values():
        expected = _expected(note)
        if not expected or note.error or "cssclasses" in note.properties:
            continue
        raw, _ = markdown.split_frontmatter(note.text)
        match = markdown.FRONTMATTER.match(note.text)
        if raw is None or match is None:
            continue
        lines = "".join(f"\n  - {name}" for name in expected)
        text = note.text[: match.end(1)] + f"\ncssclasses:{lines}" + note.text[match.end(1) :]
        note.path.write_text(text, encoding="utf-8", newline="\n")
        note.text = text
        note.properties["cssclasses"] = expected
        changed.append(note.relative)
    return sorted(changed)


def css_class_warnings(vault: Vault) -> list[str]:
    warnings = []
    for note in sorted(vault.notes.values(), key=lambda n: n.relative):
        expected = _expected(note)
        if not expected or note.error:
            continue
        missing = [name for name in expected if name not in _current(note)]
        if missing:
            warnings.append(f"{note.relative}: its `cssclasses` lack {', '.join(missing)} : add them, so that the teach-me snippet styles the note")
    return warnings


def blank_lines_before_tables(vault: Vault) -> list[str]:
    """Puts back the blank line Obsidian needs before a table, in every note. Returns the notes changed, relative to the vault."""
    changed = []
    for note in vault.notes.values():
        if note.error:
            continue
        raw, body = markdown.split_frontmatter(note.text)
        fixed = markdown.blank_line_before_tables(body)
        if fixed == body:
            continue
        text = note.text[: len(note.text) - len(body)] + fixed
        note.path.write_text(text, encoding="utf-8", newline="\n")
        note.text, note.body = text, markdown.split_frontmatter(text)[1]
        changed.append(note.relative)
    return sorted(changed)
