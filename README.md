# cc-statusline

A two-line [Claude Code](https://code.claude.com/docs/en/statusline) status line in one Python file,
with no dependencies.

> [!WARNING]
> Claude Code 2.1.323 [removed the `subagentStatusLine` setting](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md).
> Since then, subagent rows always use Claude Code's default look, and cc-statusline's subagent
> row is not shown. The key is still accepted in settings.json but does nothing, so leaving it
> there is harmless. The main status line is not affected. Claude Code 2.1.322 and older still use
> the subagent row, if you pin that version. To ask for the setting back, see
> [anthropics/claude-code#109446](https://github.com/anthropics/claude-code/issues/109446).

![cc-statusline in Claude Code](assets/screenshot001.png)

![cc-statusline in Claude Code](assets/screenshot002.png)

## What it shows

Line 1:

- **Model and effort**: `Haiku 5.5 · low`
- **Context**: how much of the context window is used, as a bar, token counts and a percentage.
  The bar and percentage count toward auto-compaction, as Claude Code reports it. When the
  auto-compact window is smaller than the model's window, both are shown: `180k/400k·1M (45%)`.
  Subagent rows show the model's full window
- **Lines changed** this session: `+12 -3`, shown only after the first edit
- **Branch or worktree**, from [`wt`](https://github.com/max-sixty/worktrunk):
  - `●` when there are uncommitted changes
  - `⇡`/`⇣` for commits ahead of or behind upstream
  - the worktree's marker, e.g. 🤖 while Claude works and 💬 while it waits
  - the markers of the repo's other worktrees, e.g. `2🤖 1💬`
- **Pull request** for the branch: `#42`, with ✓ approved, ✗ changes requested, ● pending or ○ draft
  (for a GitLab merge request, Claude Code reports ✓ when it is mergeable, not only when approved)

Line 2:

- **5-hour and 7-day rate limits**: usage bar, percentage and time until reset
- **Prompt cache**: time until it goes cold
- **Session cost and duration**: `$1.23`, `1h02m`, off by default (`--show cost,duration`)

Line 3, off by default, shows the machine Claude runs on. Turn on any of these with `--show`:

- **Battery** (`battery`): charge with an icon for its level, `󰂄` while charging, and time left while
  on battery: `󰂂 90% 5h19m`. It turns yellow below 50% and red below 20%. Hidden when there is no
  battery.
- **CPU load** (`load`): the 1-minute load average divided by the number of cores, as a percentage
- **Memory** (`memory`): used and total memory, counted the way Activity Monitor does on macOS:
  `17.4G/32G (54%)`
- **Host** (`host`): the short hostname, which helps tell machines apart over SSH

Battery and memory work on macOS and Linux. Battery is cached for 10 seconds next to the `wt` cache;
load and memory are read fresh on every render.

When the terminal is wide enough, line 3 joins the end of line 2 instead. It must fit in the width
Claude Code reports, minus 4 columns, with each icon counted as 2 columns in case your font draws it
wide.

Each segment is hidden when Claude Code doesn't send its data. The colors go green, yellow and
red at 50% and 80%.

Subagents get their own row with status (running, completed, failed, killed), name, progress, model,
effort and context. The task description is off by default (`--show description`).

## Requirements

- Python 3.9+ (macOS's `/usr/bin/python3` works)
- A [Nerd Font](https://www.nerdfonts.com/) in your terminal, for the icons
- Optional: [`wt`](https://github.com/max-sixty/worktrunk) for the branch/worktree segment.
  Without it, that segment is hidden. The `wt list` result is cached for 5 seconds in
  `$XDG_CACHE_HOME/cc-statusline` (`~/.cache/cc-statusline` by default).
- Optional: Worktrunk's Claude Code plugin, which sets the 🤖/💬 markers:
  `wt config plugins claude install`. You can also set a marker yourself with
  `wt config state marker set 🚧`.

## Install

With [uv](https://docs.astral.sh/uv/):

```sh
uv tool install git+https://github.com/DimkaGorhover/cc-statusline
cc-statusline setup
```

Or with [mise](https://mise.jdx.dev/):

```sh
mise use -g pipx:git+https://github.com/DimkaGorhover/cc-statusline
cc-statusline setup
```

To pin a release, add the tag to the URL: `git+https://github.com/DimkaGorhover/cc-statusline@v0.6.0`.

`setup` points `statusLine` and `subagentStatusLine` in `~/.claude/settings.json` (or
`$CLAUDE_CONFIG_DIR/settings.json`) at `cc-statusline render` and `cc-statusline render --subagent`.
Claude Code 2.1.323 and later ignore `subagentStatusLine` (see the warning above).
Claude Code finds the command on your PATH (`~/.local/bin` for uv, mise's shims), so upgrades never
change settings.json. The first time, `setup` saves a backup to `settings.json.bak`, and it never
overwrites that file. If settings.json is a symlink, for example into a dotfiles repo, `setup`
writes the file it points to.

If another status line is already configured, `setup` refuses and changes nothing. Rerun it with
`-f` to replace that status line. Older entries that ran `statusline.py` from a `cc-statusline`
clone are updated without `-f`.

## Upgrade

```sh
uv tool upgrade cc-statusline   # or: mise up cc-statusline
cc-statusline setup
```

Rerunning `setup` picks up any change to the settings.json entries, and prints `already up to date`
when there is none.

## Options

```sh
cc-statusline setup [--bar STYLE] [--show LIST] [--icons SET] [--refresh-interval N] [--settings PATH] [--dry-run] [-f]
cc-statusline render [--subagent] [--bar STYLE] [--show LIST] [--icons SET]   # what Claude Code runs; reads its JSON on stdin
cc-statusline --version
```

| Option                 | Default                   | Description                                                                                                |
| ---------------------- | ------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `--bar STYLE`          | `circles`                 | Bar style: `circles` (Material Design), `circles-fa` (Font Awesome) or `line` (`▬`)                        |
| `--show LIST`          |                           | Optional segments, comma-separated: `cost`, `duration`, `description`, `battery`, `load`, `memory`, `host` |
| `--icons SET`          | `nerd`                    | Icons for subagent status and line 3: `nerd` (Nerd Font) or `emoji`                                        |
| `--refresh-interval N` | `60`                      | `refreshInterval` for statusLine, in seconds; `0` leaves it unset                                          |
| `--settings PATH`      | `~/.claude/settings.json` | Settings file to write                                                                                     |
| `--dry-run`            |                           | Show the changes without writing                                                                           |
| `-f`, `--force`        |                           | Replace a status line set by another tool                                                                  |

## Development

```sh
mise install          # prek, ruff, ty, uv, gitleaks
prek install          # git pre-commit hook
mise run test         # tests (pytest needs Python 3.10+)
mise run pre-commit   # all hooks on all files
```

pytest can't run on the 3.9 the script supports, so the `py39-smoke` hook also renders
`tests/input.json` on Python 3.9.

## Inspired by

- [ccstatusline](https://github.com/sirmalloc/ccstatusline) by sirmalloc
- [claude-statusline](https://github.com/ProcessPal/claude-statusline) by ProcessPal
- [claude-powerline](https://github.com/Owloops/claude-powerline) by Owloops
- [claude-code-usage-bar](https://github.com/leeguooooo/claude-code-usage-bar) by leeguooooo

## License

[MIT](LICENSE)
