# Setting up the plugin and the vault

Read this when the user asks how to install or set up the plugin, when the `teach-me` tools are missing from the session or say that no folder is configured for the vaults, or when the user has no vault yet. Many users have never opened a terminal : guide them like a patient friend sitting next to them.

## The source of truth

The install steps live in two files at the root of the plugin, next to the `skills/` folder : [`GETTING_STARTED.md`](../../GETTING_STARTED.md), the step by step guide for each operating system and agent, and [`README.md`](../../README.md), the reference. Read the parts you need **before** guiding the user, and follow them rather than your memory : this reference only says how to guide, they say what to run.

- They describe the version installed, which is the one the user runs : stick to them.
- Updates : when you set things up, and whenever something documented fails, tell the user in one sentence that a newer version of the plugin may exist and how to update it in their agent (the *Update* lines of the README), and encourage them to. Read the latest version online (`https://github.com/Gummyy/teach-me-plugin/blob/main/GETTING_STARTED.md`) only when a documented step fails in a way that looks like a change of the plugin (a command, a file or a setting that doesn't exist).
- In a cloud session, the vault carries a copy of `GETTING_STARTED.md` (in `.claude/`, written by `setup_vault.py`) : nothing can be installed there, but the user can read it to set up their own computer.

## How to guide

1. **Find out where you are**, without asking what you can check yourself : the operating system (on Linux, `/proc/version` containing `microsoft` means WSL, inside Windows), the agent you run in, and whether you are on the user's computer or in a cloud session (no plugin, the vault cloned as the working directory).
2. **Check what is installed**, with commands that change nothing : `uv --version`, `git --version`, `gh --version`, `glab --version`, `obsidian version`. Whether the `teach-me` tools exist in your session tells you whether the server started. Run them yourself when you can run commands; otherwise, give them to the user one at a time.
3. **One step per message** : one thing to install or one command to run, what it does in one plain sentence, and what the user should see when it worked. Wait for their answer before the next step. When they paste an error, explain it simply and give the fix.
4. **Install only what is missing**, in this order : `uv`, Obsidian, the plugin, the vault (below), then the optional tools. Never reinstall what works.
5. **Restart** : after installing a program, the terminal must be reopened to find it, and the agent restarted to start the MCP server. Say so each time, it is the most common trap.
6. **Ask before running** anything that installs a program or changes a config of the user : say what it does, then run it when they agree. Prefer installs that need no administrator rights (`uv` and Obsidian install per user).

## Situations that need care

| Situation | What to do |
| --- | --- |
| **WSL** (Linux inside Windows) | Obsidian runs on Windows : the folder of the vaults must be a Windows folder, given to the agent as `/mnt/c/Users/<name>/...` (convert with `wslpath`). `uv` is installed inside WSL for an agent running in WSL. |
| **The desktop apps on Windows** (the Codex app, the Antigravity app) | they run a native Windows agent : `uv` must be installed on Windows, not in WSL, and the `teach-them` checks, written for bash, may not run : run `teach-vault check` at the end of each turn. |
| **macOS, Windows** | the plugin was tested on Linux only : it should run. When something fails there, say so, and suggest reporting it on the GitHub repository. |
| **A school or company computer** | no administrator rights : the per user installs of `uv` and Obsidian usually work; a blocked `winget` or `brew` has a download link fallback in the guide. |
| **A cloud session, the mobile app, claude.ai** | nothing to install : the vault must already be set up for cloud sessions (see the README, *Cloud sessions and your phone*). Help with what can be done there, and leave the installs for a session on the computer. |
| **The `teach-me` tools are missing** | the plugin isn't installed or enabled, `uv` is missing, or the folder of the vaults isn't configured (Antigravity keeps the plugin disabled until then) : check in that order. |
| **Several vaults** | the `teach-me` vault (a student's memory, every course they learn) and the `teach-them` vaults (one per course a teacher prepares) are always different folders, all under the folder of the vaults. Obsidian opens each of them as a vault, never the folder above them. |
| **A vault from before the vaults had a common folder** (a tool says the folder given is a `teach-me` vault itself; or a teacher's vault lives elsewhere) | nothing is lost. With the user's agreement, and Obsidian closed : choose a folder for the vaults with them, move the old vault into it as `teach-me` (a teacher's vault as `teach-them/<course>`), give the new folder to the plugin (below), then ask them to open the moved folder as a vault. A vault that is a git repository keeps its history and its remote when moved. |

## Creating the vaults

The plugin has one setting : the folder of the user's vaults. Everything lives under it, for a student, a teacher, or someone who is both :

```
<vaults>/
├── teach-me/                 one vault : every course the user learns, behind a single Home.md
└── teach-them/
    ├── <course>/             one self contained vault per course the user prepares for their students
    └── <another course>/
```

When the user has no vault, nor a folder where they want them :

1. Propose a folder in their documents, and let them choose another : `~/Documents/teach-me-vaults`; on WSL, `/mnt/c/Users/<name>/Documents/teach-me-vaults`.
2. Give it to the plugin, the way their agent expects it (see the README) : the setting asked by Claude Code when the plugin is enabled (`/config` later), `{"vaults": "<folder>"}` in `~/.config/teach-me/config.json` for Codex and OpenCode (write it yourself), `TEACHME_VAULTS` in `/plugin` for Antigravity. The `list_vaults` tool then tells where each vault is.
3. The `teach-me` server creates `<vaults>/teach-me` at the first tool call, with the Obsidian settings of teach-me (see [the look of the vault](#the-look-of-the-vault)). For a course of `teach-them`, run `teach-vault init <vaults>/teach-them/<course>` (see [the vault scripts](../teach-them/references/vault_layout.md#the-vault-scripts)) before writing the first note.
4. Ask the user to open the vault itself in Obsidian (`teach-me`, or the folder of the course, not the folder above them) : **Open folder as vault** (in the vault switcher, at the bottom left of Obsidian, or on its start screen), then the folder. Don't register it in Obsidian's own settings yourself : where they are depends on how Obsidian was installed. The command line can't open a vault Obsidian doesn't know yet.

## The look of the vault

The plugin gives its vaults Obsidian settings of their own : Bases and the other core plugins they need, `Home.md` as bookmark and home page (for a teacher, the views of their courses : the plan, the extras to pick and the dropped steps, where a `status` changes in a cell, the exams, the day notes), a few free hotkeys (Ctrl/Cmd+Shift+H : Home, +G : the right sidebar, with on top the local graph of the note in the colours of the scheme, +I : the properties, +S : start the slides, for a teacher; Ctrl/Cmd+/ : the source of the note; Alt+↑/↓ : move the line; Ctrl/Cmd+\\ : split the note, then Ctrl/Cmd+1 and +2 : the left and the right one; with **Code Editor Shortcuts**, below, Ctrl/Cmd+Shift+↑/↓ : the previous and the next heading, and the shortcuts of VS Code), the colours of the graph by kind of note, a mobile toolbar, and the teach-me look : a label, a colour and a band under the title of each kind of note, links in the colour of the kind of note they lead to, the bear on Home. The look comes from CSS snippets only, no theme : it works with any theme the user picks.

- A **new vault** gets them at once. A vault the user **already has** gets them only when they agree : `teach-me` asks once, when `start_session` says so (`setup_obsidian`); for `teach-them`, ask before running `teach-vault init` on it. The user's own settings are always kept : only what is missing is added.
- **4 colour schemes** of two colours each (the title and sections of a note in its colour, the subsections and hints in the second one; a link in the colour of the kind of note it leads to, in the notes and in the views), each with a light and a dark version, every colour readable as text : `bear` (the default : the caramel of the teach-me bear and the slate blue of its laptop, on a warm paper, soft on the eyes for long reading), `forest` (green and ochre), `ocean` (blue and coral) and `plum` (plum and teal). The notes take 80 % of the width of the pane on a computer, and the pictures, videos and diagrams are centred. To change them : `setup_obsidian(scheme=...)` in `teach-me`, `teach-vault scheme <vault> <scheme>` in `teach-them`; or, in Obsidian, Settings → Appearance → CSS snippets, with one `teach-me-scheme-…` enabled at a time (the graph keeps the colours of the scheme set by the agent).
- **The local graph** of a note shows its colours only in the right sidebar : Obsidian keeps no colour groups for a local graph opened with *Open local graph*. A new vault has it there from the start. In a vault Obsidian already opened (an existing vault, or after a change of scheme), add it, or give it the new colours, with this script, the only other code you send to `eval` :

  ```bash
  obsidian vault="<name>" eval code="const groups=app.internalPlugins.plugins.graph.instance.options.colorGroups||[];const leaf=app.workspace.getLeavesOfType('localgraph').find(l=>l.getRoot()===app.workspace.rightSplit)||app.workspace.getRightLeaf(true);const state=leaf.view.getViewType()==='localgraph'?leaf.view.getState():{};leaf.setViewState({type:'localgraph',state:{...state,options:{...(state.options||{}),colorGroups:groups}}}).then(()=>app.workspace.revealLeaf(leaf));'local graph'"
  ```
- Obsidian reads its settings when it opens the vault : after a change, run `obsidian vault="<name>" reload` when the command line answers, otherwise ask the user to close and open the vault.

## Community plugins

Four community plugins make the vault better. Without the first three, some shortcuts of the vault do nothing (Ctrl/Cmd+Shift+H opens Home through **Homepage**) : offer them when you set up a vault, and when the user says a shortcut doesn't work. Install them with the Obsidian command line whenever it answers, by hand otherwise (Settings → Community plugins → Browse, then *Install* and *Enable*) :

| Plugin | id | When | What it brings |
| --- | --- | --- | --- |
| **Git** | `obsidian-git` | by default, when `git` is installed and configured on the computer (`git config user.name` answers), even without a remote | commits the vault 5 minutes after the last change; with a remote, also pulls when Obsidian starts and every 3 minutes, and pushes after each commit : the history of every change, and the sync with the cloud sessions and the other devices. Without a remote, its pulls and pushes are off : they would ask for a remote again and again, in a window that takes the focus |
| **Homepage** | `homepage` | always proposed | opens Home when the vault opens, on the computer and on the phone |
| **Code Editor Shortcuts** | `obsidian-editor-shortcuts` | always proposed | the shortcuts of VS Code, to write notes and code : Ctrl/Cmd+D selects the word, then its next occurrence; Alt+Shift+↑/↓ copies the line up or down; Ctrl/Cmd+Shift+K deletes it, Ctrl/Cmd+L selects it; and Ctrl/Cmd+Shift+↑/↓ goes to the previous or the next heading. Ctrl/Cmd+D and +L replace Obsidian's *Delete paragraph* and *Toggle checkbox status* (still on the toolbar of the phone) |
| **Spaced Repetition** | `obsidian-spaced-repetition` | proposed to a student once, as an option | reviews flashcards the student writes in the `✏️ My notes` of a class : a line `#flashcards/<course>`, then one card per line, `question::answer`. Never write cards in the notes yourself |

With the command line :

1. Community plugins run code that isn't Obsidian's : Obsidian keeps them off (*restricted mode*) until the user turns them on. Say so in one sentence and ask before going on, every time.
2. `obsidian vault="<name>" plugins:restrict off` (Obsidian reloads the vault), then `obsidian vault="<name>" plugin:install id=<id> enable` for each plugin.
3. Installing a plugin sets aside any settings written before it : write them now, with `setup_obsidian()` (`teach-me`) or `teach-vault init <vault>` (`teach-them`), then `obsidian vault="<name>" plugin:reload id=<id>` for `obsidian-git` and `homepage`, and `obsidian vault="<name>" reload` for `obsidian-editor-shortcuts` (its hotkeys).
4. Check with `obsidian vault="<name>" plugins:enabled filter=community`.

## Git and a remote

A vault in git keeps the history of every change, and a remote copy of it lets the user work from several devices, from cloud sessions and from their phone.

1. When the vault isn't a git repository and `git` is installed, make it one (say so in one sentence) : `git init`, then a first commit. The `.gitignore` is already there, written with the Obsidian settings (the open tabs of each device, the trash, the drafts of cloud sessions and the lock of the server stay out). Then install the **Git** plugin (above).
2. Ask whether they have a GitHub or a GitLab account :
   - **GitHub** : use it. With `gh` : `gh auth login`, then `gh repo create <name> --private --source <vault> --push`; otherwise, create an empty **private** repository on github.com and follow the commands it shows. Cloud sessions of Claude Code clone from GitHub only : then follow the README, *Cloud sessions and your phone*.
   - **No GitHub but GitLab** : use it, the same way (`glab auth login`, then `glab repo create <name> --private`, or the website). Cloud sessions won't reach it.
   - **Neither** : tell them, in one or two sentences, that the vault then lives on this computer only : no other device, no cloud session, until they add a remote, which they can do any time by asking you. Don't push them to create an account now.
3. Always **private** : the vault holds their progress and their notes.
   Once the remote is added and the first push done (`gh repo create … --push` sets the upstream branch), turn on the pulls and pushes of the Git plugin : `setup_obsidian()` (`teach-me`) or `teach-vault init <vault>` (`teach-them`), then `obsidian vault="<name>" plugin:reload id=obsidian-git`. The same when a remote is removed.
4. **On the phone**, suggest the same Git plugin, in Obsidian for Android or iOS. Its own documentation calls its mobile version unstable : only when the user reports trouble with it, present the free alternatives (a community plugin syncing through the GitHub API, such as *Hybrid Git Sync*, or a file sync app they already use). Never propose a paid service.

## Optional tools

Say what each one brings, offer it once, and never block on it.

- **obsidian-skills** (`kepano/obsidian-skills`) : teaches the agent Obsidian's markdown, bases and canvases, so the notes look better. Install it as its README says for the user's agent.
- **The Obsidian command line** (Obsidian 1.12 and later : Settings → General → *Command line interface*, then follow the steps it shows) : installs the community plugins above for the user, lets `teach-me` show a notice in Obsidian when a new class, quiz, deliverable or resource is ready, and tell the student when their vault isn't open in Obsidian. Check it with `obsidian version` : when Obsidian is closed, it fails with *The CLI is unable to find Obsidian*, and it can't start Obsidian itself. Offer to turn it on whenever it is missing on the user's computer.
