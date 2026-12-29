# System Monitor Plus for Linux Mint

**English** · [Deutsch](README.de.md) · [GPL-3.0-or-later](#license) · [Third-party notices](THIRD_PARTY.md)

See which drive is busy, how much it reads and writes, and what each CPU core is doing. System Monitor Plus adds a live performance view to [Superlight](https://github.com/xapp-project/superlight), Linux Mint’s system monitor.

![Drive overview with six drives, individual activity charts and separate read and write rates.](docs/screenshots/en/drives.png)

The screenshots use sample data. The performance view and launcher follow Linux Mint’s language settings automatically. German and English are supported, with English as the fallback. After changing the system language, sign out and back in, then reopen the app.

## Install on Linux Mint Cinnamon

1. Under **Assets** on the [latest GitHub release](https://github.com/ReMaker9/superlight-plus/releases/latest), download `superlight-plus_…_all.deb`.
2. Double-click the file, select **Install Package** and confirm the password prompt.
3. Search for **taskmanager** in the Mint menu and open **System Monitor Plus**.

The package installs Plus for all users. Mint checks the Python and GTK dependencies and can fetch missing packages from your configured repositories. Git and extra GPU tools are optional. Tested on **Linux Mint 27 Cinnamon with Superlight 1.0.11 and a GeForce RTX 4070**.

**Switching from an older `install.py` installation** · Close Plus and [update the per-user installation](#update-or-remove) once in your existing project directory. Its launcher will then use the system version when installed. Alternatively, move the personal `.desktop` file listed below out of the applications directory.

The original Superlight launcher stays available. Without Superlight, Plus opens a standalone performance window. With Superlight, Plus reuses its apps, processes, storage and classic resource views. It reads your Superlight preferences and keeps changes to those preferences local to the current Plus session.

<details>
<summary>Optional per-user installation or local package build</summary>

For a per-user installation, you need Git, system Python 3.10 or later, `python3-gi`, `python3-gi-cairo`, `python3-cairo`, `gir1.2-gtk-3.0` and `python3-psutil`. Run the following without sudo.

```sh
git clone https://github.com/ReMaker9/superlight-plus.git
cd superlight-plus
./install.py
```

Run `./monitor.py` to try Plus directly from the project directory. To build the package, install Python 3, `dpkg-dev` and `desktop-file-utils`, then run `./build-deb.py` in the project directory. Find the package and SHA-256 checksum in `dist/`.

</details>

## Explore the performance view

Select a device in the sidebar under **Performance**. Charts show the last 60 seconds and scroll smoothly between readings. Hardware is sampled about once a second. Animation pauses when you minimize the window or switch tabs. Rates need two samples to appear. Move the pointer over a large chart to inspect an earlier reading.

### Drive activity and throughput

Click a drive under **Drives**. In the example, `nvme1n1` was active **57%** of the last interval, reading **214 MB/s** and writing **129 MB/s**. The **64%** at the bottom describes how full the mounted file system is.

![NVMe drive with separate charts for active time and throughput, a 0.72 ms average response time and 720 GB free on /home.](docs/screenshots/en/disk.png)

<details>
<summary>How to interpret drive measurements</summary>

- **Active time** divides the change in Linux device busy time by the elapsed time, capped at 100%. A drive can handle parallel requests, so active time alone cannot tell you how close an NVMe drive is to its maximum transfer rate.
- **Read and write rates** use separate psutil byte counters. Totals count whole drives once and exclude partitions and virtual devices filtered out by Superlight.
- **Response time** averages completed reads and writes. **IOPS** counts these operations per second.
- **Disk space** refreshes every 15 seconds for mounted file systems that can be mapped directly to the drive. Encrypted volumes or volumes spanning multiple drives may be missing.

</details>

### CPU cores and threads

Select **CPU** to see all logical processors. The first thread of each core appears in teal at the top. Each additional thread has its own blue card below, with a percentage and a 60-second chart. The numbers match across sections. **HT 1** shares **Core 1**, and each card also shows its Linux CPU number. Linux provides this mapping through `thread_siblings_list`. On non-Intel systems the second section is labeled **SMT**.

![CPU view with 32% overall usage and 16 individual charts across eight cores. CPU 0 and CPU 8 share the first core.](docs/screenshots/en/cpu.png)

### Monitor multiple graphics cards

With two or more GPUs, **Graphics cards → All** opens a combined view. Purple shows GPU activity and blue shows video memory usage. Select **Details** or **GPU 0**, **GPU 1**, etc. to inspect a single card. The driver and device address help distinguish identical cards.

![Separate NVIDIA, AMD and Intel charts in one view. The Intel activity reading is an estimate.](docs/screenshots/en/gpus.png)

The detail view shows two 60-second charts, temperature, power, GPU and memory clocks, and fan speeds where available. **0 RPM** is a reading. **—** indicates missing data. Integrated graphics may have no dedicated VRAM counter.

![GPU details showing activity, 5.7 GiB of video memory in use and two separate fan speeds.](docs/screenshots/en/gpu.png)

| Graphics driver | Automatically selected data sources |
| --- | --- |
| NVIDIA | [`nvidia-smi`](https://docs.nvidia.com/deploy/nvidia-smi/index.html) per PCI address. When available, `nvidia-settings` reports RPM for individual fans. A fan target in percent is labeled separately. |
| AMD Radeon and APUs | The [AMDGPU driver](https://docs.kernel.org/gpu/amdgpu/thermal.html) supplies sysfs and hwmon readings. On APUs, power readings can include CPU power. |
| Intel UHD, Iris Xe and Arc | Plus checks `i915`, `xe` and optionally [`xpu-smi`](https://github.com/intel/xpumanager/blob/main/doc/smi_user_guide.md). When direct utilization is unavailable, **≈** marks an estimate derived from changes in RC6 or GT idle time. A GPU can stay awake without processing work. |
| Other DRM devices | Plus reads available Linux counters and hwmon sensors. Some drivers only identify the device. |

### When readings are missing

The performance view runs without root privileges and leaves driver and fan settings unchanged. Plus skips sensor queries on GPUs reporting a suspended state and rescans for devices about every five seconds. If `lsblk` is missing, Plus uses available drive details from sysfs.

Measurements run independently. If a probe blocks, Plus publishes the remaining readings and avoids queuing duplicate probes. External monitoring commands have time and output limits. Hover over **Partial** to see which sources are unavailable.

AMD, Intel, multiple GPUs, device changes and access failures were tested with simulated devices and fixtures. Screenshots also use sample data.

<details>
<summary>Network traffic by interface</summary>

Select an interface under **Network**. Blue shows incoming traffic and pink shows outgoing traffic. The link speed is in Mbit/s. Transfer rates use bytes per second. Totals come from the interface’s sysfs counters.

![Network chart for enp3s0 showing 28.5 MB/s received and 5.2 MB/s sent.](docs/screenshots/en/net.png)

</details>

<details>
<summary>RAM and swap</summary>

Select **RAM** to compare memory and swap usage on separate charts. Superlight or psutil supplies memory readings and CPU times. Clock speed comes from psutil and temperature from available CPU sensors.

![Memory view showing 17.3 GiB of RAM and 0.5 GiB of swap in use.](docs/screenshots/en/memory.png)

</details>

## Update or remove

**DEB package** · Close Plus and double-click the newer `.deb` file to upgrade. To uninstall, remove `superlight-plus` in your package manager. Any per-user installation stays in place.

**Per-user installation** · To update, run these commands in the project directory.

```sh
git pull --ff-only
./install.py
```

To remove the per-user copy, delete the following directory and launcher. If `XDG_DATA_HOME` is set, use it in place of `~/.local/share`.

- `~/.local/share/superlight-plus/`
- `~/.local/share/applications/de.local.SuperlightPlus.desktop`

Run the tests with `/usr/bin/python3 -B -m unittest -v`. When available, Plus imports Superlight’s internal Python modules at runtime. Changes to those interfaces may require updates to `monitor.py`.

## License

**System Monitor Plus © 2026 IT-Service Herzog**<br>
**Superlight © 2026 Superlight** · [Upstream source and copyright](https://github.com/xapp-project/superlight/blob/1.0.11/debian/copyright)

You may use, modify and redistribute System Monitor Plus under the [GNU General Public License](LICENSE), version 3 or, at your option, any later version (**GPL-3.0-or-later**). This covers the project code, tests, documentation and original contributions to the screenshots. The software comes without warranty to the extent permitted by law.

Plus is an independent extension. On 27 December 2026 it added a performance view, hardware sampling and navigation to the interface provided by the installed Superlight package. On 29 December 2026 it added its own license notices and About dialog. See [third-party notices](THIRD_PARTY.md) for the original icon, system packages and external tools.
