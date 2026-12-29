# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Read-only hardware sampling for the Superlight performance view."""
import time
from collections import defaultdict, deque
from pathlib import Path
from types import SimpleNamespace

import psutil

from gpu import Graphics
from sampling import Probe, command, json_result, number, read

try:
    from superlight import common_proc as proc
    from superlight.common_disk import read_mounts
except (ImportError, ValueError, OSError):
    proc = None

    def read_mounts():
        return [SimpleNamespace(path=p.mountpoint, device=p.device)
                for p in psutil.disk_partitions() if p.device.startswith("/dev/")]


SYS = Path("/sys")
SPAN = 60
IGNORED = getattr(proc, "IGNORED_DISKS", ("loop", "ram", "zram", "dm-", "md", "sr", "fd", "nbd"))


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
    output = command(["lsblk", "-Jbd", "-o", "NAME,TYPE,MODEL,SIZE,ROTA,TRAN"])
    devices = json_result(output).get("blockdevices")
    if not isinstance(devices, list):
        devices = []
    by_name = {d["name"]: d for d in devices if isinstance(d, dict) and isinstance(d.get("name"), str)}
    disks = {}
    for name in names:
        base = SYS / "block" / name
        device = by_name.get(name, {})
        rotational = str(device.get("rota", read(base / "queue/rotational"))).lower()
        media = {"true": "HDD", "1": "HDD", "false": "SSD", "0": "SSD"}
        kind = "NVMe" if name.startswith("nvme") else media.get(rotational, "—")
        model = str(device.get("model") or read(base / "device/model") or name)
        size = number(device.get("size"))
        if size is None:
            sectors = number(read(base / "size"), 0, 2**54)
            size = sectors * 512 if sectors is not None else None
        if size is not None:
            size = int(size)
        disks[name] = (kind, model, size, str(device.get("tran") or "").upper())
    return disks


def network():
    # The kernel exposes the same counters as ip -s link, including USB adapters.
    result = {}
    for path in sorted((SYS / "class/net").glob("*")):
        if path.name == "lo":
            continue
        try:
            result[path.name] = tuple(int(read(path / "statistics" / field))
                                      for field in ("rx_bytes", "tx_bytes"))
        except (OSError, ValueError):
            continue
    return result


def mounted_space(disks):
    volumes = defaultdict(list)
    seen = set()
    for mount in sorted(read_mounts(), key=lambda item: len(item.path)):
        try:
            device = Path(mount.device).resolve().name
            if device in seen:
                continue
            drive = device if device in disks else (SYS / "class/block" / device).resolve().parent.name
            if drive not in disks:
                continue
            space = psutil.disk_usage(mount.path)
        except (OSError, ValueError, RuntimeError, psutil.Error):
            continue
        seen.add(device)
        volumes[drive].append((mount.path, space.used, space.free, space.percent))
    return dict(volumes)


def cpu_counters():
    if hasattr(proc, "read_core_times"):
        return proc.read_core_times()
    cores = {}
    for i, times in enumerate(psutil.cpu_times(percpu=True)):
        total = sum(v for k, v in times._asdict().items() if k not in ("guest", "guest_nice"))
        cores[f"cpu{i}"] = times.idle + getattr(times, "iowait", 0), total
    return cores


def memory():
    if hasattr(proc, "read_memory_usage"):
        used, total, swap, capacity = proc.read_memory_usage()
    else:
        ram, paging = psutil.virtual_memory(), psutil.swap_memory()
        used, total = ram.total - ram.available, ram.total
        swap, capacity = paging.used, paging.total
    return dict(ram=ratio(used, total), used=used, total=total,
                swap=ratio(swap, capacity), swap_used=swap, swap_total=capacity)


def cpu_sensors():
    # Reading all hwmon temperatures can wake a sleeping discrete GPU.
    temps = []
    for chip in (SYS / "class/hwmon").glob("hwmon*"):
        if read(chip / "name") in ("coretemp", "k10temp", "zenpower"):
            value = number(read(chip / "temp1_input"), -50000, 200000)
            if value is not None:
                temps.append(value / 1000)
    try:
        freq = psutil.cpu_freq()
    except (OSError, ValueError, NotImplementedError, psutil.Error):
        freq = None
    return {"freq": freq.current / 1000 if freq else None, "temp": max(temps, default=None)}


class Monitor:
    def __init__(self):
        self.history = deque(maxlen=125)
        self.cores = {}
        self.groups = []
        self.cpu_name = "CPU"
        self.disks = {}
        self.volumes = {}
        self.next_space_check = 0
        self.io = {}
        self.net = {}
        self.last_disk = self.last_net = None
        self.graphics = Graphics()
        self.gpus = {}
        self.drivers = {}
        self.jobs = defaultdict(Probe)
        self.unavailable = ()

    def processors(self):
        cores = cpu_counters()
        groups = topology(cores) if cores.keys() != self.cores.keys() else self.groups
        name = self.cpu_name
        if not self.cores:
            name = next((line.split(":", 1)[1].strip() for line in read(Path("/proc/cpuinfo")).splitlines()
                         if line.startswith("model name") and ":" in line), "CPU")
            name = name.replace("(R)", "").replace("(TM)", "").split(" CPU @")[0]
        values = {"cpu": cpu_load(cores, self.cores, cores)}
        for name_id in cores:
            values[name_id] = cpu_load(cores, self.cores, [name_id])
        return values, {"cpu_name": name, "cores": cores, "groups": groups}

    def storage(self):
        now = time.monotonic()
        seconds = now - self.last_disk if self.last_disk is not None else 0
        counters = psutil.disk_io_counters(perdisk=True, nowrap=False) or {}
        names = sorted(n for n in counters if not n.startswith(IGNORED) and (SYS / "block" / n).is_dir())
        disks = disk_info(names) if names != list(self.disks) else self.disks
        data = {}
        for name in names:
            stats = disk_stats(counters[name], self.io.get(name), seconds)
            data.update({f"{name}.{key}": value for key, value in stats.items()})
        for key in ("read", "write", "iops"):
            values = [data.get(f"{name}.{key}") for name in names]
            if values and None not in values:
                data["all." + key] = sum(values)
        return data, {"disks": disks, "io": counters, "last_disk": now}

    def interfaces(self):
        now = time.monotonic()
        seconds = now - self.last_net if self.last_net is not None else 0
        interfaces = network()
        data = {}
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
        return data, {"net": interfaces, "last_net": now}

    def video(self):
        names, drivers, data = self.graphics.sample()
        return data, {"gpus": names, "drivers": drivers}

    def sample(self):
        now = time.monotonic()
        sources = {"cpu": self.processors, "ram": memory, "sensors": cpu_sensors,
                   "disks": self.storage, "network": self.interfaces, "gpu": self.video}
        for key, function in sources.items():
            self.jobs[key].start(function)
        # One shared time budget for all sources. Never wait for a disk mount
        # or a driver to finish before publishing the other measurements.
        deadline = now + 0.45
        data, failed = {}, []
        old_disks = self.disks
        for key in sources:
            result = self.jobs[key].collect(deadline)
            if result is None:
                failed.append(key)
                continue
            if key in ("ram", "sensors"):
                data.update(result)
            else:
                values, metadata = result
                data.update(values)
                self.__dict__.update(metadata)
        if old_disks != self.disks:
            self.next_space_check = 0
            self.volumes = {}
        if now >= self.next_space_check:
            volumes = self.jobs["volumes"]
            volumes.start(mounted_space, self.disks)
            self.volumes = volumes.collect(time.monotonic() + 0.03) or {}
            self.next_space_check = now + (15 if volumes.future is None else 1)
        self.unavailable = tuple(failed)
        self.history.append((now, data))
        return data
