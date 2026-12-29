# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Small GTK/Cairo charts. All plots use the same monotonic time axis."""
import locale
import time

import cairo
from gi.repository import Gdk, Gtk
try:
    from superlight.common_graphs import nice_maximum, time_to_x
except (ImportError, ValueError, OSError):
    def time_to_x(age, width, span):
        return width * (1 - age / span)

    def nice_maximum(peak, minimum):
        while peak > minimum * 10:
            minimum *= 10
        return next(minimum * n for n in (1, 2, 5, 10) if minimum * n >= peak)


from hardware import SPAN
from i18n import tr

CPU = "#52dec2"
RAM = "#72afff"
GPU = "#bb98ff"
DISK = "#f4b65d"
NET = "#60c9ff"
SECOND = "#f58dba"
DECIMAL = locale.localeconv()["decimal_point"]
TRANSITION = 0.24
MAX_GAP = 2.5


def ease(elapsed):
    """Ease the newest segment into place without modifying any measurement."""
    t = min(1.0, max(0.0, elapsed / TRANSITION))
    return t * t * (3 - 2 * t)


def color(hexcode):
    return tuple(int(hexcode[i:i+2], 16) / 255 for i in (1, 3, 5))


class Chart(Gtk.DrawingArea):
    def __init__(self, lines, height, *, rates=False, mini=False):
        super().__init__(height_request=height, hexpand=True)
        self.lines = [(key, color(tint)) for key, tint in lines]
        self.rates = rates
        self.mini = mini
        self.samples = []
        self.limit = 100
        self.previous_limit = self.limit
        self.scale_label = None
        self.transition_start = 0
        self.last_frame = 0
        self.cursor = None
        self.connect("draw", self.paint)
        if not mini:
            self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            self.connect("motion-notify-event", self.pointer)
            self.connect("leave-notify-event", self.pointer)

    def update(self, samples):
        if self.samples and self.samples[-1][0] != samples[-1][0]:
            self.transition_start = time.monotonic()
        self.samples = samples
        if self.rates:
            self.previous_limit = self.limit
            start = samples[-1][0] - SPAN
            peak = max((values.get(key) or 0 for stamp, values in samples
                        if stamp >= start for key, _ in self.lines), default=0)
            self.limit = nice_maximum(peak, 1000)
            if self.scale_label is not None:
                self.scale_label.set_text(rate(self.limit))
        self.queue_draw()

    def animate(self, now):
        if not self.samples or not self.get_mapped():
            return
        # Limit the redraw rate even on high-refresh monitors. Between readings
        # the small plots can wait until they have moved a fraction of a pixel.
        width = self.get_allocated_width() * self.get_scale_factor()
        elapsed = now - self.last_frame
        if elapsed < 0.031:
            return
        if self.last_frame < self.transition_start + TRANSITION or elapsed * width >= SPAN * 0.35:
            self.last_frame = now
            self.queue_draw()

    def pointer(self, widget, event):
        self.cursor = None if event.type == Gdk.EventType.LEAVE_NOTIFY else event.x
        self.queue_draw()

    def paint(self, widget, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        cr.set_line_width(1)
        if self.mini:
            cr.set_source_rgba(0.65, 0.79, 0.9, 0.045)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.set_source_rgba(*self.lines[0][1], 0.23)
            cr.move_to(0, h - 2)
            cr.line_to(w, h - 2)
            cr.stroke()
        else:
            cr.set_source_rgba(0.65, 0.79, 0.9, 0.12)
            for i in range(13):
                x = int((w - 1) * i / 12) + 0.5
                cr.move_to(x, 0)
                cr.line_to(x, h)
            for i in range(5):
                y = int((h - 1) * i / 4) + 0.5
                cr.move_to(0, y)
                cr.line_to(w, y)
            cr.stroke()
        if not self.samples:
            return
        now = time.monotonic()
        progress = ease(now - self.transition_start)
        newest = self.samples[-1][0]
        # Blend screen positions when a peak changes the throughput scale.
        scale = (1 - progress) / self.previous_limit + progress / self.limit
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for key, rgb in self.lines:
            points = []
            last = None
            for stamp, values in self.samples:
                value = values.get(key)
                if value is None or (last is not None and stamp - last > MAX_GAP):
                    self.segment(cr, points, rgb, h)
                    points = []
                if value is not None:
                    x = time_to_x(now - stamp, w - 4, SPAN) + 2
                    y = h - 2 - (h - 4) * value * (1 / self.limit if stamp == newest else scale)
                    if stamp == newest and points and progress < 1:
                        previous = h - 2 - (h - 4) * self.samples[-2][1][key] / self.previous_limit
                        y = previous + (y - previous) * progress
                    points.append((x, y))
                last = stamp
            if points and now - newest <= MAX_GAP:
                points.append((w - 2, points[-1][1]))
            self.segment(cr, points, rgb, h)
            if points and now - newest <= MAX_GAP:
                cr.set_source_rgb(*rgb)
                cr.arc(*points[-1], 1.8 if self.mini else 3, 0, 6.284)
                cr.fill()
        if self.cursor is not None and w > 10:
            age = SPAN * (1 - (self.cursor - 2) / (w - 4))
            stamp, values = min(self.samples, key=lambda point: abs(now - point[0] - age))
            if abs(now - stamp - age) <= 1:
                x = time_to_x(now - stamp, w - 4, SPAN) + 2
                cr.set_source_rgba(1, 1, 1, 0.55)
                cr.set_line_width(1)
                cr.move_to(x, 0)
                cr.line_to(x, h)
                cr.stroke()
                text = [tr("{seconds} s ago").format(seconds=round(now - stamp))]
                for key, _ in self.lines:
                    value = values.get(key)
                    text.append(rate(value) if self.rates else percent(value))
                label = "    ".join(text)
                cr.set_font_size(13)
                width = cr.text_extents(label).width + 20
                left = max(0, min(w - width, x - width / 2))
                cr.set_source_rgb(0.2, 0.25, 0.31)
                cr.rectangle(left, 0, width, 26)
                cr.fill()
                cr.set_source_rgb(1, 1, 1)
                cr.move_to(left + 10, 18)
                cr.show_text(label)

    def segment(self, cr, points, rgb, h):
        if not points:
            return
        gradient = cairo.LinearGradient(0, 0, 0, h)
        gradient.add_color_stop_rgba(0, *rgb, 0.45)
        gradient.add_color_stop_rgba(1, *rgb, 0.07)
        cr.move_to(*points[0])
        for point in points[1:]:
            cr.line_to(*point)
        path = cr.copy_path()
        cr.line_to(points[-1][0], h)
        cr.line_to(points[0][0], h)
        cr.close_path()
        cr.set_source(gradient)
        cr.fill()
        cr.append_path(path)
        cr.set_source_rgb(*rgb)
        cr.set_line_width(1.6 if self.mini else 2)
        cr.stroke()


def unit(value, suffix, digits=0):
    if value is None:
        return "—"
    return f"{value:.{digits}f}".replace(".", DECIMAL) + " " + suffix


def percent(value):
    return unit(value, "%", 1 if value is not None and 0 < value < 10 else 0)


def rate(value):
    if value is None:
        return "—"
    for suffix in ("B/s", "kB/s", "MB/s", "GB/s"):
        if value < 1000 or suffix == "GB/s":
            return unit(value, suffix, int(suffix != "B/s" and value < 100))
        value /= 1000
