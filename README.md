# teach-me

<img src="assets/logo.png" alt="A puzzled bear at a laptop" width="160">

A plugin for Claude Code, Codex, the Antigravity CLI and OpenCode, with two skills :

- `teach-me` turns Claude into a teacher who remembers you : classes, quizzes, project deliverables and a report card, kept in your own Obsidian vault. Open `Home.md` in the vault to see where you are : your last steps, resources to look at and deliverables in progress, then your courses and projects; each course note shows its activity, its plan, its projects, its exams with the report card, and the log of its sessions; each project note shows the courses and skills that work on it, and what you built for it (Obsidian 1.9+ for the Bases views, 1.14+ for the resources board). The vault comes with its own look : a colour and a label for each kind of note, the bear on Home, in 4 colour schemes (`bear`, `forest`, `ocean`, `plum`), each light and dark, made of CSS snippets only so that any theme works; and its Obsidian settings (Home as home page, a few hotkeys, the colours of the graph), which never replace yours. The agent can install the Git, Homepage, Code Editor Shortcuts and Spaced Repetition plugins with the Obsidian command line (see [GETTING_STARTED.md](GETTING_STARTED.md#8-optional--obsidian-plugins)).
- `teach-them` turns Claude into the teaching partner of a teacher : it prepares a course for a group of students (classes, active learning activities, team project deliverables, exams with detailed corrections, tips for the teacher and practical helpers), written as an Obsidian vault.

| Path                       | Content                                                              |
| -------------------------- | -------------------------------------------------------------------- |
| `skills/teach-me/`         | The skill : teaching one student, through the MCP tools              |
| `skills/teach-them/`       | The skill : preparing a course for a teacher, written in the vault   |
| `skills/shared/`           | The references shared by the skills : pedagogy, course design, exams, diagrams, Obsidian markdown |
| `teach-me-mcp/`            | The MCP server : the memory of the teacher, stored in the vault      |
| `.claude-plugin/`          | The Claude Code plugin manifest and the marketplace that lists it    |
| `plugin.json`, `mcp.json`, `.agents/plugins/` | The Codex plugin ([Agent Plugins](https://agent-plugins.org/) format) and its marketplace |
| `.antigravity-plugin/`, `mcp_config.json`, `hooks.json` | The Antigravity plugin : its manifest, MCP server and `teach-them` hooks (`scripts/antigravity_hook.sh`) |
| `assets/logo.png`          | The logo, shown by Claude Code, Codex and Antigravity              |
| `GETTING_STARTED.md`       | The step by step install guide, for users who aren't developers |
| `scripts/setup_vault.py`   | Makes a vault usable in cloud sessions (see below)                   |
| `scripts/setup_opencode.py` | Adds the skills and the MCP server to OpenCode's config             |

## Install

New to terminals, agents or Obsidian ? Follow [GETTING_STARTED.md](GETTING_STARTED.md), the step by step guide for every system and agent. This section is the reference.

Requirements : [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs and runs the MCP server for you, and a folder for your vaults. The plugin works in Claude Code, Codex, the Antigravity CLI and OpenCode : the skills and the MCP server are the same, only the way to install them changes.

### Claude Code

```
/plugin marketplace add Gummyy/teach-me-plugin
/plugin install teach-me@gummyy
```

Claude Code asks for the folder of your vaults when the plugin is enabled (you can change it later in `/config`). It is the one setting of the plugin (the `TEACHME_VAULTS` environment variable of the MCP server), and everything lives under it :

```
<your vaults>/
├── teach-me/                  # one vault : every course you learn, behind a single Home.md
│   └── courses/<course>/
└── teach-them/
    ├── <course>/              # one self contained vault per course you prepare
    └── <another course>/
```

Open `teach-me`, or the folder of a course of `teach-them`, as a vault in Obsidian : each one is a vault of its own (and ideally a git repository of its own), the folder above them isn't. Then ask Claude to teach you something, or to prepare a course for your students. `teach-them` writes the notes itself : it puts each new course in a vault of its own under `teach-them/`, and finds the others there (give it another folder to work elsewhere). It needs an agent with the plugin installed, for its `teach-vault` checks; in a cloud session, it writes its notes in an untracked `_drafts/` folder of the vault, to move into place from your computer.

To update after new commits : `/plugin marketplace update gummyy`.

### Codex

```bash
codex plugin marketplace add Gummyy/teach-me-plugin
```

then, in Codex, open `/plugins` and install `teach-me` from the `gummyy` marketplace (or from the plugins page of the ChatGPT desktop app). Codex plugins can't ask for a setting : the first time, the model asks you for the folder of your vaults and writes it into `~/.config/teach-me/config.json` (`{"vaults": "/path/to/your/vaults"}`), which you can also write yourself. The `teach-them` checks run as hooks once you trusted them (`/hooks` in Codex, which warns at startup when hooks wait for a review); since the model can't tell whether you did, `teach-them` also runs `teach-vault check` itself in Codex. To update : `codex plugin marketplace upgrade gummyy`.

### Antigravity (CLI and app)

```bash
agy plugin install https://github.com/Gummyy/teach-me-plugin
```

The plugin is installed disabled, until you give the folder of your vaults : open `/plugin` in `agy` (or the Customizations panel of the app), set `TEACHME_VAULTS`, and enable it. The CLI and the Antigravity app share their plugins : install it once, use it in both. Antigravity's marketplaces are run by Google (`antigravity-plugins-official`, and `antigravity-plugins-partners` through a submission form) : until the plugin is listed there, install it from its GitHub URL as above. To update, install it again.

### OpenCode

OpenCode has no plugin marketplace, and its plugins are JavaScript packages : it reads the skills and the MCP server from its config instead. Clone this repository where it can stay, then add them to your global config (`~/.config/opencode/opencode.json`) :

```bash
git clone https://github.com/Gummyy/teach-me-plugin ~/teach-me-plugin
python ~/teach-me-plugin/scripts/setup_opencode.py /path/to/your/vaults
```

If your config has comments (`opencode.jsonc`), the script prints what to add instead of rewriting it. To update : `git pull` in the clone. OpenCode has no hooks for the plugin : `teach-them` runs `teach-vault check` itself.

## Develop

Load the plugin from your clone instead of installing it, so that your changes apply at the next start :

```bash
claude --plugin-dir /path/to/teach-me-plugin
```

Check the manifests with `claude plugin validate /path/to/teach-me-plugin`. The plugin's [hooks](hooks/hooks.json) serve `teach-them` : after a turn that edited a `teach-them` vault, they rebuild its plan and check it with `teach-vault` (they exit at once for any other file). The server has its own [README](teach-me-mcp/README.md) (tests, MCP Inspector).

## Cloud sessions and your phone

### What every agent needs

The vault lives on your computer, and the MCP server reads and writes it there. To follow a course from anywhere else, three things must hold, whatever the agent :

- **The vault is a git repository with a remote** (GitHub, GitLab, ...) that the other machine can clone, and every session pushes its changes back : otherwise they are lost with the machine, or never reach your computer. Keep that repository private.
- **The skill and the MCP server come with the vault** : cloud agents don't load your plugins, so the repository must carry them (for Claude Code, `scripts/setup_vault.py` below writes them).
- **The MCP server runs next to the vault** : it is a local program (`uv` installs and runs it). Agents that only connect to MCP servers hosted on the internet (ChatGPT and Gemini on the web or on a phone, claude.ai chats) can't use it, so `teach-me` can't save anything there.

`teach-them` needs the plugin itself, for its `teach-vault` checks : in a session without it, it writes its notes in an untracked `_drafts/` folder of the vault, to move into place from your computer.

To **read** your vault on your phone, install Obsidian there and sync the vault : the Git community plugin of Obsidian (with the remote above), Obsidian Sync, or any file sync. To **chat** with the teacher from your phone, use one of the agent specific ways below.

### By agent

| Agent | From your phone or the cloud | Works ? |
| --- | --- | --- |
| Claude Code | cloud sessions (claude.ai/code, the Code tab of the mobile app, **Cloud** in the Desktop app), on a vault prepared with `setup_vault.py` (below) | ✅ `teach-me`, `teach-them` in `_drafts/` |
| Claude Code | a session running on your computer, driven from the mobile app (Remote Control) : the plugin is loaded as usual | ✅ |
| Codex | Codex cloud (chatgpt.com/codex) : it reads the skills stored in a repository, but its docs say local MCP servers "may not be available" there, and plugins aren't loaded : without the server, `teach-me` can't save anything | ❓ untested |
| Antigravity | remote agents (antigravity.google.com) load none of your plugins, skills or local MCP servers | ❌ |
| OpenCode | it runs where you start it, with no cloud sessions of its own | ❌ |

### Claude Code cloud sessions

Cloud sessions clone **one** repository from GitHub and don't load plugins. So the repository of your `teach-me` vault carries what the session needs :

```bash
python scripts/setup_vault.py /path/to/your/vaults/teach-me
```

writes into the vault :

- `.claude/skills/teach-me/` and `.claude/skills/shared/` : a copy of the skill and of its shared references (run the script again after changing them)
- `.mcp.json` : the MCP server, installed from this repository with `uvx`, with the repository itself as its vault (`TEACH_ME_VAULT`, which names the `teach-me` vault directly, without a folder of vaults)
- `.claude/settings.json` + `.claude/hooks/sync_vault.sh` : at the end of each turn of a cloud session, commits the vault and pushes it to `main`, otherwise the session's changes would be lost with its machine
- `CLAUDE.md` : tells Claude what the vault is

Commit and push these files, then start a cloud session on the vault repository. This sets up `teach-me` only : `teach-them` needs the plugin, for its checks.

> [!Note] On your own computer
> When you open Claude Code **inside** the vault with the plugin installed, the skill and the server are loaded twice (plugin + vault). Decline the vault's `.mcp.json` server when Claude Code asks, or work from another folder.

## Desktop apps

| App | Works ? | How |
| --- | --- | --- |
| Codex in the ChatGPT desktop app | ✅ | the plugin, shared with the Codex CLI (on Windows, the app runs a native Codex, with `%USERPROFILE%\.codex` : install `uv` on Windows) |
| Antigravity app | ✅ | the plugin, shared with the Antigravity CLI |
| Claude Code in the Claude Desktop app | ✅ | the plugin, shared with the Claude Code CLI |

Only the CLIs were tested, on Linux : the apps, macOS and Windows should work the same way. On Windows, the desktop apps may run the `teach-them` hooks, written for bash, in PowerShell or cmd, where they would fail without a word : ask the agent to run `teach-vault check` at the end of the turn.

## License

[MIT](LICENSE) : use it, change it and share it freely.
