"""The live performance page. Only the GTK main thread touches widgets."""
import copy
from concurrent.futures import ThreadPoolExecutor
import traceback

from gi.repository import GLib, Gtk, Pango
from superlight import format_size

from charts import Chart, CPU, RAM, DISK, GPU, NET, SECOND, percent, rate, unit
from hardware import Monitor, SPAN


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


class View:
    """Bindings and plots live as long as their containing view."""
    def __init__(self):
        self.body = box(True, 15, margin=24)
        self.labels = []
        self.charts = []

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
        for item, key, formatter, tint in self.labels:
            text = formatter(values.get(key))
            if tint:
                item.set_markup(tinted(text, tint))
            else:
                item.set_text(text)
        for chart in self.charts:
            chart.update(m.history)

    def title(self, title, caption):
        row = box(spacing=16)
        row.add(label(title, "title"))
        row.pack_start(label(caption, "muted", 1, clip=True), True, True, 0)
        self.body.add(row)

    def stats(self, *items):
        row = box(spacing=10, homogeneous=True)
        for title, key, formatter, tint in items:
            panel = box(True, 5, "panel compact")
            panel.add(label(title, "muted"))
            panel.add(self.value(key, formatter, "number", tint))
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
            graph.connect_after("draw", lambda *_: limit.set_text(rate(graph.limit)))
        panel.pack_start(graph, True, True, 0)
        axis = box()
        axis.pack_start(label("vor 60 s", "muted"), True, True, 0)
        axis.add(label("Jetzt", "muted"))
        panel.add(axis)
        self.body.pack_start(panel, True, True, 0)

    def processor(self, m):
        self.title("CPU", m.cpu_name)
        self.stats(("Auslastung", "cpu", percent, CPU),
                   ("Takt Ø", "freq", lambda v: unit(v, "GHz", 2), None),
                   ("Temperatur", "temp", lambda v: unit(v, "°C"), None),
                   ("Kerne / Threads", "", lambda _: f"{len(m.groups)} / {len(m.cores)}", None))
        self.graph("Gesamtauslastung", [("cpu", CPU, "")], 122)
        self.body.add(label("Auslastung pro Kern", "heading"))
        grid = Gtk.Grid(column_homogeneous=True, column_spacing=10, row_spacing=10)
        for index, siblings in enumerate(m.groups):
            key = f"core{index}"
            panel = box(True, 5, "panel compact")
            head = box()
            head.pack_start(label(f"Kern {index + 1}", "strong"), True, True, 0)
            head.add(self.value(key, tint=CPU, css="strong"))
            panel.add(head)
            panel.add(self.chart([(key, CPU)], 43, mini=True))
            for name in siblings:
                line = box()
                line.pack_start(label("CPU " + name[3:], "muted"), True, True, 0)
                line.add(self.value(name, css="muted"))
                panel.add(line)
            grid.attach(panel, index % 4, index // 4, 1, 1)
        self.body.add(grid)

    def memory(self, m):
        self.title("Arbeitsspeicher", gib(m.history[-1][1]["total"]) + " RAM")
        self.stats(("Auslastung", "ram", percent, RAM), ("Belegt", "used", gib, None),
                   ("Gesamt", "total", gib, None))
        self.graph("Arbeitsspeicher", [("ram", RAM, "")])
        self.stats(("Swap", "swap", percent, SECOND), ("Belegt", "swap_used", gib, None),
                   ("Gesamt", "swap_total", gib, None))
        self.graph("Auslagerungsspeicher", [("swap", SECOND, "")], 120)

    def graphics(self, m, name):
        self.title("GPU", m.gpus[name])
        key = name + "."
        if m.history[-1][1].get(key + "busy") is None:
            self.body.add(label("Der Grafiktreiber liefert aktuell keine Auslastung.", "warning"))
        self.stats(("Auslastung", key + "busy", percent, GPU),
                   ("Temperatur", key + "temp", lambda v: unit(v, "°C"), None),
                   ("Leistung", key + "power", lambda v: unit(v, "W", 1), None))
        self.graph("GPU-Auslastung", [(key + "busy", GPU, "")])
        self.stats(("Grafikspeicher", key + "vram", percent, RAM),
                   ("Belegt", key + "used", vram, None), ("Gesamt", key + "total", vram, None))
        self.graph("Grafikspeicher", [(key + "vram", RAM, "")], 120)

    def interface(self, m, name):
        self.title("Netzwerk", name)
        key = name + "."
        self.stats(("Empfangen", key + "rx", rate, NET), ("Gesendet", key + "tx", rate, SECOND),
                   ("Verbindung", key + "speed", lambda v: unit(v, "Mbit/s"), None))
        self.graph("Übertragungsrate", [(key + "rx", NET, "Empfang"), (key + "tx", SECOND, "Versand")],
                   230, rates=True)
        self.stats(("Empfangen gesamt", key + "rx_total", size, NET),
                   ("Gesendet gesamt", key + "tx_total", size, SECOND),
                   ("Status", key + "state", lambda v: {"up": "Verbunden", "down": "Getrennt"}.get(v, "—"), None))

    def disk(self, m, name):
        kind, model, capacity, bus = m.disks[name]
        self.title(name, f"{model}   ·   {kind}   ·   {size(capacity)}")
        self.stats(("Aktive Zeit", name + ".busy", percent, DISK),
                   ("Lesen", name + ".read", rate, NET),
                   ("Schreiben", name + ".write", rate, SECOND),
                   ("Antwortzeit Ø", name + ".latency", lambda v: unit(v, "ms", 2), None))
        self.graph("Aktive Zeit", [(name + ".busy", DISK, "")], 112)
        self.graph("Datendurchsatz", [(name + ".read", NET, "Lesen"), (name + ".write", SECOND, "Schreiben")],
                   112, rates=True)
        line = box(spacing=16)
        line.pack_start(label("Speicherplatz", "heading"), True, True, 0)
        line.add(label(bus, "muted"))
        line.add(self.value(name + ".iops", lambda v: unit(v, "IOPS"), "muted"))
        self.body.add(line)
        if not m.volumes.get(name):
            self.body.add(label("Keine direkt eingebundene Partition gefunden.", "muted"))
        for path, used, free, fill in m.volumes.get(name, []):
            row = box(spacing=14, css="panel compact")
            row.pack_start(label(path, "strong", clip=True), True, True, 0)
            row.add(label(size(used) + " belegt", "muted"))
            row.add(label(size(free) + " frei", "muted"))
            row.add(label(percent(fill), "strong"))
            self.body.add(row)

    def drives(self, m, select):
        self.title("Laufwerke", f"{len(m.disks)} Datenträger   ·   Letzte 60 Sekunden")
        self.stats(("Lesen gesamt", "all.read", rate, NET), ("Schreiben gesamt", "all.write", rate, SECOND),
                   ("E/A-Vorgänge", "all.iops", lambda v: unit(v, "IOPS"), None))
        rows = box(True, 9)
        header = box(spacing=14, margin_start=16, margin_end=16)
        groups = [Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL) for _ in range(6)]
        for col, heading in enumerate(("Datenträger", "Verlauf", "Aktive Zeit", "Lesen", "Schreiben", "")):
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
        self.content.add(label("Messwerte werden erfasst …", "muted", 0.5))
        self.refresh()

    def refresh(self):
        if not self.running and not self.stopped:
            self.running = True
            self.pool.submit(self.sample).add_done_callback(lambda future: GLib.idle_add(self.receive, future))

    def sample(self):
        self.monitor.sample()
        # The worker replaces metadata and samples, but appends to the same deque.
        snapshot = copy.copy(self.monitor)
        latest = snapshot.history[-1][0]
        snapshot.history = [(t, data) for t, data in snapshot.history if latest - t <= SPAN]
        return snapshot

    def stop(self):
        self.stopped = True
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
                self.live.set_text("●  Messfehler")
            else:
                self.content.get_children()[0].set_text("Messung fehlgeschlagen. Neuer Versuch läuft …")
            return False
        status = tuple(m.history[-1][1].get(name + ".busy") is None for name in m.gpus)
        signature = (m.groups, m.disks, m.gpus, tuple(m.net), status)
        if signature != self.signature:
            self.signature = signature
            self.build_rail()
            self.select(self.current if self.current in self.buttons else ("cpu", ""))
        elif self.current[0] == "disk" and self.volumes != m.volumes:
            self.select(self.current)
        self.live.set_text("●  Live")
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
        self.device(("memory", ""), "RAM", gib(m.history[-1][1]["total"]), [("ram", RAM)])
        for pci, name in m.gpus.items():
            self.device(("gpu", pci), "GPU", name.replace("NVIDIA GeForce ", ""), [(pci + ".busy", GPU)])
        for name in m.net:
            self.device(("net", name), "Netzwerk", name, [(name + ".rx", NET), (name + ".tx", SECOND)])
        if m.disks:
            all_drives = style(Gtk.ToggleButton(), "device")
            row = box(spacing=6)
            row.pack_start(label("Laufwerke", "strong"), True, True, 0)
            row.add(label(f"Alle {len(m.disks)}   ›", "muted"))
            all_drives.add(row)
            all_drives.connect("clicked", self.navigate, ("drives", ""))
            self.buttons["drives", ""] = all_drives
            self.rail.add(all_drives)
            for name, (kind, model, capacity, _) in m.disks.items():
                self.device(("disk", name), name, f"{kind}   ·   {size(capacity)}", [(name + ".busy", DISK)], model)
        self.rail.show_all()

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
        self.volumes = m.volumes
        if kind == "cpu":
            view.processor(m)
        elif kind == "memory":
            view.memory(m)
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
