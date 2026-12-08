# Surface Duo 2 split keyboard

The English (US and UK) Plasma Keyboard layout splits its letter and symbol
rows at the center of the display in landscape. Each side has a spacebar.
In portrait the rows close the gap and use a single spacebar. Long-press
letter and symbol keys for accents and additional punctuation. Other locales,
numeric fields, and dial pads continue to use Plasma Keyboard's layouts.

Run `./install-layout.sh` as the Plasma session user. It installs the English
layouts under `~/.local/share/plasma/keyboard/layouts` (or
`$XDG_DATA_HOME/plasma/keyboard/layouts`) and links to the system copies for
other locales. It refuses to overwrite a pre-existing custom layout directory.

Restart Plasma Keyboard or start a new session to pick up the files.
In Virtual Keyboard settings, use Plasma Keyboard and leave **Fill screen
width** enabled to align the gap with the hinge. If several typing languages
are enabled, choose English (US) or English (UK) on the keyboard.

To restore the stock layout, move the user layout directory created by the
installer out of the Plasma Keyboard data directory and start a new session.
