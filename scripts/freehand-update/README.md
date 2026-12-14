# Personal FreeHand CLI

The personal branch includes wide-character mouse selection, Shift+Up/Down reasoning effort controls,
copy on mouse release in the message input, and a muted scrollback bar.

For a stock `uv tool install freehand-ai` installation, run these commands from the repository root
to restore the local updater. The patches were tested with FreeHand 0.1.5.

```sh
cd scripts/freehand-update
install -d "$HOME/.local/bin" "$HOME/.local/share/freehand-update"
install -m 644 *.patch *.py "$HOME/.local/share/freehand-update/"
install -m 755 freehand-update "$HOME/.local/bin/"
"$HOME/.local/bin/freehand-update" --repair
```

Restart FreeHand after applying changes. Run `freehand-update` to upgrade the uv tool and recheck the patches.
If a patch fails, the updater leaves the upgraded package in place without applying the staged changes.
