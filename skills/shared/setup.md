# Setting up the plugin and the vault

Read this when the user asks how to install or set up the plugin, when the `teach-me` tools are missing from the session or say that no vault is configured, or when the user has no vault yet. Many users have never opened a terminal : guide them like a patient friend sitting next to them.

## The source of truth

The install steps live in two files at the root of the plugin, next to the `skills/` folder : [`GETTING_STARTED.md`](../../GETTING_STARTED.md), the step by step guide for each operating system and agent, and [`README.md`](../../README.md), the reference. Read the parts you need **before** guiding the user, and follow them rather than your memory : this reference only says how to guide, they say what to run.

- They describe the version installed, which is the one the user runs : stick to them.
- Updates : when you set things up, and whenever something documented fails, tell the user in one sentence that a newer version of the plugin may exist and how to update it in their agent (the *Update* lines of the README), and encourage them to. Read the latest version online (`https://github.com/Gummyy/teach-me-plugin/blob/main/GETTING_STARTED.md`) only when a documented step fails in a way that looks like a change of the plugin (a command, a file or a setting that doesn't exist).
- When the plugin's files aren't there (a copy of the skill in a vault, for cloud sessions) : nothing can be installed in a cloud session anyway, point the user to the guide online for their own computer.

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
| **WSL** (Linux inside Windows) | Obsidian runs on Windows : the vault must be a Windows folder, given to the agent as `/mnt/c/Users/<name>/...` (convert with `wslpath`). `uv` is installed inside WSL for an agent running in WSL. |
| **The desktop apps on Windows** (the Codex app, the Antigravity app) | they run a native Windows agent : `uv` must be installed on Windows, not in WSL, and the `teach-them` checks, written for bash, may not run : run `teach-vault check` at the end of each turn. |
| **macOS, Windows** | the plugin was tested on Linux only : it should run. When something fails there, say so, and suggest reporting it on the GitHub repository. |
| **A school or company computer** | no administrator rights : the per user installs of `uv` and Obsidian usually work; a blocked `winget` or `brew` has a download link fallback in the guide. |
| **A cloud session, the mobile app, claude.ai** | nothing to install : the vault must already be set up for cloud sessions (see the README, *Cloud sessions and your phone*). Help with what can be done there, and leave the installs for a session on the computer. |
| **The `teach-me` tools are missing** | the plugin isn't installed or enabled, `uv` is missing, or the vault isn't configured (Antigravity keeps the plugin disabled until then) : check in that order. |
| **Two vaults** | a `teach-me` vault (a student's memory) and a `teach-them` vault (a teacher's courses) are always two different folders. |

## Creating the vault

When the user has no vault, nor a folder where they want it :

1. Propose a folder in their documents, and let them choose another : `~/Documents/teach-me` (or `teach-them` for a teacher's courses); on WSL, `/mnt/c/Users/<name>/Documents/teach-me`.
2. Give it to the plugin, the way their agent expects it (see the README) : the setting asked by Claude Code when the plugin is enabled (`/config` later), `{"vault": "<folder>"}` in `~/.config/teach-me/config.json` for Codex and OpenCode (write it yourself), `TEACH_ME_VAULT` in `/plugin` for Antigravity. For a `teach-them` vault, just remember the folder.
3. The `teach-me` server creates the folder, and its `.obsidian/` folder that makes it a vault, at the first tool call. For a `teach-them` vault, create both yourself.
4. Ask the user to open it in Obsidian : **Open folder as vault** (in the vault switcher, at the bottom left of Obsidian, or on its start screen), then the folder. Don't register it in Obsidian's own settings yourself : where they are depends on how Obsidian was installed.

## Git and a remote

A vault in git keeps the history of every change, and a remote copy of it lets the user work from several devices, from cloud sessions and from their phone.

1. When the vault isn't a git repository and `git` is installed, offer to make it one : `git init`, a `.gitignore` holding `.obsidian/workspace*.json`, `.trash/` and `_drafts/`, and a first commit.
2. Ask whether they have a GitHub or a GitLab account :
   - **GitHub** : use it. With `gh` : `gh auth login`, then `gh repo create <name> --private --source <vault> --push`; otherwise, create an empty **private** repository on github.com and follow the commands it shows. Cloud sessions of Claude Code clone from GitHub only : then follow the README, *Cloud sessions and your phone*.
   - **No GitHub but GitLab** : use it, the same way (`glab auth login`, then `glab repo create <name> --private`, or the website). Cloud sessions won't reach it.
   - **Neither** : tell them, in one or two sentences, that the vault then lives on this computer only : no other device, no cloud session, until they add a remote, which they can do any time by asking you. Don't push them to create an account now.
3. Always **private** : the vault holds their progress and their notes.
4. To sync from Obsidian itself, suggest the **Git** community plugin (Settings → Community plugins → Browse → "Git"), which commits and pushes on a schedule. It is optional.

## Optional tools

Say what each one brings, offer it once, and never block on it.

- **obsidian-skills** (`kepano/obsidian-skills`) : teaches the agent Obsidian's markdown, bases and canvases, so the notes look better. Install it as its README says for the user's agent.
- **The Obsidian command line** (Obsidian 1.12 and later : Settings → General → *Command line interface*, then follow the steps it shows) : lets `teach-me` show a notice in Obsidian when a new class, quiz, deliverable or resource is ready, and tell the student when their vault isn't open in Obsidian. Check it with `obsidian version`.
