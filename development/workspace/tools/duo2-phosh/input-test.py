#!/usr/bin/python3
"""Two-panel GTK diagnostic: log touch/tablet delivery, no device changes."""
import json
import time
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gtk

screen = Gdk.Screen.get_default()
windows = []
last_motion = {}

def receive(widget, event, label, panel):
    device = event.get_source_device()
    source = device.get_source().value_nick if device else 'unknown'
    kind = event.type.value_nick
    now = time.monotonic()
    if kind == 'motion-notify' and now - last_motion.get(panel, 0) < 0.1:
        return False
    last_motion[panel] = now
    x, y = getattr(event, 'x', 0), getattr(event, 'y', 0)
    label.set_text(f'{source}\n{kind}\n{x:.0f}, {y:.0f}')
    print(json.dumps(dict(panel=panel, source=source, event=kind, x=x, y=y)), flush=True)
    return False

for i in range(screen.get_n_monitors()):
    geometry = screen.get_monitor_geometry(i)
    side = 'Left' if geometry.x == 0 else 'Right'
    window = Gtk.Window(title=f'{side} input test')
    window.set_default_size(500, 700)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
    title = Gtk.Label(label=f'{side} screen — touch and pen test')
    box.pack_start(title, False, False, 20)
    area = Gtk.EventBox()
    area.add_events(Gdk.EventMask.TOUCH_MASK | Gdk.EventMask.POINTER_MOTION_MASK |
                    Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
    label = Gtk.Label(label='Tap or draw here with a finger, then the pen')
    area.add(label)
    for signal in ('touch-event', 'motion-notify-event', 'button-press-event', 'button-release-event'):
        area.connect(signal, receive, label, side)
    box.pack_start(area, True, True, 0)
    close = Gtk.Button(label='Close both test windows')
    close.connect('clicked', lambda *_: Gtk.main_quit())
    box.pack_end(close, False, False, 20)
    window.add(box)
    window.connect('delete-event', lambda *_: Gtk.main_quit())
    window.fullscreen_on_monitor(screen, i)
    window.show_all()
    windows.append(window)
    print(json.dumps(dict(panel=side, monitor=i, x=geometry.x, y=geometry.y)), flush=True)
Gtk.main()
