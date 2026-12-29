#!/usr/bin/python3
# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Start a separate Superlight window with a live hardware view."""
import signal
import sys
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, GObject

# Gio.Settings.new aborts the process if its schema is missing.
application = None
schemas = Gio.SettingsSchemaSource.get_default()
if schemas and schemas.lookup("org.x.superlight", True):
    try:
        from superlight import application
        from superlight.application import SuperlightApplication, SuperlightWindow
    except (ImportError, ValueError, OSError, GLib.Error, AttributeError):
        application = None
if application is None:
    SuperlightApplication = Gtk.Application
    SuperlightWindow = Gtk.ApplicationWindow

from i18n import tr
from performance import Performance, box, label, style

APP_ID = "de.local.SuperlightPlus"


def fit(window):
    display = Gdk.Display.get_default()
    screen = display.get_primary_monitor() or display.get_monitor(0)
    if screen:
        area = screen.get_workarea()
        window.set_default_size(min(1150, area.width - 50), min(810, area.height - 70))


class Dashboard(Gtk.ApplicationWindow):
    """Keep live monitoring available without the optional Superlight pages."""
    def __init__(self, app):
        super().__init__(application=app, title=tr("System Monitor Plus"))
        fit(self)
        header = style(Gtk.HeaderBar(title=self.get_title(), show_close_button=True), "monitor")
        about = Gtk.Button(label=tr("About"))
        about.connect("clicked", lambda *_: app.show_about())
        header.pack_end(about)
        self.set_titlebar(header)
        self.performance = Performance()
        self.add(self.performance)
        self.timer = GLib.timeout_add(1000, self.refresh)
        self.connect("destroy", self.stop)

    def refresh(self):
        self.performance.refresh()
        return True

    def stop(self, *_):
        GLib.source_remove(self.timer)
        self.performance.stop()

    def show_page(self, name):
        self.performance.grab_focus()


class Window(SuperlightWindow):
    def __init__(self, app):
        super().__init__(app)
        self.set_title(tr("System Monitor Plus"))
        fit(self)
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.performance = Performance()
        self.stack.add_titled(self.performance, "performance", tr("Performance"))
        self.stack.child_set_property(self.performance, "position", 0)
        self.stack.child_set_property(self.resources, "title", tr("Classic"))
        self.stack.child_set_property(self.resources, "position", -1)
        self.performance.show_all()
        for page in self.stack.get_children():
            self.stack.child_set_property(page, "icon-name", GObject.Value(str))
        self.stack.set_visible_child(self.performance)
        # Keep the original application pages and replace their sidebar with tabs.
        for child in self.get_child().get_children():
            if child != self.stack:
                child.destroy()
        header = style(self.get_titlebar(), "monitor")
        brand = box(spacing=10)
        brand.add(Gtk.Image.new_from_icon_name("superlight", Gtk.IconSize.LARGE_TOOLBAR))
        brand.add(label(tr("System Monitor Plus"), "brand"))
        header.pack_start(brand)
        switcher = Gtk.StackSwitcher(stack=self.stack, spacing=4)
        switcher.get_style_context().remove_class("linked")
        header.set_custom_title(switcher)
        self.connect("destroy", lambda *_: self.performance.stop())

    def show_page(self, name):
        if not hasattr(self, "performance"):
            name = "resources"
        super().show_page(name)

    def on_page_changed(self, *_):
        # The stock GSettings schema only accepts the original page names.
        if self.stack.get_visible_child_name() != "performance":
            super().on_page_changed()

    def refresh(self):
        self.performance.refresh()
        if self.stack.get_visible_child() == self.performance:
            return True
        try:
            return super().refresh()
        except (OSError, ValueError, RuntimeError, GLib.Error):
            return True


class MonitorApplication(SuperlightApplication):
    def __init__(self):
        super().__init__()
        self.set_application_id(APP_ID)
        # Read the user's Superlight preferences but keep changes local to Plus.
        self.window = None
        if application:
            self.settings.delay()

    def do_startup(self):
        if application:
            super().do_startup()
        else:
            Gtk.Application.do_startup(self)
        provider = Gtk.CssProvider()
        provider.load_from_path(str(Path(__file__).with_name("style.css")))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self):
        if not self.window and application:
            try:
                self.window = Window(self)
            except Exception as error:
                print(f"Superlight: {error}", file=sys.stderr)
                for partial in self.get_windows():
                    partial.destroy()
        if not self.window:
            self.window = Dashboard(self)
        self.window.show_all()
        self.window.present()

    def show_about(self):
        try:
            license_text = Path(__file__).with_name("LICENSE").read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            license_text = "GPL-3.0-or-later"
        dialog = Gtk.AboutDialog(
            transient_for=self.window, modal=True, program_name=tr("System Monitor Plus"),
            logo_icon_name="superlight", website="https://github.com/ReMaker9/superlight-plus",
            copyright="Plus © 2026 IT-Service Herzog\nSuperlight © 2026 Superlight",
            comments=tr("Independent extension of Superlight {version}").format(version=getattr(application, "VERSION", ""))
            + "\n" + tr("Redistributable under GPL-3.0-or-later. No warranty where permitted by law."),
            license=license_text,
        )
        dialog.connect("response", lambda window, _response: window.destroy())
        dialog.present()


if __name__ == "__main__":
    GLib.set_prgname(APP_ID)
    GLib.set_application_name(tr("System Monitor Plus"))
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    sys.exit(MonitorApplication().run(sys.argv))
