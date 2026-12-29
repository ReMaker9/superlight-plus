# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import hardware


class HardwareTests(unittest.TestCase):
    def test_siblings(self):
        old = {"cpu0": (120, 200), "cpu8": (100, 200)}
        new = {"cpu0": (120, 300), "cpu8": (200, 300)}
        self.assertEqual(hardware.cpu_load(new, old, ["cpu0", "cpu8"]), 50)
        self.assertEqual(hardware.cpu_load(new, old, ["cpu0"]), 100)
        self.assertEqual(hardware.cpu_load(new, old, ["cpu8"]), 0)
        self.assertIsNone(hardware.cpu_load(new, {}, ["cpu8"]))

    def test_active_time_and_rates(self):
        old = SimpleNamespace(busy_time=600, read_bytes=10, write_bytes=100,
                              read_count=1, write_count=3, read_time=1, write_time=2)
        new = SimpleNamespace(busy_time=1100, read_bytes=2000010, write_bytes=8000100,
                              read_count=2, write_count=6, read_time=5, write_time=10)
        values = hardware.disk_stats(new, old, 2)
        self.assertEqual(values, dict(busy=25, read=1000000, write=4000000, iops=2, latency=3))
        self.assertIsNone(hardware.disk_stats(old, new, 1)["busy"])
        self.assertIsNone(hardware.disk_stats(old, new, 1)["read"])
        self.assertEqual(hardware.disk_stats(new, None, 1), {})
        self.assertEqual(hardware.disk_stats(new, old, 0.1)["busy"], 100)
        self.assertIsNone(hardware.disk_stats(old, old, 1)["latency"])

    def test_nvidia(self):
        result = "00000000:01:00.0, NVIDIA GeForce RTX 4070, 31, 1590, 12282, 45.25, [N/A]\n"
        pci, name, data = next(hardware.nvidia_stats(result))
        self.assertEqual(pci, "0000:01:00.0")
        self.assertEqual(data["busy"], 31)
        self.assertEqual(data["temp"], 45.25)
        self.assertIsNone(data["power"])
        self.assertEqual(list(hardware.nvidia_stats("")), [])

    @patch("hardware.command", return_value="")
    def test_unavailable_gpu(self, _):
        monitor = hardware.Monitor()
        monitor.smi = "nvidia-smi"
        monitor.cards = {"gpu": ("Test GPU", hardware.Path("/nonexistent"))}
        data = {}
        monitor.read_gpus(data)
        self.assertIsNone(data["gpu.busy"])
        self.assertIsNone(data["gpu.vram"])


if __name__ == "__main__":
    unittest.main()
