# Vault layout

There are no tools for this vault : you write the notes yourself, following this layout, in Obsidian Flavored Markdown. Load the session's skill about Obsidian Markdown and the skills about the user's own vaults or note conventions first; the others (bases, canvas, ...) only when you write that kind of file (see [Writing in an Obsidian vault](../SKILL.md#writing-in-an-obsidian-vault)).

## Which vault

Each course has a vault of its own, self contained : a folder of `teach-them/`, in the folder of the teacher's vaults, next to the `teach-me` vault of the courses they learn themselves.

```
<vaults>/teach-them/<course>/        (the vault of a course : everything below)
<vaults>/teach-them/<another>/       (the vault of another course)
<vaults>/teach-me/                   (not yours : the teacher's own learning, kept by the teach-me tools)
```

Find the vault in this order, once per conversation :

1. The folder the teacher names, wherever it is.
2. The working directory, or one of its subfolders, when it is an Obsidian vault (it has a `.obsidian/` folder, e.g. `course/` inside a git repository) holding a `courses/` folder written by this skill.
3. Call the `list_vaults` tool of the `teach-me` server. Its `teacher_vaults` are the vaults the teacher already has, with their courses : continue in the one of the course they talk about (ask when it isn't clear). For a new course, the vault is `<teach_them>/<slug of the course>` : say where in one sentence, run `teach-vault init` on it, and ask the teacher to open that folder as a vault in Obsidian.
4. When the tool is missing, or returns no `vaults` folder, ask the teacher for the folder, and remember it in the conversation.

Every path of this layout is relative to that vault. Never write into a `teach-me` vault (it has a `users/` folder) : it is the memory of a student, managed by the `teach-me` tools.

## Folders and files

```
Home.md                                          (the teacher's home : written by teach-vault init, its views kept up to date by teach-vault plan)
bases/teacher.base                               (the views of Home.md, written by teach-vault)
teacher.md                                       (the teacher profile)
projects/project-<project>.md
skills/skill-<skill>.md
courses/<course>/course-<course>.md
courses/<course>/classes/class-<slug>.md
courses/<course>/activities/activity-<slug>.md
courses/<course>/autonomy/autonomy-<slug>.md
courses/<course>/exams/quiz-<slug>.md
courses/<course>/exams/deliverable-<slug>.md
courses/<course>/exams/presentation-<slug>.md
courses/<course>/instructions/instructions-<slug>.md
courses/<course>/helpers/helper-<slug>.md
courses/<course>/helpers/<slug>/...              (the files of a helper : code, data, templates)
```

- A slug is lowercase ASCII words separated by `-`, at most 50 characters, e.g. `sql-joins-in-a-nutshell`.
- Obsidian finds a note by its file name, wherever it is : the prefix keeps file names unique in the whole vault, so **check that the file name is free** before writing a new note, and add a short suffix when it isn't.
- Link notes with wikilinks, without the folder : `[[class-sql-joins-in-a-nutshell|SQL joins in a nutshell]]`.
- Never delete a note the teacher may have edited : set its `status` to `dropped` instead.

## Properties

Every note starts with a YAML frontmatter. Quote the wikilinks. For the dates, use the vault's own date properties and format when it has some (e.g. `creation_time`, `YYYY-MM-DD HH:mm`), otherwise `created_at` and `updated_at`, as `YYYY-MM-DDTHH:mm`. Every property is flat (no nested values) : Obsidian's property panel shows a nested one as raw JSON.

| Property | Notes | Value |
| --- | --- | --- |
| `type` | all | `teacher`, `course`, `project`, `skill`, `class`, `activity`, `quiz`, `autonomy`, `deliverable`, `presentation`, `instructions` or `helper` |
| `course` | all but the teacher profile, projects and skills | `"[[course-<course>]]"` |
| `created_at`, `updated_at` | all | dates (or the vault's own date properties) |
| `description` | steps, helpers | one sentence, shown in the plan and the extra activities |
| `section` | skills | the section of the skill, as in the course note, e.g. `"1 · Simple Select queries"` |
| `skills` | steps, helpers | list of `"[[skill-<skill>]]"` |
| `day` | steps, day notes of the teacher | `1` to `10`, the day it happens (or fits best, for an extra activity) |
| `half_day` | steps | `morning`, `afternoon`, or `day` for a step that fills the whole day |
| `order` | steps | `1`, `2`, ... : the position of the step in its half day. Any number works : `2.5` goes between 2 and 3, `0` first, and a step without one goes last ; `teach-vault plan` numbers the chosen steps of each half day 1, 2, 3 again |
| `date` | steps | `YYYY-MM-DD`, only for a step that doesn't happen on the date the course's `dates` give its day (the plan shows those dates) |
| `duration` | steps | minutes, e.g. `45` |
| `importance` | steps | `core` or `optional` |
| `status` | steps, helpers | `proposed`, `chosen` or `dropped` ; a step without one is chosen |
| `cssclasses` | all | `[teach-me, teach-me-<type>]`, e.g. `[teach-me, teach-me-activity]` : the look of the note (`teach-vault plan` adds them when they are missing) |
| `audience` | all | `student` or `teacher` : who may see the note (see [What the students see](#what-the-students-see)) |
| `difficulty` | deliverables | `guided`, `standard` or `autonomous` (see [the exams reference](../../shared/exams.md#deliverables)) |
| `projects` | course, deliverables, presentation | list of `"[[project-<project>]]"` |
| `students`, `team_size`, `students_level` | course | the group : e.g. `20`, `4`, `beginner`, `intermediate` or `advanced` |
| `half_day_hours`, `activity_half_days`, `autonomy_half_days` | course | the calendar : e.g. `3`, `12`, `8` |
| `deliverables` | course | the number of deliverables, e.g. `3` |
| `dates` | course | the list of the days, `YYYY-MM-DD`, once known |

A step is a class, an activity, a quiz, an autonomy, a deliverable or a presentation. The steps you put in the plan are `chosen`, the extra activities are `proposed`, and helpers are `chosen` from the start. The teacher drops what they don't want (`dropped`) and picks an extra by setting it to `chosen`. You set `chosen` yourself only when the teacher validated it in the conversation.

## What the students see

Every note says who may see it with its `audience` property. A student note keeps the parts for the teacher between two lines, `%% teacher:start %%` and `%% teacher:end %%`, each alone on its line (indented inside a list item if needed) : Obsidian hides these two comments in reading view, not what is between them, and the student version of the course leaves the block out. `teach-vault check` fails on a marker inside a sentence or misspelt, a block opened inside another one, and a block never closed; `teach-vault export` refuses to run until they are fixed.

| Object | The students see |
| --- | --- |
| Course | the note, without its teacher blocks |
| Project, skill, autonomy | the whole note |
| Class | the content and the diagrams; the expected answers, the surprise and the notes for the teacher go in teacher blocks |
| Activity | the instructions for the students; the run sheet, the debrief and the rest go in a teacher block |
| Quiz | the instructions, handed out on the day; the 3 other sections go in a teacher block |
| Deliverable, presentation | the instructions, with the criteria of a deliverable; the 3 other sections go in a teacher block |
| Instructions, teacher profile | nothing : `audience: teacher` |
| Helper | as each one says, with its `audience` |

A student note links to a teacher note only inside a teacher block.

## The course note

`course-<course>.md` is the entry point of the teacher :

1. **Context** : the subject, the group (level, what they know, equipment), the settings of the group and the calendar.
2. **Projects** : links to the project notes and the deliverables, with their day.
3. **Skills** : the skills coverage table, generated between `%% skills:start %%` and `%% skills:end %%` : every skill note, grouped by its `section`, with the steps that teach it and the exams that evaluate it.
4. **Plan** : the flowchart of the plan, generated between `%% flowchart:start %%` and `%% flowchart:end %%` (the chosen steps in order, the extras dotted; never a flowchart drawn by hand, which `check` warns about and the exports leave out), then the table of the `chosen` steps, half day by half day, generated between `%% plan:start %%` and `%% plan:end %%`.
5. **Extra activities** : the table of the `proposed` activities, to pick from, generated between `%% extras:start %%` and `%% extras:end %%`, then the **dropped steps**, to pick again, between `%% dropped:start %%` and `%% dropped:end %%`.
6. **Instructions and helpers** : links to them, the instructions inside a teacher block.

Write the markers, each on its own line, and leave the blocks empty. A day note of the teacher (`type: instructions` with a `day`) starts with the steps of its day, between `%% day:start %%` and `%% day:end %%`. In every case, `teach-vault plan` fills them from the properties of the notes (see [the vault scripts](#the-vault-scripts)). Never edit a generated table by hand, change the properties of the notes instead.

## The vault scripts

The `teach-vault` command of this plugin works on a vault given as its argument. `<plugin>` is the root of the plugin, the folder holding `teach-me-mcp/` two levels above this skill's `SKILL.md` (`${CLAUDE_PLUGIN_ROOT}` in Claude Code) :

```bash
uv run --quiet --project "<plugin>/teach-me-mcp" teach-vault plan <vault>                 # rebuild the generated tables
uv run --quiet --project "<plugin>/teach-me-mcp" teach-vault set <vault> <step> status=chosen day=3 half_day=morning order=2.5 duration=45 # place a step, then rebuild
uv run --quiet --project "<plugin>/teach-me-mcp" teach-vault swap <vault> <step> <step>   # swap the places of two steps (day, half day, order, date), then rebuild
uv run --quiet --project "<plugin>/teach-me-mcp" teach-vault check <vault>                # what fails : teacher blocks, links, skills evaluated, recalls, exam sections, teacher links ; warnings on the rhythm, the half days, the settings and the links to dropped steps
uv run --quiet --project "<plugin>/teach-me-mcp" teach-vault export <vault> <destination> [--until-day N] # the student version, then its links checked
uv run --quiet --project "<plugin>/teach-me-mcp" teach-vault export <vault> <destination> --teacher # the teacher version : the course as chosen, then checked
uv run --quiet --project "<plugin>/teach-me-mcp" teach-vault init <vault>                 # the Obsidian settings and the look of the vault (keeps the teacher's own settings)
uv run --quiet --project "<plugin>/teach-me-mcp" teach-vault scheme <vault> <scheme>      # its colours : bear, forest, ocean or plum
uv run --quiet --project "<plugin>/teach-me-mcp" teach-vault migrate <vault>              # a vault written by an older teach-them, brought to the current version (backed up first)
```

When the plugin's folder can't be written to (`uv` fails to create its environment there), run the same commands with `uvx --quiet --from "git+https://github.com/Gummyy/teach-me-plugin#subdirectory=teach-me-mcp" teach-vault` instead of `uv run ... teach-vault`.

- **At the end of each turn** : where the plugin's hooks run, they run `plan` then `check` on a vault you edited, so you don't run them yourself; elsewhere, run them yourself (see [where you run](../SKILL.md#where-you-run)).
- **Continuing a course** : run `plan` before reading the course note, since the hooks don't see the teacher's own edits in Obsidian. When `plan` or `check` says the vault is at an older version of teach-them, tell the teacher in one sentence, run `migrate`, and ask them to reload the vault in Obsidian.
- **The student version** : run `export` when the teacher asks for it, into a folder the teacher names, never inside the teacher's vault. It is laid out like a `teach-me` vault, so the students can keep learning with `teach-me` in it :
  - `Home.md` and the bases of `teach-me`, the settings of a `teach-me` vault (not the teacher's hotkeys) in the colours of the teacher's vault, and `.teach-me/version`;
  - the community plugins installed in the teacher's vault that the shortcuts need (Homepage, Code Editor Shortcuts) and Spaced Repetition, their code only : Obsidian asks the students to trust them the first time the vault opens. Not Git, which belongs to the teacher's repository;
  - only the chosen steps (the extras and the dropped steps stay with the teacher), each with a `title`, its position in the plan as `order`, a progress `status` the student moves on (`planned`, `new` or `assigned`, then `read` or `done`), `source: teach-them`, and a *My notes* section;
  - in the course note, the views of the course (next steps, plan, deliverables) under its title, instead of the plan and the extras, and the sections left empty removed;
  - the steps of the days to come are `planned`, and their quizzes hold no question yet. The days given out are those of the course's `dates` already reached, or up to `--until-day N` : export again, into the same folder with `--force`, as the course goes. A new export replaces the folder, the students' progress included. A student who wants to keep learning on their own with `teach-me` adopts the course (`adopt_course`, in the exported vault or in their own `teach-me` vault) : it then becomes one of their courses, which `teach-me` manages and expands.
- **The teacher version** : run `export --teacher` when the teacher wants to hand the course to another teacher, or to keep the course as it runs apart from their drafts. It keeps the teacher blocks and the teacher notes (day notes, corrections, grading sheets), but only the chosen steps : the extras and the dropped steps are left out with their sections of the course note, the links to them become text, and the flowchart of the plan shows the chosen steps only. The teacher's profile (`teacher.md`) stays in their vault; the copy gets the teacher settings, its own `Home.md`, the templates and the current version, and is checked like any teacher vault.
- **Changing the plan** : the teacher changes the properties of the steps in Obsidian (in the cells of the views of `Home.md`, or in a note), or asks you. Use `set` and `swap` rather than editing the frontmatter by hand : they check the values and rebuild the tables. To pick an extra, `set <step> status=chosen` (and its `day`, `half_day`, `order` when it goes elsewhere); to drop a step, `status=dropped`; to insert a step between two others, an `order` between theirs. When the teacher finds a step longer or shorter than planned, change its `duration` : `check` then warns about the half days too full or too empty, and never blocks.
- **The teacher's own steps** : an activity, a visit, a guest the plugin didn't propose is a step note like the others, in the folder of its kind. `templates/` holds one template per kind of step (written by `init`, ignored by `check` and the export) : in Obsidian, the teacher creates a note and runs *Templates : Insert template*, then fills `course`, `day`, `half_day` and `order`. Write the notes of the teacher's own steps the same way when they ask you, and keep what they wrote.
- **The shortcuts** : Ctrl/Cmd+Shift+H (Home) and the shortcuts of VS Code only work once the Homepage and Code Editor Shortcuts community plugins are installed : Obsidian ignores the shortcut of a command it doesn't know. `init` and `export` say when they are missing : install them in the teacher's vault (see [the setup reference](../../shared/setup.md#community-plugins)) before the first export, so that the students get them too.
- **A new vault** : run `init` once, before writing the first note : it writes the Obsidian settings, `Guide.md` (how to prepare, pick, export and run a course with the vault, for the teacher : point a teacher new to the vault to it) and `Home.md`, the teacher's entry point, with the views of `bases/teacher.base` (the courses, the plan, the extras and the dropped steps, the exams, the day notes, the helpers). On a vault the teacher already uses, only when they agree (see [the setup reference](../../shared/setup.md#the-look-of-the-vault)). Never write in the views of `Home.md` : write below them, in its *My notes* section.
