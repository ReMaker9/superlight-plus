# System Monitor Plus for Linux Mint

**English** · [Deutsch](README.de.md) · [GPL-3.0-or-later](#license) · [Third-party notices](THIRD_PARTY.md)

See which drive is busy, how much it reads and writes, and what each CPU core is doing. System Monitor Plus adds a live performance view to [Superlight](https://github.com/xapp-project/superlight), Linux Mint’s system monitor.

![Drive overview with six drives, individual activity charts and separate read and write rates.](docs/screenshots/en/drives.png)

The screenshots use sample data. The performance view and launcher follow Linux Mint’s language settings automatically. German and English are supported, with English as the fallback. After changing the system language, sign out and back in, then reopen the app.

## Install on Linux Mint Cinnamon

Tested on **Linux Mint 27 Cinnamon with Superlight 1.0.11**. You need Git, the installed Superlight package, system Python 3 with PyGObject, GTK 3, Cairo and psutil, and `lsblk` for drive information. NVIDIA monitoring uses `nvidia-smi`.

Run these commands as your desktop user, without sudo.

```sh
git clone https://github.com/ReMaker9/superlight-plus.git
cd superlight-plus
./install.py
```

Open the Mint menu, type **taskmanager** and select **System Monitor Plus**. To try the app before installing it, run `./monitor.py` from the project directory.

The original Superlight launcher stays available. Plus reuses Superlight’s apps, processes, storage and classic resource views. It reads your Superlight preferences and keeps changes to those preferences local to the current Plus session.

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

<details>
<summary>GPU usage, temperature, power and video memory</summary>

Select **GPU** to compare processing load with video memory usage. Readings come from `nvidia-smi` or available sysfs counters. A dash means the driver did not provide a value. The classic view retains Superlight’s original driver support.

![GPU view showing 58% usage and 4.3 GiB of 8 GiB of video memory in use.](docs/screenshots/en/gpu.png)

</details>

<details>
<summary>Network traffic by interface</summary>

Select an interface under **Network**. Blue shows incoming traffic and pink shows outgoing traffic. The link speed is in Mbit/s. Transfer rates use bytes per second. Totals come from the interface’s sysfs counters.

![Network chart for enp3s0 showing 28.5 MB/s received and 5.2 MB/s sent.](docs/screenshots/en/net.png)

</details>

<details>
<summary>RAM and swap</summary>

Select **RAM** to compare memory and swap usage on separate charts. Superlight supplies memory readings and CPU times. psutil provides CPU clock speed and temperature when available.

![Memory view showing 17.3 GiB of RAM and 0.5 GiB of swap in use.](docs/screenshots/en/memory.png)

</details>

## Update or remove

To update the installed copy, run these commands from the project directory.

```sh
git pull --ff-only
./install.py
```

To remove Plus, delete the following directory and launcher. If `XDG_DATA_HOME` is set, use it in place of `~/.local/share`.

- `~/.local/share/superlight-plus/`
- `~/.local/share/applications/de.local.SuperlightPlus.desktop`

Run the tests with `/usr/bin/python3 -B -m unittest -v`. Plus imports Superlight’s internal Python modules at runtime. Changes to those interfaces may require updates to `monitor.py`.

## License

**System Monitor Plus © 2026 IT-Service Herzog**<br>
**Superlight © 2026 Superlight** · [Upstream source and copyright](https://github.com/xapp-project/superlight/blob/1.0.11/debian/copyright)

You may use, modify and redistribute System Monitor Plus under the [GNU General Public License](LICENSE), version 3 or, at your option, any later version (**GPL-3.0-or-later**). This covers the project code, tests, documentation and original contributions to the screenshots. The software comes without warranty to the extent permitted by law.

Plus is an independent extension. On 27 December 2026 it added a performance view, hardware sampling and navigation to the interface provided by the installed Superlight package. On 29 December 2026 it added its own license notices and About dialog. See [third-party notices](THIRD_PARTY.md) for the original icon, system packages and external tools.
