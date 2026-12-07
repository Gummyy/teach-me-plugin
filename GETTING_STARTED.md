# Getting started

This guide installs `teach-me` on your computer, step by step, even if you have never used a terminal. It takes about 15 minutes. The [README](README.md) has the details for developers.

> [!Tip] Let the agent help you
> Once your agent is installed (step 3), you can ask it : *"help me set up teach-me"*. It reads this guide and does the steps with you, one at a time.

## What you will install

| What | Why |
| --- | --- |
| An AI agent : Claude Code, Codex, the Antigravity CLI or OpenCode | the teacher you talk to |
| [uv](https://docs.astral.sh/uv/) | runs the memory of the teacher (its MCP server) : you never use it yourself |
| [Obsidian](https://obsidian.md) | shows your courses, classes, quizzes and report card |
| the `teach-me` plugin | the teacher's skills and memory, added to your agent |
| *optional* : git and a GitHub or GitLab account | to keep the history of your vault and to use it from several devices |
| *optional* : 4 Obsidian plugins | Git, Homepage, Code Editor Shortcuts and Spaced Repetition (step 8) |

The plugin was tested on Linux. It should run on macOS and Windows the same way : if something fails there, please [open an issue](https://github.com/Gummyy/teach-me-plugin/issues).

## 1. Open a terminal

A terminal is a window where you type commands. Paste a command, press Enter, and read what it answers.

- **Windows** : press the Windows key, type `PowerShell`, and open **Windows PowerShell**. If you already use WSL (Ubuntu inside Windows), see [Windows with WSL](#windows-with-wsl) first.
- **macOS** : press `Cmd + Space`, type `Terminal`, and press Enter.
- **Linux** : press `Ctrl + Alt + T`, or open *Terminal* from your applications.

> [!Important] After each install, open a new terminal
> A terminal that was already open doesn't see the programs installed after it. Close it and open a new one before the next step.

## 2. Install uv

| System | Command |
| --- | --- |
| Windows | `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` |
| macOS, Linux, WSL | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |

Then, in a new terminal, `uv --version` should answer something like `uv 0.9.0`. No administrator rights are needed. Other ways (`winget`, Homebrew, ...) are on [uv's install page](https://docs.astral.sh/uv/getting-started/installation/).

## 3. Install your agent

Pick one, and follow its install page : it needs an account with the company that makes it.

| Agent | Install page |
| --- | --- |
| Claude Code | [code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup) |
| Codex | [developers.openai.com/codex/cli](https://developers.openai.com/codex/cli) |
| Antigravity | [antigravity.google](https://antigravity.google) |
| OpenCode | [opencode.ai/docs](https://opencode.ai/docs) |

## 4. Install Obsidian

Download it from [obsidian.md/download](https://obsidian.md/download) and install it like any other program, or :

| System | Command |
| --- | --- |
| Windows | `winget install -e --id Obsidian.Obsidian` |
| macOS (with Homebrew) | `brew install --cask obsidian` |
| Linux | the AppImage, `.deb` or Flatpak of the download page (`flatpak install flathub md.obsidian.Obsidian`) |

## 5. Install the plugin

In your agent :

| Agent | What to do |
| --- | --- |
| Claude Code | type `/plugin marketplace add Gummyy/teach-me-plugin`, then `/plugin install teach-me@gummyy` |
| Codex | in the terminal, `codex plugin marketplace add Gummyy/teach-me-plugin`; then in Codex, open `/plugins` and install `teach-me` |
| Antigravity | in the terminal, `agy plugin install https://github.com/Gummyy/teach-me-plugin` |
| OpenCode | in the terminal, `git clone https://github.com/Gummyy/teach-me-plugin ~/teach-me-plugin`, then `uv run --no-project ~/teach-me-plugin/scripts/setup_opencode.py ~/Documents/teach-me-vaults` (the last part is the folder of your vaults, see step 6) |

Then quit your agent and start it again. The [README](README.md#install) explains each agent in detail.

## 6. Your vaults

The plugin asks for one folder, where it keeps everything. If you don't have one, a new folder is fine, for example `Documents/teach-me-vaults`. In it :

- `teach-me` is your vault, an Obsidian vault : the teacher keeps every course you learn there, and its `Home` page shows them all.
- `teach-them` is for teachers : each course you prepare for your students is a folder there, a vault of its own.

- **Claude Code** asks for the folder when you install the plugin.
- **Codex** and **OpenCode** : the agent asks you the first time you start a course, and remembers it.
- **Antigravity** : open `/plugin` in `agy` (or the Customizations panel of the app), set `TEACHME_VAULTS` to the folder, and enable the plugin.

If you don't know which folder to choose, ask your agent : *"help me set up teach-me"*. It creates the vaults with you.

Then open your vault in Obsidian : on its start screen (or in the vault switcher, at the bottom left), choose **Open folder as vault**, then the `teach-me` folder inside your folder (for a teacher, the folder of the course inside `teach-them`).

A new vault comes ready : each kind of note has its colour and its label, Home is in your bookmarks, and a few shortcuts help you move around (Ctrl+Shift+G, Cmd+Shift+G on a Mac : the right sidebar, with the map of the note's links in colour on top; +I : its properties; +H : back to Home, once the Homepage plugin of step 8 is installed, which also opens Home first). To write : Ctrl+/ shows the source of the note, Alt+↑/↓ moves a line; Ctrl+\\ splits the note in two, then Ctrl+1 and Ctrl+2 go to the left and the right one. Obsidian's own : Ctrl+P (every command), Ctrl+O (open a note), Ctrl+E (read or edit), Ctrl+, (settings). If you already had a vault, the teacher offers these settings the first time, and keeps yours.

**Colours** : 4 schemes of two colours, each in a light and a dark version, that follow Obsidian's light or dark mode : `bear` (the default, the caramel of the teach-me bear and the slate blue of its laptop), `forest` (green and ochre), `ocean` (blue and coral) and `plum` (plum and teal). Ask your agent *"change the colours of my vault to ocean"*, or, in Obsidian, Settings → Appearance → CSS snippets : turn off the `teach-me-scheme-…` that is on, and turn on another one.

Now ask your agent : *"teach me something"* (or, for a teacher, *"help me prepare a course for my students"*).

## 7. Optional : save your vault online

With git and a private online copy of your vault, you keep the history of every change, and you can follow your courses from another computer, from cloud sessions and from your phone (see the [README](README.md#cloud-sessions-and-your-phone)). Without them, your vault stays on this computer only, which is fine to start : you can add them any time.

Ask your agent : *"put my vault on GitHub"* (or GitLab). It checks that git is installed, and guides you through the rest. Keep the repository **private** : it holds your notes and your grades.

## 8. Optional : Obsidian plugins

Four community plugins of Obsidian make your vault better. Your agent installs them for you when the Obsidian command line is on (step 9) : just say yes when it asks. Otherwise, in Obsidian : Settings → Community plugins → *Turn on community plugins* (Obsidian asks first, because they run code that isn't Obsidian's), then *Browse*, search the plugin, *Install*, then *Enable*.

| Plugin | What it does |
| --- | --- |
| **Git** | saves the history of your vault 5 minutes after each change, and, once your vault has an online copy (step 7), syncs it. Installed by default when git is set up on your computer. It works on the phone too, but less reliably : tell your agent if it gives you trouble |
| **Homepage** | opens Home when you open your vault |
| **Code Editor Shortcuts** | the shortcuts of VS Code, to write notes and code : Ctrl+D selects the word, then its next occurrence; Alt+Shift+↑/↓ copies the line; Ctrl+Shift+K deletes it, Ctrl+L selects it; Ctrl+Shift+↑/↓ goes to the previous or the next heading |
| **Spaced Repetition** | reviews flashcards you write in the *✏️ My notes* of a class : a line `#flashcards/<course>`, then one card per line, `question::answer`. Then *Review flashcards* in the command palette (Ctrl+P) |

After the agent installed Git, Homepage or Code Editor Shortcuts, it writes their settings : close and open your vault (or let the agent reload it) to use them.

## 9. Optional : better notes and notices

- **obsidian-skills** ([kepano/obsidian-skills](https://github.com/kepano/obsidian-skills)) teaches your agent Obsidian's markdown : install it as its page says.
- **The Obsidian command line** (Obsidian 1.12 and later) : in Obsidian, Settings → General → *Command line interface*. Your agent can then install the plugins of step 8 for you, show a notice in Obsidian when a new class or quiz is ready, and tell you when Obsidian is closed (it can't open Obsidian itself).

## Windows with WSL

If your agent runs in WSL (Ubuntu inside Windows), install `uv` **in WSL** (the macOS/Linux command), and Obsidian **on Windows**. Your vaults must be in a Windows folder, which WSL sees under `/mnt/c/` : give the agent `/mnt/c/Users/<your name>/Documents/teach-me-vaults`, and open `C:\Users\<your name>\Documents\teach-me-vaults\teach-me` in Obsidian.

The Codex and Antigravity desktop apps run on Windows itself, not in WSL : for them, install `uv` on Windows.

## Update

The plugin improves often : update it from time to time.

| Agent | Command |
| --- | --- |
| Claude Code | `/plugin marketplace update gummyy` |
| Codex | `codex plugin marketplace upgrade gummyy` |
| Antigravity | install it again, as in step 5 |
| OpenCode | `git pull` in `~/teach-me-plugin` |

## Something doesn't work

| What you see | What to do |
| --- | --- |
| `command not found`, or *is not recognized* | open a new terminal; if it persists, install the program again |
| the agent says it has no `teach-me` tools | restart the agent; check `uv --version`; check that the plugin is installed and, in Antigravity, enabled |
| the agent says no folder is configured for the vaults | give it the folder of your vaults (step 6) |
| the agent says your folder is a teach-me vault itself | you gave the vault you had before : let the agent move it into a folder of vaults, as `teach-me` |
| Obsidian doesn't show your courses | open the vault itself in Obsidian (**Open folder as vault**) : `teach-me`, or the folder of a course in `teach-them`, not the folder above them nor a folder inside them |

Still stuck ? Ask your agent, paste the error, or [open an issue](https://github.com/Gummyy/teach-me-plugin/issues).
