# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""The live performance page. Only the GTK main thread touches widgets."""
import copy
from concurrent.futures import ThreadPoolExecutor
import traceback

from gi.repository import GLib, Gtk, Pango
try:
    from superlight import format_size
    from superlight.common_graphs import is_showing
except (ImportError, ValueError, OSError):
    from gi.repository import Gdk
    format_size = GLib.format_size

    def is_showing(widget):
        window = widget.get_toplevel().get_window()
        return widget.get_mapped() and window and not window.get_state() & Gdk.WindowState.ICONIFIED

from charts import Chart, CPU, RAM, DISK, GPU, NET, SECOND, percent, rate, unit
from hardware import Monitor, SPAN
from i18n import tr


def style(widget, names):
    for name in names.split():
        widget.get_style_context().add_class(name)
    return widget


def box(vertical=False, spacing=0, css="", **kwargs):
    orientation = Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL
    return style(Gtk.Box(orientation=orientation, spacing=spacing, **kwargs), css)


def label(text="", css="", align=0, clip=False):
    item = style(Gtk.Label(label=text, xalign=align), css)
    if clip:
        item.set_ellipsize(Pango.EllipsizeMode.END)
        item.set_width_chars(2)
        item.set_tooltip_text(text)
    return item


def scroll(child):
    scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                  vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
    scroller.add(child)
    return scroller


def tinted(text, tint):
    return f'<span foreground="{tint}">{GLib.markup_escape_text(text)}</span>'


def size(value):
    return format_size(value) if value is not None else "—"


def gib(value):
    return unit(value / 2**30, "GiB", 1) if value is not None else "—"


def vram(value):
    return gib(value * 2**20) if value is not None else "—"


def gpu_title(m, name):
    return "GPU" if len(m.gpus) == 1 else f"GPU {list(m.gpus).index(name)}"


def gpu_usage(name, data):
    text = percent(data.get(name + ".busy"))
    return "≈ " + text if data.get(name + ".estimated") else text


def fan_speed(values):
    if not values:
        return "—"
    return " / ".join("—" if fan is None else f"{fan:.0f}" for fan in values) + " " + tr("RPM")


def gpu_info(m, name, data):
    parts = [m.drivers.get(name), name]
    if data.get(name + ".sleeping"):
        parts.append(tr("Suspended"))
    elif data.get(name + ".estimated"):
        parts.append(tr("Activity estimated from idle time"))
    elif data.get(name + ".busy") is None:
        parts.append(tr("The graphics driver is not reporting GPU usage."))
    return "   ·   ".join(filter(None, parts))


class View:
    """Bindings and plots live as long as their containing view."""
    def __init__(self):
        self.body = box(True, 15, margin=24)
        self.labels = []
        self.charts = []
        self.space_labels = {}
        self.memory_note = None

    def value(self, key, formatter=percent, css="", tint=None, align=0):
        item = label("—", css, align)
        self.labels.append((item, key, formatter, tint))
        return item

    def chart(self, *args, **kwargs):
        chart = Chart(*args, **kwargs)
        self.charts.append(chart)
        return chart

    def update(self, m):
        values = m.history[-1][1]
        if self.memory_note is not None:
            reported = any(data.get(self.memory_key) is not None for _, data in m.history)
            self.memory_note.set_visible(not reported)
            self.memory_panel.set_no_show_all(not reported)
            if reported != self.memory_panel.get_visible():
                if reported:
                    self.memory_panel.show_all()
                else:
                    self.memory_panel.hide()
        for item, key, formatter, tint in self.labels:
            text = formatter(values.get(key) if key is not None else values)
            if item.get_ellipsize() != Pango.EllipsizeMode.NONE:
                item.set_tooltip_text(text)
            if tint:
                item.set_markup(tinted(text, tint))
            else:
                item.set_text(text)
        for chart in self.charts:
            chart.update(m.history)
        for name, rows in self.space_labels.items():
            for path, used, free, fill in m.volumes.get(name, []):
                used_label, free_label, fill_label = rows[path]
                used_label.set_text(tr("{size} used").format(size=size(used)))
                free_label.set_text(tr("{size} free").format(size=size(free)))
                fill_label.set_text(percent(fill))

    def title(self, title, caption):
        row = box(spacing=16)
        row.add(label(title, "title"))
        row.pack_start(label(caption, "muted", 1, clip=True), True, True, 0)
        self.body.add(row)

    def stats(self, *items):
        row = box(spacing=10, homogeneous=True)
        for title, key, formatter, tint in items:
            panel = box(True, 5, "panel compact")
            panel.add(title if isinstance(title, Gtk.Label) else label(title, "muted"))
            value = self.value(key, formatter, "number", tint)
            value.set_ellipsize(Pango.EllipsizeMode.END)
            value.set_width_chars(3)
            panel.add(value)
            row.add(panel)
        self.body.add(row)

    def graph(self, title, lines, height=150, rates=False):
        panel = box(True, 10, "panel")
        row = box(spacing=14)
        row.pack_start(label(title, "heading"), True, True, 0)
        for key, tint, legend in lines:
            if legend:
                marker = label()
                marker.set_markup(tinted("●  " + legend, tint))
                row.add(marker)
        limit = label("100 %", "muted")
        row.add(limit)
        panel.add(row)
        graph = self.chart([(key, tint) for key, tint, _ in lines], height, rates=rates)
        if rates:
            graph.scale_label = limit
        panel.pack_start(graph, True, True, 0)
        axis = box()
        axis.pack_start(label(tr("{seconds} s ago").format(seconds=SPAN), "muted"), True, True, 0)
        axis.add(label(tr("Now"), "muted"))
        panel.add(axis)
        self.body.pack_start(panel, True, True, 0)
        return panel

    def processor(self, m):
        self.title("CPU", m.cpu_name)
        self.stats((tr("Usage"), "cpu", percent, CPU),
                   (tr("Avg. clock speed"), "freq", lambda v: unit(v, "GHz", 2), None),
                   (tr("Temperature"), "temp", lambda v: unit(v, "°C"), None),
                   (tr("Cores / Threads"), "", lambda _: f"{len(m.groups)} / {len(m.cores)}", None))
        self.graph(tr("Overall usage"), [("cpu", CPU, "")], 88)
        intel = "intel" in m.cpu_name.lower()
        # Keep each sibling in the same column as its physical core, even on
        # hybrid CPUs where some cores have only one logical processor.
        depth = max(map(len, m.groups), default=0)
        for position in range(depth):
            tint = RAM if position else CPU
            heading = tr("CPU cores") if not position else ("Hyper-Threading" if intel else "SMT")
            section = box(True, 8)
            section.add(label(heading, "heading"))
            grid = Gtk.Grid(column_homogeneous=True, column_spacing=10, row_spacing=8)
            for index, siblings in enumerate(m.groups):
                if position >= len(siblings):
                    continue
                name = siblings[position]
                title = tr("Core {number}").format(number=index + 1)
                if position:
                    title = ("HT" if intel else "SMT") + f" {index + 1}"
                panel = box(True, 5, "panel thread")
                head = box(spacing=8)
                head.add(label(title, "strong"))
                head.pack_start(label("CPU " + name[3:], "muted"), True, True, 0)
                head.add(self.value(name, tint=tint, css="strong"))
                panel.add(head)
                panel.add(self.chart([(name, tint)], 34 if depth > 1 else 48, mini=True))
                grid.attach(panel, index % 4, index // 4, 1, 1)
            section.add(grid)
            self.body.add(section)

    def memory(self, m):
        self.title(tr("Memory"), gib(m.history[-1][1].get("total")) + " RAM")
        self.stats((tr("Usage"), "ram", percent, RAM), (tr("Used"), "used", gib, None),
                   (tr("Total"), "total", gib, None))
        self.graph(tr("Memory"), [("ram", RAM, "")])
        self.stats(("Swap", "swap", percent, SECOND), (tr("Used"), "swap_used", gib, None),
                   (tr("Total"), "swap_total", gib, None))
        self.graph(tr("Swap space"), [("swap", SECOND, "")], 120)

    def gpu_fields(self, name):
        key = name + "."

        def fan_title(data):
            if not data.get(key + "fans") and data.get(key + "fan_pct") is not None:
                return tr("Fan target")
            return tr("Fans")

        def fans(data):
            if data.get(key + "fans"):
                return fan_speed(data[key + "fans"])
            return percent(data.get(key + "fan_pct"))

        return [(tr("Usage"), None, lambda data: gpu_usage(name, data), GPU),
                (tr("Temperature"), key + "temp", lambda v: unit(v, "°C"), None),
                (tr("Power"), key + "power", lambda v: unit(v, "W", 1), None),
                (tr("GPU clock"), key + "clock", lambda v: unit(v, "MHz"), None),
                (tr("Memory clock"), key + "mem_clock", lambda v: unit(v, "MHz"), None),
                (self.value(None, fan_title, "muted"), None, fans, None)]

    def graphics(self, m, name):
        self.title(gpu_title(m, name), m.gpus[name])
        key = name + "."
        self.body.add(self.value(None, lambda data: gpu_info(m, name, data), "muted"))
        fields = self.gpu_fields(name)
        self.stats(*fields[:3])
        self.graph(tr("GPU usage"), [(key + "busy", GPU, "")], 105)
        self.stats(*fields[3:])
        self.stats((tr("GPU memory"), key + "vram", percent, RAM),
                   (tr("Used"), key + "used", vram, None), (tr("Total"), key + "total", vram, None))
        self.memory_panel = self.graph(tr("GPU memory"), [(key + "vram", RAM, "")], 90)
        self.memory_note = label(tr("No separate GPU memory usage reported."), "muted")
        self.memory_note.set_no_show_all(True)
        self.memory_key = key + "vram"
        self.body.add(self.memory_note)

    def all_graphics(self, m, select):
        self.title(tr("Graphics cards"), tr("Last {seconds} seconds").format(seconds=SPAN))
        for name, model in m.gpus.items():
            panel = box(True, 8, "panel")
            head = box(spacing=10)
            head.add(label(gpu_title(m, name), "heading"))
            head.pack_start(label(model, "strong", clip=True), True, True, 0)
            details = Gtk.Button(label=tr("Details") + "   ›")
            details.connect("clicked", lambda _, n=name: select(("gpu", n)))
            head.add(details)
            panel.add(head)
            panel.add(self.value(None, lambda data, n=name: gpu_info(m, n, data), "muted"))
            panel.add(self.chart([(name + ".busy", GPU), (name + ".vram", RAM)], 82))
            fields = self.gpu_fields(name)
            fields.insert(1, (tr("GPU memory"), name + ".vram", percent, RAM))
            row = box(spacing=12)
            for title, key, formatter, tint in fields:
                column = box(True, 4)
                column.add(title if isinstance(title, Gtk.Label) else label(title, "muted"))
                column.add(self.value(key, formatter, "strong", tint))
                row.pack_start(column, True, True, 0)
            panel.add(row)
            self.body.add(panel)

    def interface(self, m, name):
        self.title(tr("Network"), name)
        key = name + "."
        self.stats((tr("Receive"), key + "rx", rate, NET), (tr("Send"), key + "tx", rate, SECOND),
                   (tr("Link speed"), key + "speed", lambda v: unit(v, "Mbit/s"), None))
        self.graph(tr("Transfer rate"), [(key + "rx", NET, tr("Incoming")), (key + "tx", SECOND, tr("Outgoing"))],
                   230, rates=True)
        self.stats((tr("Total received"), key + "rx_total", size, NET),
                   (tr("Total sent"), key + "tx_total", size, SECOND),
                   ("Status", key + "state", lambda v: {"up": tr("Connected"), "down": tr("Disconnected")}.get(v, "—"), None))

    def disk(self, m, name):
        kind, model, capacity, bus = m.disks[name]
        self.title(name, f"{model}   ·   {kind}   ·   {size(capacity)}")
        self.stats((tr("Active time"), name + ".busy", percent, DISK),
                   (tr("Read"), name + ".read", rate, NET),
                   (tr("Write"), name + ".write", rate, SECOND),
                   (tr("Avg. response time"), name + ".latency", lambda v: unit(v, "ms", 2), None))
        self.graph(tr("Active time"), [(name + ".busy", DISK, "")], 112)
        self.graph(tr("Throughput"), [(name + ".read", NET, tr("Read")), (name + ".write", SECOND, tr("Write"))],
                   112, rates=True)
        line = box(spacing=16)
        line.pack_start(label(tr("Disk space"), "heading"), True, True, 0)
        line.add(label(bus, "muted"))
        line.add(self.value(name + ".iops", lambda v: unit(v, "IOPS"), "muted"))
        self.body.add(line)
        if not m.volumes.get(name):
            self.body.add(label(tr("No directly mounted partition found."), "muted"))
        self.space_labels[name] = {}
        for path, *_ in m.volumes.get(name, []):
            row = box(spacing=14, css="panel compact")
            row.pack_start(label(path, "strong", clip=True), True, True, 0)
            fields = (label(css="muted"), label(css="muted"), label(css="strong"))
            self.space_labels[name][path] = fields
            for field in fields:
                row.add(field)
            self.body.add(row)

    def drives(self, m, select):
        count = len(m.disks)
        drives = tr("1 drive") if count == 1 else tr("{count} drives").format(count=count)
        self.title(tr("Drives"), drives + "   ·   " + tr("Last {seconds} seconds").format(seconds=SPAN))
        self.stats((tr("Total read"), "all.read", rate, NET), (tr("Total write"), "all.write", rate, SECOND),
                   (tr("I/O operations"), "all.iops", lambda v: unit(v, "IOPS"), None))
        rows = box(True, 9)
        header = box(spacing=14, margin_start=16, margin_end=16)
        groups = [Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL) for _ in range(6)]
        for col, heading in enumerate((tr("Drive"), tr("History"), tr("Active time"), tr("Read"), tr("Write"), "")):
            item = label(heading, "muted", 0 if col < 2 else 1)
            groups[col].add_widget(item)
            header.pack_start(item, col == 1, True, 0)
        rows.add(header)
        for name, (kind, model, capacity, bus) in m.disks.items():
            button = style(Gtk.Button(tooltip_text=model), "panel row")
            button.connect("clicked", lambda _, n=name: select(("disk", n)))
            row = box(spacing=14)
            info = box(True, 5)
            volumes = m.volumes.get(name)
            mount = "   ·   " + volumes[0][0] if volumes else ""
            info.add(label(f"{name}   ·   {kind}" + mount, "strong", clip=True))
            info.add(label(f"{size(capacity)}   ·   {model}", "muted", clip=True))
            info.set_size_request(200, -1)
            plot = self.chart([(name + ".busy", DISK)], 48, mini=True)
            plot.set_size_request(100, 48)
            cells = (info, plot, self.value(name + ".busy", percent, "strong", DISK, 1),
                     self.value(name + ".read", rate, "strong", NET, 1),
                     self.value(name + ".write", rate, "strong", SECOND, 1), label("›", "heading"))
            for col, cell in enumerate(cells):
                groups[col].add_widget(cell)
                if col in (3, 4):
                    cell.set_size_request(85, -1)
                row.pack_start(cell, col == 1, True, 0)
            button.add(row)
            rows.add(button)
        self.body.add(rows)


class Performance(Gtk.Box):
    def __init__(self):
        super().__init__()
        style(self, "performance")
        self.rail = box(True, 3, margin=12)
        sidebar = style(scroll(self.rail), "rail")
        sidebar.set_size_request(268, -1)
        self.pack_start(sidebar, False, False, 0)
        self.content = box(True)
        self.pack_start(self.content, True, True, 0)
        self.current = ("drives", "")
        self.model = self.signature = self.view = None
        self.monitor = Monitor()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="hardware")
        self.running = self.stopped = False
        self.tick = None
        self.connect("map", self.sync_animation)
        self.connect("unmap", self.sync_animation)
        self.connect("realize", self.on_realized)
        self.content.add(label(tr("Collecting data …"), "muted", 0.5))
        self.refresh()

    def on_realized(self, *_):
        self.get_toplevel().connect("window-state-event", self.sync_animation)

    def sync_animation(self, *_):
        visible = not self.stopped and is_showing(self)
        if visible and self.tick is None:
            self.tick = self.add_tick_callback(self.animate)
        elif not visible and self.tick is not None:
            self.remove_tick_callback(self.tick)
            self.tick = None

    def animate(self, widget, clock):
        if self.view:
            now = clock.get_frame_time() / 1_000_000
            for view in (self.navigation, self.view):
                for chart in view.charts:
                    chart.animate(now)
        return True

    def refresh(self):
        if not self.running and not self.stopped:
            self.running = True
            self.pool.submit(self.sample).add_done_callback(lambda future: GLib.idle_add(self.receive, future))

    def sample(self):
        self.monitor.sample()
        # The worker replaces metadata and samples, but appends to the same deque.
        snapshot = copy.copy(self.monitor)
        latest = snapshot.history[-1][0]
        # Keep a sample just outside the plot so the line reaches its left edge.
        history = list(snapshot.history)
        first = next(i for i, (stamp, _) in enumerate(history) if latest - stamp <= SPAN)
        snapshot.history = history[max(0, first - 1):]
        return snapshot

    def stop(self):
        self.stopped = True
        self.sync_animation()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def receive(self, future):
        self.running = False
        if self.stopped:
            return False
        try:
            self.model = m = future.result()
        except Exception:
            traceback.print_exc()
            if self.model:
                self.live.set_text(tr("●  Measurement error"))
            else:
                self.content.get_children()[0].set_text(tr("Measurement failed. Retrying …"))
            return False
        total = m.history[-1][1].get("total")
        mounts = {name: [row[0] for row in rows] for name, rows in m.volumes.items()}
        signature = (m.groups, m.cpu_name, m.disks, m.gpus, m.drivers, tuple(m.net), total, mounts)
        if signature != self.signature:
            self.signature = signature
            self.build_rail()
            self.select(self.current if self.current in self.buttons else ("cpu", ""))
        self.live.set_text(tr("●  Partial") if m.unavailable else "●  Live")
        sources = {"cpu": "CPU", "sensors": tr("Sensors"), "ram": "RAM", "gpu": "GPU",
                   "network": tr("Network"), "disks": tr("Drives")}
        self.live.set_tooltip_text(", ".join(sources[k] for k in m.unavailable) or None)
        self.navigation.update(m)
        self.view.update(m)
        return False

    def build_rail(self):
        for widget in self.rail.get_children():
            widget.destroy()
        self.buttons = {}
        self.navigation = View()
        m = self.model
        head = box(margin=8)
        head.pack_start(label("HARDWARE", "eyebrow"), True, True, 0)
        self.live = label("●  Live", "live")
        head.add(self.live)
        self.rail.add(head)
        self.device(("cpu", ""), "CPU", m.cpu_name, [("cpu", CPU)])
        self.device(("memory", ""), "RAM", gib(m.history[-1][1].get("total")), [("ram", RAM)])
        if len(m.gpus) > 1:
            self.group("gpus", tr("Graphics cards"), len(m.gpus))
        for pci, name in m.gpus.items():
            self.device(("gpu", pci), gpu_title(m, pci), name.replace("NVIDIA GeForce ", ""), [(pci + ".busy", GPU)])
        for name in m.net:
            self.device(("net", name), tr("Network"), name, [(name + ".rx", NET), (name + ".tx", SECOND)])
        if m.disks:
            self.group("drives", tr("Drives"), len(m.disks))
            for name, (kind, model, capacity, _) in m.disks.items():
                self.device(("disk", name), name, f"{kind}   ·   {size(capacity)}", [(name + ".busy", DISK)], model)
        self.rail.show_all()

    def group(self, kind, title, count):
        button = style(Gtk.ToggleButton(), "device")
        row = box(spacing=6)
        row.pack_start(label(title, "strong"), True, True, 0)
        row.add(label(tr("All {count}").format(count=count) + "   ›", "muted"))
        button.add(row)
        button.connect("clicked", self.navigate, (kind, ""))
        self.buttons[kind, ""] = button
        self.rail.add(button)

    def device(self, target, title, subtitle, lines, tooltip=None):
        button = style(Gtk.ToggleButton(tooltip_text=tooltip or subtitle), "device")
        row = box(spacing=11)
        plot = self.navigation.chart(lines, 37, rates=len(lines) > 1, mini=True)
        plot.set_hexpand(False)
        plot.set_size_request(59, 37)
        row.add(plot)
        info = box(True, 3)
        head = box(spacing=3)
        head.pack_start(label(title, "strong", clip=True), True, True, 0)
        key, tint = lines[0]
        if target[0] == "gpu":
            head.add(self.navigation.value(None, lambda data: gpu_usage(target[1], data), "strong", tint))
        else:
            head.add(self.navigation.value(key, rate if len(lines) > 1 else percent, "strong", tint))
        info.add(head)
        if len(lines) > 1:
            lower = box()
            lower.pack_start(label(subtitle, "muted", clip=True), True, True, 0)
            lower.add(self.navigation.value(lines[1][0], rate, "muted", SECOND))
            info.add(lower)
        else:
            info.add(label(subtitle, "muted", clip=True))
        row.pack_start(info, True, True, 0)
        button.add(row)
        button.connect("clicked", self.navigate, target)
        self.buttons[target] = button
        self.rail.add(button)

    def navigate(self, button, target):
        if button.get_active() and target != self.current:
            self.select(target)
        elif self.current == target and not button.get_active():
            button.set_active(True)

    def select(self, target):
        self.current = target
        for key, button in self.buttons.items():
            button.set_active(key == target)
        for widget in self.content.get_children():
            widget.destroy()
        self.view = view = View()
        kind, name = target
        m = self.model
        if kind == "cpu":
            view.processor(m)
        elif kind == "memory":
            view.memory(m)
        elif kind == "gpus":
            view.all_graphics(m, self.select)
        elif kind == "gpu":
            view.graphics(m, name)
        elif kind == "net":
            view.interface(m, name)
        elif kind == "disk":
            view.disk(m, name)
        else:
            view.drives(m, self.select)
        view.update(m)
        self.content.pack_start(scroll(view.body), True, True, 0)
        self.content.show_all()
