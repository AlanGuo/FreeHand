# FreeHand personal CLI

[个人版功能、版本兼容性与维护记录（中文）](../../PERSONAL.md)

The personal branch includes wide-character mouse selection, Shift+Up/Down reasoning effort controls,
copy on mouse release in the message input, a muted scrollback bar, image previews with Ctrl+V, and
selectable Unicode math in CLI replies. Use `$...$` or `\(...\)` for inline math and `$$...$$` or `\[...\]` for
display math. Common symbols, fractions, roots, scripts and aligned rows are supported.
Standalone `\boxed{…}` wraps within a selectable Unicode frame. Inline boxes use `【…】`.
Standalone bracketed formulas with TeX cues can span blank lines after pasting.
Unknown commands stay visible. Code spans and fenced blocks stay literal.

## Plan mode (macOS CLI)

Use Shift+Tab or `/plan` between turns to toggle Plan. The footer keeps Plan visible even during completion and help.
A completed `<proposed_plan>` appears as a Markdown card. There is no approval menu. Chat messages never
unlock writes. Switch back manually and send a message to implement the plan. Restarting the CLI resets the mode.
The model gets a short planning instruction. macOS sandbox-exec denies writes by its Bash commands and their
children under the Git root (or current working directory outside Git). Project-local caches are read-only too.
External paths, network services, existing processes, hooks and manual `!` commands remain outside this protection.
If sandbox-exec is missing, Plan is unavailable. A sandbox launch failure never retries without protection.

## Side (macOS full-screen CLI)

After the first Main message, use `/side` or `/side QUESTION` to open or resume a project-read-only chat.
Drag the divider to resize both panes (40 columns minimum each). Double-click to reset the session split.
Alt+S switches panes. Below 96 columns only the focused pane is visible. Esc on an empty idle Side hides it.
Use `/side sync` for new Main text and tool activity. Use `/side close` to close the pane and keep its history.
Resume the same Main session and run `/side` to continue. Only `/side clear` deletes its saved Side history.
Side has separate usage and does not send its replies back to Main. See [PERSONAL.md](../../PERSONAL.md).

## Token usage

The footer shows uncached input (↑), output including reasoning (↓) and cache hit rate when space permits.
Run `/usage` in either pane for turn and session totals and the last eight metered requests.
Run `/usage today` for local-day totals across saved Main and Side journals. Deleted chats and calls outside
those journals are excluded. No model request is made.

## Install on macOS

Use Git, Python 3, uv and GitHub CLI authenticated for AlanGuo/FreeHand. From a personal checkout run

```sh
scripts/freehand-update/freehand-update
ln -sfn "$HOME/.local/share/freehand-personal/repo/scripts/freehand-update/freehand-update" "$HOME/.local/bin/freehand-update"
```

## Update

The welcome shows the upstream version followed by a short build number, for example `v0.1.5 · personal v1`.
Each first-parent commit after `b5486f9240d1` adds one, including one per upstream merge.
Reinstalling the same commit keeps its number. The updater also prints the short commit ID.
A source checkout shows `personal dev`.

Run `freehand-update` and restart FreeHand. It fetches the Fork's personal branch and Microsoft's main,
then tests the merge in a separate environment with Python 3.12 and the locked dependencies.
It pushes a tested merge only to AlanGuo/FreeHand personal, then installs a non-editable uv tool from that checkout.
A conflict or failed check aborts the merge before the push and installation.
If installation fails after a push, fix the reported problem and rerun the command.

Keep `~/.local/share/freehand-personal/repo` clean. Make custom changes or resolve conflicts in a separate
checkout, push to personal, then run the updater. The updater never pushes a private development branch.
Use this command for updates so the upstream merge and personal checks run.
