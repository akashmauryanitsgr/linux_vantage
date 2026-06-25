"""
core/disk_monitor.py

Disk usage via psutil (fast, safe to call on every refresh tick) plus
S.M.A.R.T. health/temperature/power-on-hours via `smartctl` (from the
smartmontools package), which is slower and typically needs root — so
the calling code is expected to run get_smart_health() inside a QThread,
per the architecture notes in the build prompt.
"""

import re
import subprocess

import psutil


def get_partitions() -> list[dict]:
    """Usage info for every mounted partition, skipping virtual/snap
    filesystems that would otherwise clutter the Hardware page."""
    skip_fstypes = {"tmpfs", "devtmpfs", "squashfs", "overlay", "proc", "sysfs"}
    results = []

    for part in psutil.disk_partitions(all=False):
        if part.fstype in skip_fstypes:
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except (PermissionError, OSError):
            continue
        results.append(
            {
                "device": part.device,
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "total": round(usage.total / (1024 ** 3), 2),
                "used": round(usage.used / (1024 ** 3), 2),
                "free": round(usage.free / (1024 ** 3), 2),
                "percent": usage.percent,
            }
        )
    return results


def list_physical_devices() -> list[str]:
    """Base block devices (e.g. /dev/sda, /dev/nvme0n1) suitable for
    passing to smartctl — partitions like /dev/sda1 are excluded."""
    devices = []
    try:
        proc = subprocess.run(
            ["lsblk", "-d", "-n", "-o", "NAME,TYPE"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        for line in proc.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "disk":
                devices.append(f"/dev/{parts[0]}")
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        pass
    return devices


def get_smart_health(device: str) -> dict:
    """S.M.A.R.T. health status, temperature, and power-on hours for a
    single device, via `smartctl -a`. Designed to be called from a
    QThread since smartctl can take noticeably longer than other reads.

    Returns 'Unknown' health rather than raising if smartmontools isn't
    installed or the device doesn't support SMART (e.g. some USB drives).
    """
    result = {
        "device": device,
        "health": "Unknown",
        "temperature": None,
        "power_on_hours": None,
    }

    try:
        proc = subprocess.run(
            ["smartctl", "-a", device],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return result

    output = proc.stdout

    if "PASSED" in output:
        result["health"] = "Good"
    elif "FAILED" in output:
        result["health"] = "Failed"
    elif re.search(r"SMART overall-health.*:\s*(\w+)", output):
        match = re.search(r"SMART overall-health.*:\s*(\w+)", output)
        result["health"] = "Good" if match.group(1) == "PASSED" else "Warning"

    temp_match = re.search(
        r"(?:Temperature_Celsius|Airflow_Temperature_Cel|Temperature:)\D+(\d+)",
        output,
    )
    if temp_match:
        result["temperature"] = int(temp_match.group(1))

    hours_match = re.search(r"Power_On_Hours\D+(\d+)", output)
    if hours_match:
        result["power_on_hours"] = int(hours_match.group(1))
    else:
        hours_match = re.search(r"Power On Hours:\s*([\d,]+)", output)
        if hours_match:
            result["power_on_hours"] = int(hours_match.group(1).replace(",", ""))

    return result


def get_all_smart_health() -> list[dict]:
    """SMART health for every physical disk found. Intended for use
    inside a QThread worker — see build_prompt's QThread guidance."""
    return [get_smart_health(dev) for dev in list_physical_devices()]


def get_full_snapshot() -> dict:
    """Fast snapshot for the dashboard ring (usage only — no SMART scan,
    since that's a slower QThread-driven operation on the Hardware page)."""
    return {"partitions": get_partitions()}
