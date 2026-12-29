# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Read-only hardware sampling for the Superlight performance view."""
import csv
import json
import re
import shutil
import subprocess
import time
from collections import defaultdict, deque
from pathlib import Path

import psutil
from superlight import common_proc as proc
from superlight.common_disk import read_mounts

SYS = Path("/sys")
SPAN = 60


def read(path, default=""):
    try:
        return proc.read_text(path)
    except OSError:
        return default


def number(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def command(args):
    try:
        return subprocess.check_output(args, timeout=0.85, stderr=subprocess.DEVNULL,
                                       text=True, errors="replace")
    except (OSError, subprocess.SubprocessError):
        return ""


def delta(new, old):
    if old is not None and new is not None and new >= old:
        return new - old
    return None


def ratio(part, total):
    if part is not None and total:
        return min(100, max(0, 100 * part / total))
    return None


def cpu_load(current, previous, names):
    # Sum ticks before dividing so the two siblings of a core get equal time weight.
    idle = total = 0
    for name in names:
        if name in previous and name in current:
            idle += current[name][0] - previous[name][0]
            total += current[name][1] - previous[name][1]
    return ratio(total - idle, total) if total > 0 else None


def topology(names):
    cores = defaultdict(list)
    for name in names:
        base = SYS / "devices/system/cpu" / name / "topology"
        siblings = read(base / "thread_siblings_list") or name
        cores[siblings].append(name)
    return list(cores.values())


def disk_stats(current, previous, seconds):
    if previous is None or seconds <= 0:
        return {}
    busy = delta(current.busy_time, previous.busy_time)
    stats = {"busy": ratio(busy, seconds * 1000)}
    for op in ("read", "write"):
        amount = delta(getattr(current, op + "_bytes"), getattr(previous, op + "_bytes"))
        stats[op] = amount / seconds if amount is not None else None
    count = delta(current.read_count + current.write_count, previous.read_count + previous.write_count)
    duration = delta(current.read_time + current.write_time, previous.read_time + previous.write_time)
    stats["iops"] = count / seconds if count is not None else None
    stats["latency"] = duration / count if count and duration is not None else None
    return stats


def disk_info(names):
    try:
        devices = json.loads(command(["lsblk", "-Jbd", "-o", "NAME,TYPE,MODEL,SIZE,ROTA,TRAN"]))["blockdevices"]
    except (ValueError, KeyError):
        devices = []
    by_name = {d["name"]: d for d in devices}
    disks = {}
    for name in names:
        base = SYS / "block" / name
        device = by_name.get(name, {})
        rotational = device.get("rota", read(base / "queue/rotational") == "1")
        kind = "NVMe" if name.startswith("nvme") else "HDD" if rotational else "SSD"
        model = device.get("model") or read(base / "device/model") or name
        size = device.get("size") or int(read(base / "size", "0")) * 512
        disks[name] = (kind, model, size, (device.get("tran") or "").upper())
    return disks


def network():
    # The kernel exposes the same counters as ip -s link, including USB adapters.
    result = {}
    for path in sorted((SYS / "class/net").glob("*")):
        if path.name == "lo":
            continue
        try:
            result[path.name] = tuple(int(proc.read_text(path / "statistics" / field))
                                      for field in ("rx_bytes", "tx_bytes"))
        except (OSError, ValueError):
            continue
    return result


def mounted_space(disks):
    volumes = defaultdict(list)
    seen = set()
    for mount in sorted(read_mounts(), key=lambda item: len(item.path)):
        device = Path(mount.device).resolve().name
        if device in seen:
            continue
        drive = device if device in disks else (SYS / "class/block" / device).resolve().parent.name
        if drive not in disks:
            continue
        try:
            space = psutil.disk_usage(mount.path)
        except OSError:
            continue
        seen.add(device)
        volumes[drive].append((mount.path, space.used, space.free, space.percent))
    return dict(volumes)


def gpu_cards():
    cards = {}
    for card in sorted((SYS / "class/drm").glob("card[0-9]*")):
        if not card.name[4:].isdigit():
            continue
        device = (card / "device").resolve()
        name = proc.gpu_name(str(device))
        if read(device / "vendor") == "0x10de":
            info = read(Path("/proc/driver/nvidia/gpus") / device.name / "information")
            match = re.search(r"Model:\s*([^\n]+)", info)
            if match:
                name = match[1]
        cards[device.name] = (name, device)
    return cards


def nvidia_stats(output):
    for row in csv.reader(output.splitlines(), skipinitialspace=True):
        if len(row) != 7:
            continue
        # NVIDIA reports an eight-digit PCI domain, sysfs uses four.
        pci, name, *fields = row
        busy, used, total, temp, power = map(number, fields)
        yield pci.lower()[-12:], name, {"busy": busy, "used": used, "total": total,
                                        "temp": temp, "power": power}


class Monitor:
    def __init__(self):
        self.history = deque(maxlen=125)
        self.last = None
        self.cores = {}
        self.groups = []
        self.cpu_name = next((line.split(":", 1)[1].strip() for line in read("/proc/cpuinfo").splitlines()
                              if line.startswith("model name")), "CPU")
        self.cpu_name = self.cpu_name.replace("(R)", "").replace("(TM)", "").split(" CPU @")[0]
        self.disks = {}
        self.volumes = {}
        self.next_space_check = 0
        self.io = {}
        self.net = {}
        self.cards = gpu_cards()
        self.smi = shutil.which("nvidia-smi") if any(
            read(path / "vendor") == "0x10de" for _, path in self.cards.values()) else None
        self.gpus = {}

    def sample(self):
        now = time.monotonic()
        seconds = now - self.last if self.last is not None else 0
        data = {}
        cores = proc.read_core_times()
        if cores.keys() != self.cores.keys():
            self.groups = topology(cores)
        data["cpu"] = cpu_load(cores, self.cores, cores)
        for i, group in enumerate(self.groups):
            data[f"core{i}"] = cpu_load(cores, self.cores, group)
        for name in cores:
            data[name] = cpu_load(cores, self.cores, [name])
        self.cores = cores
        try:
            freq = psutil.cpu_freq()
            data["freq"] = freq.current / 1000 if freq else None
            sensors = psutil.sensors_temperatures()
            for key in proc.TEMPERATURE_CHIPS["cpu"]:
                if sensors.get(key):
                    data["temp"] = sensors[key][0].current
                    break
        except (OSError, ValueError, NotImplementedError):
            pass
        used, total, swap, capacity = proc.read_memory_usage()
        data.update(ram=ratio(used, total), used=used, total=total,
                    swap=ratio(swap, capacity), swap_used=swap, swap_total=capacity)

        counters = psutil.disk_io_counters(perdisk=True, nowrap=False)
        names = sorted(n for n in counters if not n.startswith(proc.IGNORED_DISKS)
                       and (SYS / "block" / n).is_dir())
        if names != list(self.disks):
            self.disks = disk_info(names)
            self.next_space_check = 0
        if now >= self.next_space_check:
            self.volumes = mounted_space(self.disks)
            self.next_space_check = now + 15
        for name in names:
            stats = disk_stats(counters[name], self.io.get(name), seconds)
            data.update({f"{name}.{key}": value for key, value in stats.items()})
        for key in ("read", "write", "iops"):
            values = [data.get(f"{name}.{key}") for name in names]
            if values and None not in values:
                data["all." + key] = sum(values)
        self.io = counters
        interfaces = network()
        for name, pair in interfaces.items():
            for i, key in enumerate(("rx", "tx")):
                data[f"{name}.{key}_total"] = pair[i]
                diff = delta(pair[i], self.net.get(name, (None, None))[i])
                if diff is not None and seconds:
                    data[f"{name}.{key}"] = diff / seconds
            base = SYS / "class/net" / name
            speed = number(read(base / "speed"))
            data[f"{name}.speed"] = speed if speed and speed > 0 else None
            data[f"{name}.state"] = read(base / "operstate")
        self.net = interfaces
        self.last = now
        self.read_gpus(data)
        self.history.append((now, data))
        return data

    def read_gpus(self, data):
        self.gpus = {pci: name for pci, (name, _) in self.cards.items()}
        for pci, (_, device) in self.cards.items():
            data[pci + ".busy"] = number(read(device / "gpu_busy_percent"))
            for key in ("total", "used"):
                size = number(read(device / ("mem_info_vram_" + key)))
                if size is not None:
                    data[pci + "." + key] = size / 2**20
        if self.smi:
            fields = "pci.bus_id,name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw"
            for pci, name, readings in nvidia_stats(command(
                    [self.smi, "--query-gpu=" + fields, "--format=csv,noheader,nounits"])):
                self.gpus[pci] = name
                data.update({f"{pci}.{key}": value for key, value in readings.items()})
        for pci in self.gpus:
            data[pci + ".vram"] = ratio(data.get(pci + ".used"), data.get(pci + ".total"))
