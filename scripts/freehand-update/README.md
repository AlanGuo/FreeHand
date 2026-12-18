# FreeHand personal CLI

The personal branch includes wide-character mouse selection, Shift+Up/Down reasoning effort controls,
copy on mouse release in the message input, a muted scrollback bar, image previews with Ctrl+V, and
selectable Unicode math in CLI replies. Use `$...$` or `\(...\)` for inline math and `$$...$$` or `\[...\]` for
display math. Common symbols, fractions, roots, scripts and aligned rows are supported.
Standalone bracketed formulas with TeX cues can span blank lines after pasting.
Unknown commands stay visible. Code spans and fenced blocks stay literal.

## Install on macOS

Use Git, Python 3, uv and GitHub CLI authenticated for AlanGuo/FreeHand. From a personal checkout run

```sh
scripts/freehand-update/freehand-update
ln -sfn "$HOME/.local/share/freehand-personal/repo/scripts/freehand-update/freehand-update" "$HOME/.local/bin/freehand-update"
```

## Update

Run `freehand-update` and restart FreeHand. It fetches the Fork's personal branch and Microsoft's main,
then tests the merge in a separate environment with Python 3.12 and the locked dependencies.
It pushes a tested merge only to AlanGuo/FreeHand personal, then installs a non-editable uv tool from that checkout.
A conflict or failed check aborts the merge before the push and installation.
If installation fails after a push, fix the reported problem and rerun the command.

Keep `~/.local/share/freehand-personal/repo` clean. Make custom changes or resolve conflicts in a separate
checkout, push to personal, then run the updater. The updater never pushes a private development branch.
Use this command for updates so the upstream merge and personal checks run.
