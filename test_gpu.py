# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Exercise real readers against temporary sysfs trees, without GPU access."""
import json
from pathlib import Path
import tempfile
from threading import Event
import time
import unittest
from unittest.mock import patch

import gpu
import hardware
from sampling import command, Probe


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(value), encoding="utf-8")


class GraphicsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name, value in (("gpu.shutil.which", lambda _: None), ("gpu.proc", None)):
            mock = patch(name, value)
            mock.start()
            self.addCleanup(mock.stop)

    def card(self, index, driver="amdgpu", vendor="0x1002"):
        pci = f"0000:0{index}:00.0"
        device = self.root / "bus/pci/devices" / pci
        for path, value in (("vendor", vendor), ("class", "0x030000"), ("uevent", "DRIVER=" + driver),
                            ("product_name", "Test GPU")):
            put(device / path, value)
        drm = self.root / "class/drm" / f"card{index}"
        drm.mkdir(parents=True)
        (drm / "device").symlink_to(device)
        return gpu.discover(self.root)[pci]

    def test_parallel_cards_and_hotplug(self):
        first = self.card(1)
        second = self.card(2)
        put(first.device / "gpu_busy_percent", 0)
        put(second.device / "gpu_busy_percent", 69)
        for name, value in {"mem_info_vram_total": 8192 * gpu.MIB, "mem_info_vram_used": 2048 * gpu.MIB,
                            "pp_dpm_mclk": "0: 96Mhz\n1: 1950Mhz *"}.items():
            put(first.device / name, value)
        for name, value in {"power1_average": 103500000, "temp1_input": 58000, "fan1_input": 0,
                            "fan2_input": 1123, "freq1_input": 1510000000}.items():
            put(first.device / "hwmon/hwmon4" / name, value)
        graphics = gpu.Graphics()
        with patch("gpu.discover", side_effect=[gpu.discover(self.root), {second.key: second}]):
            names, drivers, data = graphics.sample()
            self.assertEqual(list(names.values()), ["AMD Test GPU"] * 2)
            self.assertEqual(drivers[first.key], "amdgpu")
            self.assertEqual(data[second.key + ".busy"], 69)
            for key, value in dict(busy=0, used=2048, total=8192, vram=25, temp=58, power=103.5,
                                   fans=(0, 1123), clock=1510, mem_clock=1950).items():
                self.assertEqual(data[first.key + "." + key], value)
            graphics.next_scan = 0
            names, _, data = graphics.sample()
            self.assertEqual(list(names), [second.key])
            self.assertNotIn(first.key + ".busy", data)

    def test_intel_idle_and_energy(self):
        for index, driver in enumerate(("i915", "xe")):
            card = self.card(index, driver, "0x8086")
            device = gpu.Device(card)
            if driver == "xe":
                idle = card.device / "tile0/gt0/gtidle/idle_residency_ms"
                clock = card.device / "tile0/gt0/freq0/act_freq"
            else:
                idle = card.drm / "power/rc6_residency_ms"
                clock = card.drm / "gt_act_freq_mhz"
            energy = card.device / "hwmon/hwmon0/energy1_input"
            put(energy, 7000000)
            put(clock, 1250)
            put(idle, 1000)
            with patch("gpu.time.monotonic", side_effect=[10, 11, 12, 13]):
                self.assertNotIn("busy", device.sensors())
                put(idle, 1750)
                put(energy, 17200000)
                self.assertEqual(device.sensors(), dict(busy=25, estimated=True, clock=1250, power=10.2))
                put(idle, 5)
                self.assertNotIn("busy", device.sensors())
                put(card.device / "gpu_busy_percent", 31)
                self.assertNotIn("estimated", device.sensors())

    def test_disabled_rc6_does_not_report_full_load(self):
        card = self.card(0, "i915", "0x8086")
        device = gpu.Device(card)
        put(card.drm / "power/rc6_residency_ms", 0)
        put(card.drm / "power/rc6_enable", "0x0")
        for _ in range(2):
            self.assertNotIn("busy", device.sensors())

    def test_generic_driver_and_pci_only_device(self):
        other = self.card(1, "other", "0x1234")
        headless = self.card(2, "nvidia", "0x10de")
        (headless.drm / "device").unlink()
        cards = gpu.discover(self.root)
        self.assertIn(headless.key, cards)
        put(other.device / "gpu_busy_percent", 79)
        self.assertEqual(gpu.Device(cards[other.key]).sensors(), {"busy": 79})
        put(headless.device / "uevent", "DRIVER=vfio-pci")
        self.assertNotIn(headless.key, gpu.discover(self.root))

    def test_intel_command_preferred_over_estimate(self):
        card = self.card(0, "xe", "0x8086")
        device = gpu.Device(card)
        device.xpu = "xpu-smi"
        response = {"device_level": [{"metrics_type": "XPUM_STATS_" + key, "value": value}
                                     for key, value in [("GPU_UTILIZATION", 67), ("MEMORY_USED", 1024),
                                                        ("POWER", "NaN"), ("GPU_FREQUENCY", 2100)]]}
        with patch("gpu.command", side_effect=[json.dumps(response), '{"memory_physical_size_byte":4294967296}']) as run:
            device.tool.start(device.intel)
            data = device.merge(dict(busy=12, estimated=True), time.monotonic() + 1)
        self.assertEqual(data, dict(busy=67, used=1024, total=4096, vram=25, clock=2100))
        self.assertIn(card.key, run.call_args.args[0])

    def test_nvidia_fans_by_uuid_and_legacy_query(self):
        card = self.card(1, "nvidia", "0x10de")
        device = gpu.Device(card)
        device.smi, device.settings = "nvidia-smi", "nvidia-settings"
        uid = "GPU-12345678-1234-1234-1234-123456789012"
        base = "00000000:01:00.0, Test, 44, 1045, 8000, 55, 102"
        result = "00000000:02:00.0, Other, 99, 123, 123, 123, 123\n" + base + ", 1512, 1024, 33, " + uid
        with patch("gpu.command", side_effect=[result, "610\n605"]) as run:
            name, values = device.nvidia()
            self.assertIn(card.key, run.call_args_list[0].args[0])
            self.assertIn(uid, run.call_args.args[0][-1])
            self.assertEqual((name, values["busy"], values["fans"]), ("Test", 44, (610, 605)))
            self.assertNotIn("uuid", values)
        with patch("gpu.command", side_effect=["", base]):
            self.assertEqual(device.nvidia()[1]["busy"], 44)
            self.assertTrue(device.legacy)

    def test_bad_values_and_sleeping(self):
        card = self.card(1, "nvidia", "0x10de")
        device = gpu.Device(card)
        for key, value in (("gpu_busy_percent", "NaN"), ("hwmon/hwmon1/temp1_input", "inf"),
                           ("hwmon/hwmon1/fan1_input", -1), ("mem_info_vram_total", "denied")):
            put(card.device / key, value)
        self.assertEqual(device.sensors(), {})
        put(card.device / "power/runtime_status", "suspended")
        device.smi = "nvidia-smi"
        with patch("gpu.command") as run:
            device.start()
            self.assertEqual(device.finish(time.monotonic() + 1), {"sleeping": True})
            run.assert_not_called()
        for bad in ("{}", "[]", "{", '{"device_level":[{},null]}'):
            self.assertEqual(gpu.intel_stats(bad), {})

    def test_blocked_card_does_not_hide_other_card(self):
        cards = [self.card(i) for i in (0, 1)]
        put(cards[1].device / "gpu_busy_percent", 70)
        graphics = gpu.Graphics()
        graphics.devices = {c.key: gpu.Device(c) for c in cards}
        graphics.next_scan = time.monotonic() + 5
        blocked = Event()
        self.addCleanup(blocked.set)
        graphics.devices[cards[0].key].sensors = blocked.wait
        _, _, data = graphics.sample()
        self.assertEqual(data[cards[1].key + ".busy"], 70)
        self.assertNotIn(cards[0].key + ".busy", data)


class FaultTests(unittest.TestCase):
    def test_invalid_lsblk_and_disk_fallback(self):
        with tempfile.TemporaryDirectory() as temp, patch("hardware.SYS", Path(temp)):
            put(Path(temp) / "block/sda/queue/rotational", 0)
            put(Path(temp) / "block/sda/size", 2048)
            for output in ("", "broken", "null", '{"blockdevices": [false, {"name":[]}]}'):
                with patch("hardware.command", return_value=output):
                    self.assertEqual(hardware.disk_info(["sda"])["sda"], ("SSD", "sda", 1048576, ""))

    def test_process_limits(self):
        self.assertEqual(command(["/bin/echo", "ok"]), "ok\n")
        for args in (["/nonexistent/smi"], ["/bin/false"], ["/bin/sleep", "5"], ["/usr/bin/yes"]):
            before = time.monotonic()
            self.assertEqual(command(args, timeout=0.1), "")
            self.assertLess(time.monotonic() - before, 1)

    def test_one_worker_and_recovery(self):
        event = Event()
        self.addCleanup(event.set)
        probe = Probe()
        probe.start(event.wait)
        first = probe.future
        self.assertIsNone(probe.collect(time.monotonic()))
        probe.start(event.wait)
        self.assertIs(first, probe.future)
        event.set()
        self.assertTrue(probe.collect(time.monotonic() + 1))
        probe.start(lambda: 42)
        self.assertEqual(probe.collect(time.monotonic() + 1), 42)

    def test_denied_and_hung_sources(self):
        monitor = hardware.Monitor()
        event = Event()
        self.addCleanup(event.set)
        monitor.storage = event.wait
        monitor.interfaces = lambda: ({"ok": 1}, {})
        monitor.processors = lambda: ({"cpu": 38}, {})
        monitor.next_space_check = float("inf")
        with patch("hardware.memory", side_effect=PermissionError), patch.object(
                monitor.graphics, "sample", side_effect=OSError), patch("hardware.cpu_sensors", return_value={}):
            before = time.monotonic()
            data = monitor.sample()
            self.assertLess(time.monotonic() - before, 1)
            self.assertEqual(data, {"cpu": 38, "ok": 1})
            self.assertEqual(set(monitor.unavailable), {"disks", "ram", "gpu"})
