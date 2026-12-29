# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Language and chart tests that run without a display server."""
import ast
from pathlib import Path
from string import Formatter
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")

import charts
import i18n
import performance


class LanguageTests(unittest.TestCase):
    def test_preferred_language(self):
        for languages, expected in (
                (["de_DE.UTF-8", "en"], "de"),
                (["de_AT", "de"], "de"),
                (["en_GB", "de"], "en"),
                (["fr", "de_CH"], "de"),
                (["fr_FR", "C"], "en")):
            with self.subTest(languages=languages):
                self.assertEqual(i18n.choose_language(languages), expected)

    def test_translation_coverage(self):
        def fields(message):
            return {key for _, key, _, _ in Formatter().parse(message) if key}

        for name in ("monitor.py", "install.py", "performance.py", "charts.py"):
            code = Path(__file__).with_name(name).read_text(encoding="utf-8")
            for node in ast.walk(ast.parse(code)):
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "tr":
                    english = node.args[0].value
                    with self.subTest(text=english):
                        self.assertEqual(fields(english), fields(i18n.GERMAN[english]))


class ChartTests(unittest.TestCase):
    @patch("performance.Gtk.Grid")
    @patch("performance.box")
    @patch("performance.label")
    def test_logical_processors_use_individual_charts(self, label, _box, _grid):
        # A core with two threads and a core without a sibling.
        model = SimpleNamespace(cpu_name="Intel", groups=[["cpu0", "cpu8"], ["cpu2"]],
                                cores=["cpu0", "cpu2", "cpu8"])
        view = Mock()
        performance.View.processor(view, model)
        keys = [call.args[0][0][0] for call in view.chart.call_args_list]
        self.assertEqual(keys, ["cpu0", "cpu2", "cpu8"])
        self.assertEqual(_grid.call_count, 2)
        thread_labels = [call.args[0] for call in label.call_args_list if call.args[0].startswith("CPU ") and call.args[0][4:].isdigit()]
        self.assertEqual(thread_labels, ["CPU 0", "CPU 2", "CPU 8"])
        label.assert_any_call("HT 1", "strong")

    def test_scroll_and_scale(self):
        chart = Mock(mini=False, cursor=None, transition_start=101, previous_limit=100,
                     limit=1000, lines=[("value", (1, 0, 0))])
        chart.get_allocated_width.return_value = 604
        chart.get_allocated_height.return_value = 104
        chart.samples = [(100, {"value": 20}), (101, {"value": 800})]
        ctx = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 604, 104))
        for fraction in (0, 0.5, 1):
            elapsed = charts.TRANSITION * fraction
            with patch("charts.time.monotonic", return_value=101 + elapsed):
                charts.Chart.paint(chart, chart, ctx)
            points = chart.segment.call_args.args[1]
            self.assertAlmostEqual(points[0][0], 592 - 10 * elapsed)
            self.assertAlmostEqual(points[0][1], 82 + 18 * fraction)
            self.assertAlmostEqual(points[-1][1], 82 - 60 * fraction)
        self.assertEqual(chart.samples[-1][1]["value"], 800)

    def test_gaps_break_the_line(self):
        chart = Mock(mini=True, cursor=None, transition_start=103, previous_limit=100,
                     limit=100, lines=[("value", (1, 0, 0))])
        chart.get_allocated_width.return_value = 64
        chart.get_allocated_height.return_value = 44
        chart.samples = [(100, {"value": 80}), (101, {}), (102, {"value": 10}), (108, {"value": 30})]
        ctx = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 64, 44))
        with patch("charts.time.monotonic", return_value=108):
            charts.Chart.paint(chart, chart, ctx)
        self.assertEqual(chart.segment.call_count, 3)


if __name__ == "__main__":
    unittest.main()
