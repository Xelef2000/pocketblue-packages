#!/usr/bin/env python3
"""Fullscreen multi-point calibration target for the Surface Duo 2 pen."""

import csv
import time

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402


TARGETS = (
    [(x, 0.5) for x in (0.02, 0.05, 0.10, 0.20, 0.30, 0.40, 0.48,
                         0.52, 0.60, 0.70, 0.80, 0.90, 0.95, 0.98)]
    + [(0.25, y) for y in (0.02, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90,
                            0.95, 0.98)]
)
OUTPUT = "/tmp/duo2-pen-grid.csv"


class CalibrationWindow(Gtk.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application, title="Duo 2 pen calibration")
        self.index = 0
        self.last_release = 0.0
        self.rows = []

        self.area = Gtk.Overlay(hexpand=True, vexpand=True)
        background = Gtk.Box(hexpand=True, vexpand=True)
        background.set_css_classes(["calibration-background"])
        self.area.set_child(background)
        self.target = Gtk.Overlay()
        self.target.set_size_request(28, 28)
        target_base = Gtk.Box()
        target_base.set_size_request(28, 28)
        self.target.set_child(target_base)
        for css_class, target_width, target_height in (
            ("target-horizontal", 28, 2),
            ("target-vertical", 2, 28),
            ("target-center", 6, 6),
        ):
            marker = Gtk.Box()
            marker.set_size_request(target_width, target_height)
            marker.set_halign(Gtk.Align.CENTER)
            marker.set_valign(Gtk.Align.CENTER)
            marker.set_css_classes([css_class])
            self.target.add_overlay(marker)
        self.target.set_halign(Gtk.Align.START)
        self.target.set_valign(Gtk.Align.START)
        self.message = Gtk.Label()
        self.message.set_markup('<span foreground="#f2f2f2" size="24000">Pen calibration</span>')
        self.message.set_halign(Gtk.Align.START)
        self.message.set_valign(Gtk.Align.START)
        self.area.add_overlay(self.target)
        self.area.add_overlay(self.message)
        self.set_child(self.area)

        css = Gtk.CssProvider()
        css.load_from_data(
            b".calibration-background { background: #080808; }"
            b".target-horizontal, .target-vertical, .target-center { "
            b"background: #ff2620; }"
            b".target-center { border-radius: 50%; }"
        )
        Gtk.StyleContext.add_provider_for_display(
            self.get_display(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.area.connect("notify::width", self.resized)
        self.area.connect("notify::height", self.resized)

        gesture = Gtk.GestureClick.new()
        gesture.connect("released", self.released)
        self.area.add_controller(gesture)
        self.fullscreen()
        GLib.idle_add(self.position_widgets)

    def resized(self, *_args):
        self.position_widgets()

    def position_widgets(self):
        width = self.area.get_width()
        height = self.area.get_height()
        if width <= 1 or height <= 1:
            return

        message_width = self.message.get_width() or 500
        self.message.set_margin_start(int(max(0, width / 2 - message_width / 2)))
        self.message.set_margin_top(12)
        if self.index >= len(TARGETS):
            self.target.set_visible(False)
            self.message.set_markup(
                '<span foreground="#f2f2f2" size="42000">Capture complete</span>'
            )
            self.message.set_margin_start(int(max(0, width / 2 - 180)))
            self.message.set_margin_top(int(height / 2 - 30))
            return

        target_x, target_y = TARGETS[self.index]
        target_width = self.target.get_width() or 44
        target_height = self.target.get_height() or 44
        self.target.set_margin_start(int(target_x * width - target_width / 2))
        self.target.set_margin_top(int(target_y * height - target_height / 2))
        self.message.set_markup(
            f'<span foreground="#f2f2f2" size="24000">'
            f'Tap the red target with the pen — {self.index + 1}/{len(TARGETS)}</span>'
        )

    def released(self, _gesture, _presses, x, y):
        now = time.monotonic()
        if self.index >= len(TARGETS) or now - self.last_release < 0.45:
            return
        self.last_release = now

        width = self.area.get_width()
        height = self.area.get_height()
        target_x, target_y = TARGETS[self.index]
        self.rows.append(
            (self.index + 1, target_x, target_y, x / width, y / height, width, height)
        )
        self.index += 1

        with open(OUTPUT, "w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(
                ("index", "target_x", "target_y", "event_x", "event_y", "width", "height")
            )
            writer.writerows(self.rows)

        self.position_widgets()


class CalibrationApplication(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="dev.niederer.Duo2PenCalibration")

    def do_activate(self):
        CalibrationWindow(self).present()


CalibrationApplication().run()
