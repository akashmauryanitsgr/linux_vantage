"""
core/ram_monitor.py

RAM and swap statistics via psutil. RAM speed (MHz) is best-effort only —
psutil has no cross-platform API for memory clock speed, so we try
`dmidecode` (requires root on most distros) and fall back to "N/A".
"""

import subprocess

import psutil


def get_ram_usage() -> dict:
    """Total/used/available RAM in GB plus usage percentage."""
    mem = psutil.virtual_memory()
    return {
        "total": round(mem.total / (1024 ** 3), 2),
        "used": round(mem.used / (1024 ** 3), 2),
        "available": round(mem.available / (1024 ** 3), 2),
        "percent": mem.percent,
    }


def get_swap_usage() -> dict:
    """Total/used swap in GB plus usage percentage."""
    swap = psutil.swap_memory()
    return {
        "total": round(swap.total / (1024 ** 3), 2),
        "used": round(swap.used / (1024 ** 3), 2),
        "percent": swap.percent,
    }


def get_ram_speed() -> str:
    """Best-effort RAM speed in MHz via dmidecode. Requires root on most
    distros — returns 'N/A' if unavailable rather than prompting for sudo,
    since this is just informational display on the Hardware page."""
    try:
        proc = subprocess.run(
            ["dmidecode", "--type", "17"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        for line in proc.stdout.splitlines():
            line = line.strip()
            if line.startswith("Speed:") and "Unknown" not in line:
                return line.split(":", 1)[1].strip()
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        pass
    return "N/A"


def get_full_snapshot() -> dict:
    return {
        "ram": get_ram_usage(),
        "swap": get_swap_usage(),
    }
