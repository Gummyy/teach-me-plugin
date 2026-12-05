"""The `teach-vault` command.

    teach-vault plan <vault> [--check]       rebuild the generated tables of the course notes
    teach-vault check <vault>                what fails in the vault, exit 1 if anything does
    teach-vault export <vault> <destination> [--force]
                                             the student vault, then the link checks on it
    teach-vault hook record|stop [--format]  the plugin's hooks, reading the hook event on stdin
    teach-vault init <vault> [--profile] [--scheme]
                                             the Obsidian settings and the look of a vault (keeps the user's settings)
    teach-vault scheme <vault> <scheme>      the colours of a vault
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def run_plan(vault_path: Path, check_only: bool) -> int:
    from teach_me.vault import plan
    from teach_me.vault.notes import Vault

    vault = Vault(vault_path)
    if not vault.courses():
        print(f"{vault.root}: no note with `type: course`", file=sys.stderr)
        return 1
    broken = sorted(note.relative for note in vault.notes.values() if note.error)
    for name in broken:
        print(f"{name}: {vault.notes[Path(name).stem].error} : left out of the tables until it is fixed")
    results = plan.rebuild(vault)
    for result in results:
        name = result.course.relative
        for block in result.missing:
            print(f"{name}: no '%% {block}:start %%' … '%% {block}:end %%' block, left out")
        if check_only:
            print(f"{name}: {'out of date, run teach-vault plan' if result.changed else 'up to date'}")
        else:
            print(f"{name}: {'rebuilt' if result.changed else 'already up to date'}")
    if check_only:
        return 1 if broken or any(r.changed for r in results) else 0
    plan.write(results)
    from teach_me.vault.style import add_css_classes, blank_lines_before_tables

    styled = add_css_classes(Vault(vault_path))
    if styled:
        print(f"cssclasses added to {len(styled)} note(s) : {', '.join(styled)}")
    from teach_me.vault.home import HOME, write_home

    if (vault_path / HOME).is_file():
        for change in write_home(vault_path):
            print(f"written : {change}")
    tables = blank_lines_before_tables(Vault(vault_path))
    if tables:
        print(f"blank line put back before a table in {len(tables)} note(s) : {', '.join(tables)}")
    return 1 if broken else 0


def run_check(vault_path: Path) -> int:
    from teach_me.vault.check import check, dropped_links, half_day_warnings, layout, plan_warnings, postponed, settings_warnings
    from teach_me.vault.notes import Vault

    vault = Vault(vault_path)
    errors = check(vault)
    for error in errors:
        print(error)
    for exam in postponed(vault):
        print(f"{exam}: expected outcome or correction postponed (> [!todo])")
    from teach_me.vault.style import css_class_warnings

    warnings = plan_warnings(vault) + settings_warnings(vault) + half_day_warnings(vault) + dropped_links(vault) + css_class_warnings(vault) + layout(vault)
    for warning in warnings:
        print(f"warning: {warning}")
    print(f"{len(vault.notes)} notes checked, {len(errors)} failure(s), {len(warnings)} warning(s).")
    return 1 if errors else 0


def run_export(vault_path: Path, destination: Path, force: bool) -> int:
    from teach_me.vault.check import check_links
    from teach_me.vault.export import ExportError, export
    from teach_me.vault.notes import Vault

    try:
        result = export(vault_path, destination, force)
    except ExportError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{result.copied} files copied to {destination}, {result.left_out} teacher notes left out, {result.unlinked} links to them turned into text.")
    student = Vault(destination)
    errors = check_links(student)
    for error in errors:
        print(error)
    print(f"Student vault : {len(student.notes)} notes checked, {len(errors)} failure(s).")
    return 1 if errors else 0


def run_init(vault_path: Path, profile: str, scheme: str | None) -> int:
    from teach_me import obsidian

    vault_path.mkdir(parents=True, exist_ok=True)
    try:
        changes = obsidian.apply(vault_path, profile, scheme)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    if profile == "teacher":
        from teach_me.vault.home import write_home

        changes += write_home(vault_path)
    for change in changes:
        print(f"written : {change}")
    print(f"{vault_path} : the {profile} settings and the '{obsidian.current_scheme(vault_path)}' colours. "
          "Reload the vault in Obsidian (`obsidian reload`, or close and open it) to see them.")
    return 0


def run_scheme(vault_path: Path, scheme: str) -> int:
    from teach_me import obsidian

    changes = obsidian.set_scheme(vault_path, scheme)
    for change in changes:
        print(f"written : {change}")
    print(f"{vault_path} : the '{scheme}' colours.")
    return 0


def main(argv: list[str] | None = None) -> int:
    from teach_me import obsidian

    parser = argparse.ArgumentParser(prog="teach-vault", description="The vault scripts of the teach-them skill.")
    commands = parser.add_subparsers(dest="command", required=True)
    plan_parser = commands.add_parser("plan", help="rebuild the plan, extra activities and skills coverage tables of every course note")
    plan_parser.add_argument("vault", type=Path)
    plan_parser.add_argument("--check", action="store_true", help="only report whether the tables are up to date (exit 1 if not)")
    check_parser = commands.add_parser("check", help="links, skills evaluated, recalls, exam sections, teacher links; warns about the rhythm of the plan")
    check_parser.add_argument("vault", type=Path)
    export_parser = commands.add_parser("export", help="build the student vault")
    export_parser.add_argument("vault", type=Path)
    export_parser.add_argument("destination", type=Path)
    export_parser.add_argument("--force", action="store_true", help="replace the destination if it exists")
    hook_parser = commands.add_parser("hook", help="the plugin's hooks (PostToolUse, Stop), reading the hook event on stdin")
    hook_parser.add_argument("event", choices=("record", "stop"))
    hook_parser.add_argument("--format", choices=("claude", "antigravity"), default="claude", help="the agent's hook protocol (claude also serves Codex)")
    init_parser = commands.add_parser("init", help="the Obsidian settings and the look of a vault : core plugins, hotkeys, bookmarks, snippets (keeps the user's settings)")
    init_parser.add_argument("vault", type=Path)
    init_parser.add_argument("--profile", choices=obsidian.PROFILES, default="teacher", help="teacher (default) for a teach-them vault, student for a teach-me vault")
    init_parser.add_argument("--scheme", choices=list(obsidian.SCHEMES), help="the colours (default : keep the vault's, or bear)")
    scheme_parser = commands.add_parser("scheme", help="change the colours of a vault")
    scheme_parser.add_argument("vault", type=Path)
    scheme_parser.add_argument("scheme", choices=list(obsidian.SCHEMES))
    args = parser.parse_args(argv)

    if args.command == "init":
        return run_init(args.vault, args.profile, args.scheme)
    if args.command == "scheme":
        return run_scheme(args.vault, args.scheme)

    if args.command == "plan":
        return run_plan(args.vault, args.check)
    if args.command == "hook":
        from teach_me.vault import hooks

        return hooks.record(agent=args.format) if args.event == "record" else hooks.stop(agent=args.format)
    if args.command == "check":
        return run_check(args.vault)
    return run_export(args.vault, args.destination, args.force)


if __name__ == "__main__":
    sys.exit(main())
