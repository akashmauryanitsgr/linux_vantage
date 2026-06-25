# Linux Vantage

A Lenovo-Vantage-inspired system monitoring and control desktop application
for Linux, built with Python and PyQt6. Dark-themed UI with animated
circular progress rings, arc gauges, and card-based layouts.

Target system: **Pop!_OS / Ubuntu-based distros** with an **NVIDIA RTX GPU**
(GPU features degrade gracefully to "No NVIDIA GPU detected" on systems
without one).

## Features

- **Dashboard** — CPU/GPU/RAM/Disk/Battery usage rings, temperature and fan
  gauges, GPU VRAM ring, live network speed, battery detail, top-5 process
  table, 60-second CPU/GPU history graphs, and a Quiet/Balanced/
  Performance/Turbo quick-action bar.
- **Performance** — Performance mode cards, per-core CPU usage ring grid,
  fan control (auto/manual + slider), GPU boost toggle and clock/power
  readouts.
- **Battery** — Health ring, cycle count, charging limit slider,
  conservation mode, rapid charge, live charge rate/voltage/time-remaining.
- **Hardware Info** — CPU/GPU/RAM/Storage/System cards, S.M.A.R.T. disk
  health (scanned in a background thread), and a startup-apps manager.
- **Network** — Live upload/download speed with a history graph,
  interface info (IPv4/IPv6/MAC/WiFi signal), and data usage since boot.
- **Security** — Read-only awareness: failed login attempts, firewall
  status, open ports, root/high-CPU processes, recent sudo commands, and
  disk encryption status. No automated fixes are applied.
- **Updates** — Check for `apt` upgrades, install with a sudo password
  prompt and live terminal output, plus BIOS/driver info.
- **Settings** — Accent color picker, font size, startup/tray behavior,
  per-condition notification toggles, power-profile automation, and About.
- **System tray** — Live CPU/GPU/temp tooltip, performance-mode submenu,
  and minimize-to-tray-on-close behavior.

## Requirements

- Python 3.11+
- Pop!_OS / Ubuntu 22.04+
- NVIDIA GPU with drivers installed (for GPU monitoring)
- smartmontools: `sudo apt install smartmontools`

## Setup

```bash
pip install PyQt6 psutil py3nvml notify2 requests
sudo apt install smartmontools
sudo usermod -aG adm $USER  # for security log access (logout required)
```

## Run

```bash
python main.py
```

## Add New Feature

1. Create `core/your_feature.py` — data collection only.
2. Create `ui/pages/your_page.py` — UI only.
3. Add it to the sidebar in `ui/main_window.py` (`NAV_ITEMS` + `_add_page`).

Done — `core/` and `ui/` stay fully decoupled, so nothing else needs to change.

## Notes

- Every monitor in `core/` degrades gracefully (`None` / `"N/A"` / empty
  list) when a sensor, binary, or permission isn't available, instead of
  raising — the app should never crash due to missing hardware.
- Subprocess calls that can be slow (S.M.A.R.T. scans, `apt` checks) run in
  a `QThread` so the UI thread never blocks.
- Settings persist to `~/.config/linux-vantage/settings.json`.

## Hardware-dependent features

A few features need real laptop/desktop hardware (and the matching
system package) to do anything — they're not bugs if they show `N/A` or
an error message on a VM, container, or a machine missing the package:

| Feature | Requires | If missing |
|---|---|---|
| Fan RPM (gauge + per-core page) | A kernel `hwmon` driver that exposes fan speed (most laptops do via ACPI; many desktops/VMs don't) | Gauge shows `N/A` |
| Performance Mode (Quiet/Balanced/Performance/Turbo) | `power-profiles-daemon` (`sudo apt install power-profiles-daemon`) | Mode card reverts to the previously-active mode and a red error message explains why (e.g. "powerprofilesctl not found") |
| GPU stats (usage/VRAM/temp/clock) | An NVIDIA GPU + driver (`py3nvml`/NVML) | Shows "No NVIDIA GPU detected" |
| S.M.A.R.T. disk health | `smartmontools` (`sudo apt install smartmontools`), and root/sudo for some drives | Shows "Unknown" |
| Failed-login / sudo-log cards | Read access to `/var/log/auth.log` (`sudo usermod -aG adm $USER`, then log out/in) | Empty tables |
| Firewall status | `ufw` + passwordless `sudo ufw status`, or running the app as root | Shows "ufw not available" |

On a real Pop!_OS/Ubuntu laptop with the packages above installed, all of
these populate with live data instead of placeholders.
