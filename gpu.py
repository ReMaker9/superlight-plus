# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Per-device Linux GPU telemetry. All paths and helper commands are read-only."""
import csv
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import time

try:
    from superlight import common_proc as proc
except (ImportError, ValueError, OSError):
    proc = None
from sampling import Probe, command, json_result, number, read


PCI = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")
VENDORS = {"0x8086": "Intel", "0x1002": "AMD", "0x10de": "NVIDIA"}
MIB = 2 ** 20


@dataclass(frozen=True)
class Card:
    key: str
    device: Path
    drm: Path
    driver: str
    vendor: str
    model: str


def children(folder, pattern):
    try:
        return sorted(folder.glob(pattern))
    except OSError:
        return []


def discover(root=Path("/sys")):
    """Use PCI addresses as identities, including NVIDIA without a DRM node."""
    cards = {}
    paths = children(root / "class/drm", "card[0-9]*")
    for card in paths:
        if not card.name[4:].isdigit():
            continue
        try:
            device = (card / "device").resolve(strict=True)
        except (OSError, RuntimeError):
            continue
        key = device.name.lower() if PCI.fullmatch(device.name.lower()) else card.name
        cards[key] = (device, card)
    # Headless cards may have a PCI driver but no display connector or card node.
    for path in children(root / "bus/pci/devices", "*"):
        key = path.name.lower()
        if key in cards or not PCI.fullmatch(key):
            continue
        if read(path / "class").startswith("0x03") and read(path / "vendor") in VENDORS:
            cards[key] = (path, path / "drm")
    result = {}
    for key, (device, card) in sorted(cards.items()):
        vendor = read(device / "vendor").lower()
        driver = next((line[7:] for line in read(device / "uevent").splitlines()
                       if line.startswith("DRIVER=")), "")
        if not driver:
            try:
                driver = (device / "driver").readlink().name
            except OSError:
                pass
        if driver in ("vfio-pci", "pci-stub"):
            continue
        try:
            model = (proc.gpu_name(str(device)) if hasattr(proc, "gpu_name") else "") or ""
        except (OSError, ValueError, UnicodeError):
            model = ""
        awake = read(device / "power/runtime_status") not in ("suspended", "suspending")
        if not model and awake:
            model = read(device / "product_name")
        if vendor == "0x10de" and root == Path("/sys") and awake:
            info = read(Path("/proc/driver/nvidia/gpus") / key / "information")
            match = re.search(r"Model:[ \t]*([^\n]+)", info)
            if match:
                model = match[1].strip()
        brand = VENDORS.get(vendor, "")
        if brand and brand.lower() not in model.lower():
            model = (brand + " " + model).strip()
        result[key] = Card(key, device, card, driver, vendor, model or key)
    return result


def nvidia_stats(output):
    for line in output.splitlines():
        try:
            row = next(csv.reader([line], skipinitialspace=True))
        except (csv.Error, StopIteration):
            continue
        if len(row) not in (7, 11):
            continue
        pci, name, busy, used, total, temp, power, *extra = row
        pci = pci.lower().removeprefix("0000") if len(pci) == 16 else pci.lower()
        if not PCI.fullmatch(pci):
            continue
        values = dict(busy=number(busy, 0, 100), used=number(used), total=number(total),
                      temp=number(temp, -50, 200), power=number(power, 0, 100000))
        if extra:
            core, memory, fan, uuid = extra
            values.update(clock=number(core, 0, 100000), mem_clock=number(memory, 0, 100000),
                          fan_pct=number(fan, 0, 200))
            if re.fullmatch(r"GPU-[0-9a-fA-F-]{36}", uuid):
                values["uuid"] = uuid
        yield pci, name.strip(), values


def intel_stats(output):
    metrics = json_result(output).get("device_level")
    if not isinstance(metrics, list):
        return {}
    fields = {"GPU_UTILIZATION": ("busy", 100), "GPU_CORE_TEMPERATURE": ("temp", 200),
              "POWER": ("power", 100000), "GPU_FREQUENCY": ("clock", 100000),
              "MEMORY_FREQUENCY": ("mem_clock", 100000), "MEMORY_USED": ("used", 1e9),
              "MEMORY_UTILIZATION": ("vram", 100)}
    data = {}
    for metric in metrics:
        if not isinstance(metric, dict):
            continue
        field = fields.get(str(metric.get("metrics_type")).removeprefix("XPUM_STATS_"))
        if field:
            key, limit = field
            value = number(metric.get("value", metric.get("avg")), 0, limit)
            if value is not None:
                data[key] = value
    return data


def first_number(*paths, low=0, high=1e18):
    for path in paths:
        value = number(read(path), low, high)
        if value is not None:
            return value
    return None


def active_clock(path):
    # Older amdgpu drivers mark the active DPM state with an asterisk.
    for line in read(path).splitlines():
        match = re.search(r"([0-9.]+)\s*MHz\s*\*", line, re.I)
        if match:
            return number(match[1], 0, 100000)


class Device:
    def __init__(self, card):
        self.card = card
        self.counters = {}
        self.probe = Probe()
        self.tool = Probe()
        self.next_fan = 0
        self.legacy = False
        self.capacity = None
        self.next_capacity = 0
        self.last_tool = None
        self.model = card.model
        nvidia = card.driver == "nvidia" or (not card.driver and card.vendor == "0x10de")
        self.smi = shutil.which("nvidia-smi") if nvidia else None
        self.settings = shutil.which("nvidia-settings") if self.smi and os.getenv("DISPLAY") else None
        self.xpu = shutil.which("xpu-smi") if card.driver in ("xe", "i915") else None

    def change(self, path, value, now):
        if value is None:
            return None
        old = self.counters.get(path)
        self.counters[path] = now, value
        if old and 0 < now - old[0] <= 5 and value >= old[1]:
            return (value - old[1]) / (now - old[0])
        return None

    def intel_idle(self, now):
        # RC6/GT idle is a power state, not an engine utilization counter.
        root, drm = self.card.device, self.card.drm
        if self.card.driver == "xe":
            gt = root / "tile0/gt0"
            if "mc" in read(gt / "gtidle/name").lower():
                gt = root / "tile0/gt1"
            idle = first_number(gt / "gtidle/idle_residency_ms")
            clock = first_number(gt / "freq0/act_freq", gt / "freq0/cur_freq", high=100000)
        else:
            gt = drm / "gt/gt0"
            idle = first_number(gt / "rc6_residency_ms", drm / "power/rc6_residency_ms")
            enabled = read(gt / "rc6_enable") or read(drm / "power/rc6_enable")
            if enabled in ("0", "0x0"):
                idle = None
                self.counters.pop("idle", None)
            if idle is not None:
                for state in ("rc6p", "rc6pp"):
                    idle += first_number(gt / (state + "_residency_ms"),
                                         drm / "power" / (state + "_residency_ms")) or 0
            clock = first_number(gt / "rps_act_freq_mhz", drm / "gt_act_freq_mhz",
                                 drm / "gt_cur_freq_mhz", high=100000)
        rate = self.change("idle", idle, now)
        if rate is not None and 0 <= rate <= 1050:
            return max(0, 100 - rate / 10), clock
        return None, clock

    def hwmon(self, data, now):
        for hw in children(self.card.device / "hwmon", "hwmon*"):
            temp = first_number(hw / "temp1_input", low=-50000, high=200000)
            if temp is not None:
                data.setdefault("temp", temp / 1000)
            power = first_number(hw / "power1_average", hw / "power1_input", high=1e11)
            if power is None:
                energy = hw / "energy1_input"
                power = self.change(energy, first_number(energy), now)
            if power is not None and 0 <= power <= 1e11:
                data.setdefault("power", power / 1e6)
            fans = [number(read(path), 0, 100000) for path in children(hw, "fan[0-9]*_input")]
            if any(rpm is not None for rpm in fans):
                data.setdefault("fans", tuple(fans))
            for key, index in (("clock", 1), ("mem_clock", 2)):
                hz = first_number(hw / f"freq{index}_input", high=1e11)
                if hz is not None:
                    data.setdefault(key, hz / 1e6)

    def sensors(self):
        now = time.monotonic()
        root = self.card.device
        if read(root / "power/runtime_status") in ("suspended", "suspending"):
            self.counters.clear()
            return {"sleeping": True}
        data = {}
        busy = first_number(root / "gpu_busy_percent", high=100)
        if busy is not None:
            data["busy"] = busy
        for key in ("total", "used"):
            value = first_number(root / ("mem_info_vram_" + key))
            if value is not None:
                data[key] = value / MIB
        self.hwmon(data, now)
        if self.card.driver in ("xe", "i915"):
            estimate, clock = self.intel_idle(now)
            if estimate is not None and "busy" not in data:
                data.update(busy=estimate, estimated=True)
            if clock is not None:
                data["clock"] = clock
        elif self.card.driver in ("amdgpu", "radeon"):
            for key, filename in (("clock", "pp_dpm_sclk"), ("mem_clock", "pp_dpm_mclk")):
                if key not in data:
                    data[key] = active_clock(root / filename)
        return data

    def nvidia(self):
        fields = "pci.bus_id,name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw"
        extra = ",clocks.current.graphics,clocks.current.memory,fan.speed,uuid"
        for extended in ([False] if self.legacy else [True, False]):
            output = command([self.smi, "-i", self.card.key, "--query-gpu=" + fields + (extra if extended else ""),
                              "--format=csv,noheader,nounits"])
            for pci, name, values in nvidia_stats(output):
                if pci != self.card.key:
                    continue
                self.legacy = not extended
                uid = values.pop("uuid", None)
                if self.settings and uid and time.monotonic() >= self.next_fan:
                    text = command([self.settings, "-t", "-q", f"[gpu:{uid}.fan]/GPUCurrentFanSpeedRPM"],
                                   timeout=0.45)
                    fans = tuple(number(line, 0, 100000) for line in text.splitlines())
                    if any(value is not None for value in fans):
                        values["fans"] = fans
                    else:
                        self.next_fan = time.monotonic() + 60
                return name, values
        return None

    def intel(self):
        args = ["-d", self.card.key, "-j"]
        values = intel_stats(command([self.xpu, "stats", *args], timeout=2))
        if not values:
            return None
        if not self.capacity and time.monotonic() >= self.next_capacity:
            self.next_capacity = time.monotonic() + 60
            info = json_result(command([self.xpu, "discovery", *args], timeout=1.5))
            self.capacity = number(info.get("memory_physical_size_byte")) or 0
        if self.capacity:
            values["total"] = self.capacity / MIB
        return "", values

    def start(self):
        self.probe.start(self.sensors)

    def finish(self, deadline):
        data = self.probe.collect(deadline)
        if data is None or data.get("sleeping"):
            self.last_tool = None
            self.tool.collect(0)
            return data
        if (self.smi or self.xpu) and PCI.fullmatch(self.card.key):
            self.tool.start(self.nvidia if self.smi else self.intel)
        return data

    def merge(self, data, deadline):
        if data is None or data.get("sleeping"):
            return data or {}
        result = self.tool.collect(deadline, max_age=4)
        now = time.monotonic()
        if result:
            self.last_tool = now, result
        elif self.tool.future is None:
            self.last_tool = None
        elif self.last_tool and now - self.last_tool[0] < 2:
            result = self.last_tool[1]
        if result:
            name, values = result
            if name:
                self.model = name
            if values.get("busy") is not None:
                data.pop("estimated", None)
            data.update((k, v) for k, v in values.items() if v is not None)
        total, used = data.get("total"), data.get("used")
        if total and used is not None:
            if used <= total:
                data["vram"] = 100 * used / total
            else:
                data.pop("used")
        return data


class Graphics:
    """Rescan DRM devices periodically. Never wait on one card indefinitely."""
    def __init__(self):
        self.devices = {}
        self.next_scan = 0
        self.scan = Probe()

    def sample(self):
        now = time.monotonic()
        if now >= self.next_scan:
            self.scan.start(discover)
        cards = self.scan.collect(now + 0.06, max_age=10)
        if cards is not None:
            self.next_scan = now + 5
            for key, card in cards.items():
                if key not in self.devices or self.devices[key].card != card:
                    self.devices[key] = Device(card)
            self.devices = {key: self.devices[key] for key in cards}
        for device in self.devices.values():
            device.start()
        deadline = time.monotonic() + 0.075
        readings = {key: dev.finish(deadline) for key, dev in self.devices.items()}
        deadline = time.monotonic() + 0.25
        data = {}
        for key, dev in self.devices.items():
            values = dev.merge(readings[key], deadline)
            data.update({f"{key}.{field}": value for field, value in values.items()})
        return ({key: dev.model for key, dev in self.devices.items()},
                {key: dev.card.driver for key, dev in self.devices.items()}, data)
