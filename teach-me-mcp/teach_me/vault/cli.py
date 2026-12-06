"""The `teach-vault` command.

    teach-vault plan <vault> [--check]       rebuild the generated tables of the course notes
    teach-vault check <vault>                what fails in the vault, exit 1 if anything does
    teach-vault export <vault> <destination> [--force] [--until-day N]
                                             the student vault, then the link checks on it
    teach-vault hook record|stop [--format]  the plugin's hooks, reading the hook event on stdin
    teach-vault init <vault> [--profile] [--scheme]
                                             the Obsidian settings and the look of a vault (keeps the user's settings)
    teach-vault scheme <vault> <scheme>      the colours of a vault
    teach-vault migrate <vault>              bring a vault written by an older teach-them to the current version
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
    _outdated(vault_path)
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
    from teach_me.vault.check import check, dropped_links, half_day_warnings, hand_drawn_plans, layout, plan_warnings, postponed, settings_warnings
    from teach_me.vault.notes import Vault

    vault = Vault(vault_path)
    errors = check(vault)
    for error in errors:
        print(error)
    for exam in postponed(vault):
        print(f"{exam}: expected outcome or correction postponed (> [!todo])")
    from teach_me.vault.style import css_class_warnings

    from teach_me.vault.migrations import outdated

    warnings = ([outdated(vault_path)] if outdated(vault_path) else []) + plan_warnings(vault) + settings_warnings(vault) + half_day_warnings(vault) + dropped_links(vault) + hand_drawn_plans(vault) + css_class_warnings(vault) + layout(vault)
    for warning in warnings:
        print(f"warning: {warning}")
    print(f"{len(vault.notes)} notes checked, {len(errors)} failure(s), {len(warnings)} warning(s).")
    return 1 if errors else 0


def run_teacher_export(vault_path: Path, destination: Path, force: bool) -> int:
    from teach_me.vault.check import check
    from teach_me.vault.export import ExportError, export_teacher
    from teach_me.vault.notes import Vault

    try:
        result = export_teacher(vault_path, destination, force)
    except ExportError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{result.copied} files copied to {destination}, {result.left_out} steps not chosen left out, "
          f"{result.unlinked} links to them turned into text. The teacher's profile stays in their vault.")
    _plugins(result.plugins, destination)
    copy = Vault(destination)
    errors = check(copy)
    for error in errors:
        print(error)
    print(f"Teacher vault : {len(copy.notes)} notes checked, {len(errors)} failure(s).")
    return 1 if errors else 0


def run_export(vault_path: Path, destination: Path, force: bool, until_day: int | None = None) -> int:
    from teach_me.vault.check import check_links
    from teach_me.vault.export import ExportError, export
    from teach_me.vault.notes import Vault

    try:
        result = export(vault_path, destination, force, until_day)
    except ExportError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{result.copied} files copied to {destination}, {result.left_out} teacher notes left out, {result.unlinked} links to notes left out turned into text.")
    for course, day in result.released.items():
        print(f"{course}: given out up to day {day}" if day else f"{course}: no day given out yet, every step is planned")
    if result.held_back:
        print(f"{len(result.held_back)} quiz(zes) of the days to come, without their questions : {', '.join(result.held_back)}. "
              "Export again with --until-day <day> as the course goes.")
    _plugins(result.plugins, destination)
    student = Vault(destination)
    errors = check_links(student)
    for error in errors:
        print(error)
    print(f"Student vault : {len(student.notes)} notes checked, {len(errors)} failure(s).")
    return 1 if errors else 0


def run_migrate(vault_path: Path) -> int:
    from teach_me.vault import migrations

    if not vault_path.is_dir():
        print(f"{vault_path} is not a folder", file=sys.stderr)
        return 1
    result = migrations.migrate(vault_path)
    if result["from"] == result["to"]:
        print(f"Already at version {result['to']} : nothing to do.")
        return 0
    for change in result["changes"]:
        print(f"written : {change}")
    print(f"Migrated from version {result['from']} to {result['to']}. Backup : {result['backup']}. "
          "Reload the vault in Obsidian (`obsidian reload`, or close and open it) to see the changes.")
    return 0


def run_set(vault_path: Path, step: str, assignments: list[str]) -> int:
    from teach_me.vault.editing import EditError, set_step
    from teach_me.vault.notes import Vault

    try:
        note, values = set_step(Vault(vault_path), step, assignments)
    except EditError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{note.relative}: " + ", ".join(f"{key} = {'(removed)' if value is None else value}" for key, value in values.items()))
    return run_plan(vault_path, False)


def run_swap(vault_path: Path, first: str, second: str) -> int:
    from teach_me.vault.editing import EditError, swap
    from teach_me.vault.notes import Vault

    try:
        one, other = swap(Vault(vault_path), first, second)
    except EditError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{one.relative} and {other.relative} swapped their places in the plan.")
    return run_plan(vault_path, False)


def _plugins(copied: list[str], destination: Path) -> None:
    from teach_me import obsidian

    if copied:
        print(f"Community plugins copied along : {', '.join(copied)}. Obsidian asks to trust them the first time the vault opens.")
    for advice in obsidian.plugins_advice(destination):
        print(f"note: {advice}, in the teacher's vault before exporting, or in this one.")


def _outdated(vault_path: Path) -> None:
    from teach_me.vault.migrations import outdated

    message = outdated(vault_path)
    if message:
        print(f"warning: {message}")


def run_init(vault_path: Path, profile: str, scheme: str | None) -> int:
    from teach_me import obsidian

    new = not vault_path.is_dir() or next(vault_path.iterdir(), None) is None
    vault_path.mkdir(parents=True, exist_ok=True)
    try:
        changes = obsidian.apply(vault_path, profile, scheme)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    if profile == "teacher":
        from teach_me.vault import migrations
        from teach_me.vault.home import write_home

        from teach_me.vault.editing import write_templates

        changes += write_home(vault_path) + write_templates(vault_path)
        if new or not (vault_path / "courses").is_dir():
            migrations.write_version(vault_path, migrations.current_version())
        else:
            _outdated(vault_path)
    for change in changes:
        print(f"written : {change}")
    for advice in obsidian.plugins_advice(vault_path):
        print(f"note: {advice}.")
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
    export_parser = commands.add_parser("export", help="build the student vault, or with --teacher the teacher version : the course as chosen, teacher notes included")
    export_parser.add_argument("vault", type=Path)
    export_parser.add_argument("destination", type=Path)
    export_parser.add_argument("--force", action="store_true", help="replace the destination if it exists")
    export_parser.add_argument("--teacher", action="store_true", help="the teacher version : teacher blocks and notes kept, only the chosen steps, without the teacher's profile")
    export_parser.add_argument("--until-day", type=int, help="the last day given out to the students (default : the last of the course's dates already reached, else none)")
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
    migrate_parser = commands.add_parser("migrate", help="bring a vault written by an older teach-them to the current version (the notes are backed up first)")
    migrate_parser.add_argument("vault", type=Path)
    set_parser = commands.add_parser("set", help="place a step in the plan : status=chosen|proposed|dropped, day=, half_day=, order= (2.5 goes between 2 and 3), duration=, date= ; then rebuilds the plan")
    set_parser.add_argument("vault", type=Path)
    set_parser.add_argument("step", help="the file name of the step, or its title")
    set_parser.add_argument("assignments", nargs="+", metavar="key=value")
    swap_parser = commands.add_parser("swap", help="swap the places of two steps in the plan (day, half day, order, date) ; then rebuilds the plan")
    swap_parser.add_argument("vault", type=Path)
    swap_parser.add_argument("first")
    swap_parser.add_argument("second")
    args = parser.parse_args(argv)

    if args.command == "set":
        return run_set(args.vault, args.step, args.assignments)
    if args.command == "swap":
        return run_swap(args.vault, args.first, args.second)

    if args.command == "init":
        return run_init(args.vault, args.profile, args.scheme)
    if args.command == "scheme":
        return run_scheme(args.vault, args.scheme)
    if args.command == "migrate":
        return run_migrate(args.vault)

    if args.command == "plan":
        return run_plan(args.vault, args.check)
    if args.command == "hook":
        from teach_me.vault import hooks

        return hooks.record(agent=args.format) if args.event == "record" else hooks.stop(agent=args.format)
    if args.command == "check":
        return run_check(args.vault)
    if args.teacher:
        return run_teacher_export(args.vault, args.destination, args.force)
    return run_export(args.vault, args.destination, args.force, args.until_day)


if __name__ == "__main__":
    sys.exit(main())
