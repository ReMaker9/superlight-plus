# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Bounded read-only probes. A slow source never accumulates queued work."""
from concurrent.futures import Future, wait
import json
import math
import os
import selectors
import signal
import subprocess
from threading import Thread
import time


def number(value, lower=0, upper=1e18):
    try:
        n = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return n if math.isfinite(n) and lower <= n <= upper else None


def read(path, default=""):
    try:
        with path.open(encoding="utf-8", errors="replace") as stream:
            return stream.read(4096).strip()
    except (OSError, ValueError):
        return default


def json_result(output):
    try:
        value = json.loads(output)
        return value if isinstance(value, dict) else {}
    except (ValueError, RecursionError):
        return {}


def command(args, timeout=0.85):
    """Bound elapsed time and stdout even for a broken vendor utility."""
    deadline = time.monotonic() + timeout
    child = None
    try:
        child = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, start_new_session=True,
                                 env={**os.environ, "LC_ALL": "C", "LANGUAGE": "C"})
        output = bytearray()
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout, selectors.EVENT_READ)
            while time.monotonic() < deadline and selector.select(deadline - time.monotonic()):
                part = os.read(child.stdout.fileno(), 16384)
                if not part:
                    if child.wait(timeout=max(0, deadline - time.monotonic())) == 0:
                        return output.decode("utf-8", errors="replace")
                    break
                output.extend(part)
                if len(output) > 256 * 1024:
                    break
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    finally:
        if child is not None:
            child.stdout.close()
            if child.returncode is None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except OSError:
                    pass
                # Only this probe waits for reaping. It cannot start a second
                # process while the kernel is still completing a driver call.
                child.wait()
    return ""


class Probe:
    """One daemon worker at most. Results are published only after completion."""
    def __init__(self):
        self.future = None
        self.started = self.retry = 0

    def start(self, function, *args):
        now = time.monotonic()
        if self.future is not None or now < self.retry:
            return
        future = Future()

        def run():
            try:
                future.set_result(function(*args))
            except Exception as error:
                future.set_exception(error)

        self.started = now
        self.future = future
        try:
            Thread(target=run, daemon=True, name=getattr(function, "__name__", "probe")).start()
        except RuntimeError as error:
            future.set_exception(error)

    def collect(self, deadline, max_age=2.5):
        if self.future is None:
            return None
        done, _ = wait([self.future], timeout=max(0, deadline - time.monotonic()))
        if not done:
            return None
        try:
            value = self.future.result()
        except Exception:
            value = None
        self.future = None
        if value is None:
            self.retry = time.monotonic() + 5
        if time.monotonic() - self.started <= max_age:
            return value
        return None
