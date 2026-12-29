#!/usr/bin/python3
# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Build an architecture-independent package without root or a working desktop."""
import gzip
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from install import SOURCE, DESKTOP_ID, copy_app, desktop_entry


def field(name):
    return subprocess.check_output(
        ["dpkg-parsechangelog", "-lpackaging/changelog", "-S", name], text=True).strip()


def build():
    os.chdir(SOURCE)
    os.umask(0o022)
    version = field("Version")
    epoch = int(field("Timestamp"))
    os.environ["SOURCE_DATE_EPOCH"] = str(epoch)
    output = SOURCE / "dist"
    output.mkdir(exist_ok=True)
    package = output / f"superlight-plus_{version}_all.deb"

    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "root"
        control = root / "DEBIAN"
        doc = root / "usr/share/doc/superlight-plus"
        bin_dir = root / "usr/bin"
        desktop = root / "usr/share/applications" / DESKTOP_ID
        for directory in (control, doc, bin_dir, desktop.parent):
            directory.mkdir(parents=True)
        copy_app(root / "usr/share/superlight-plus")
        launcher = bin_dir / "superlight-plus"
        launcher.write_text('#!/bin/sh\nexec /usr/bin/python3 -EsB /usr/share/superlight-plus/monitor.py "$@"\n')
        launcher.chmod(0o755)
        desktop.write_text(desktop_entry("superlight-plus"), encoding="utf-8")
        subprocess.run(["desktop-file-validate", desktop], check=True)

        (doc / "copyright").write_bytes(Path("packaging/copyright").read_bytes())
        (doc / "THIRD_PARTY.md").write_bytes(Path("THIRD_PARTY.md").read_bytes())
        changelog = Path("packaging/changelog").read_bytes()
        (doc / "changelog.gz").write_bytes(gzip.compress(changelog, mtime=epoch))

        subprocess.run(["dpkg-gencontrol", "-cpackaging/control", "-lpackaging/changelog",
                        f"-f{work}/files", f"-P{root}"], check=True)
        subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", root, package], check=True)
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    package.with_suffix(".deb.sha256").write_text(f"{digest}  {package.name}\n")
    print(package)


if __name__ == "__main__":
    build()
