# Surface Duo 2 split screen

Open two apps, then open **Recents**, and tap **Split Screen** beside **Close All**.
KWin puts the focused app on the left (or top in portrait) and chooses a
partner from the other open apps, preferring visible windows. Tap the same
button again to exit. A keyboard can also toggle the mode with **Meta+Shift+S**.

- Tap a pane to select it for replacement. The next app you open from the
  launcher or activate from Recents takes that pane.
- Home and Recents can hide both apps. Selecting one of the paired apps
  brings its partner back in the other pane.
- Closing a paired app ends split screen and maximizes its partner.
- Split screen requires two resizable apps that fit on the same
  logical output. It is disabled while Plasma Mobile's Docked Mode is active.
- The button closes Recents and shows whether split screen turned on
  or off, or whether you need to open two compatible apps first.

KWin owns the split state in `convergentwindows-main.qml`. The Recents
button invokes its registered toggle via the session bus. The pane boundaries
follow the logical output's midpoint and respect the work area at the outer
edges. Window state and geometry changes trigger layout updates.

`Task.qml` uses the stock Plasma Mobile 6.8.2 app card.
`TaskSwitcher.qml` adds one shared button to the Recents toolbar.

## Install on the Duo 2

The existing `duo2-kwin-tiled` boot service runs
`/var/home/felix/plasma-mobile-split/install-split.sh` in the writable
`/usr` overlay. Copy the package to that directory. Start a fresh boot to load the
new policy and Recents files together. The installer removes the old
Split screen Quick Settings card.

The installer expects Plasma Mobile 6.8.2. It also accepts `DESTDIR` to test
against a staging tree containing the standard Plasma Mobile paths.
