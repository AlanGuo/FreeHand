# Personal FreeHand CLI

The personal branch includes wide-character mouse selection, Shift+Up/Down reasoning effort controls,
copy on mouse release in the message input, a muted scrollback bar, and inline previews of draft images.

Paste an image with Ctrl+V or drop an image file. In full-screen mode, Ghostty, Rex and Orca
(with Inline Images enabled and ORCA_IMAGE_PROTOCOL=kitty) use Kitty graphics. Other terminals
use colored text cells. The preview row shows up to eight thumbnails as space allows. Removing
an image token removes its preview. The updater installs Pillow in the tool environment if missing.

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
