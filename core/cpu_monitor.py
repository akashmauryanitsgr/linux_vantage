"""
core/cpu_monitor.py

Collects CPU usage (overall + per-core), temperature, and frequency using
psutil. Every public function returns plain Python data (dict/list/float)
so the UI layer never needs to import psutil directly — only this module
does. All functions are defensive: if a sensor isn't available on a given
machine (e.g. no CPU temp sensor in a VM), they return None rather than
raising, so callers can show "N/A" gracefully.
"""

import psutil


def get_cpu_percent() -> float:
    """Overall CPU usage percentage, averaged across all cores.
    Non-blocking: relies on the interval set by the first call elsewhere
    in the app (psutil caches deltas since the last call)."""
    return psutil.cpu_percent(interval=None)


def get_per_core_percent() -> list[float]:
    """Usage percentage for each logical core, in core order."""
    return psutil.cpu_percent(interval=None, percpu=True)


def get_core_count() -> dict:
    """Physical and logical core counts."""
    return {
        "physical": psutil.cpu_count(logical=False) or 0,
        "logical": psutil.cpu_count(logical=True) or 0,
    }


def get_cpu_frequency() -> dict:
    """Current / min / max CPU frequency in MHz. Returns None values if
    the platform doesn't expose frequency info (common in containers)."""
    try:
        freq = psutil.cpu_freq()
        if freq is None:
            return {"current": None, "min": None, "max": None}
        return {
            "current": round(freq.current, 0) if freq.current else None,
            "min": round(freq.min, 0) if freq.min else None,
            "max": round(freq.max, 0) if freq.max else None,
        }
    except Exception:
        return {"current": None, "min": None, "max": None}


def get_cpu_temperature() -> float | None:
    """Best-effort CPU package temperature in Celsius, reading from
    psutil.sensors_temperatures(). Different kernels expose this under
    different sensor chip names, so we try the common ones in order."""
    try:
        temps = psutil.sensors_temperatures()
    except (AttributeError, Exception):
        return None

    if not temps:
        return None

    # Common chip label priority for CPU package temp on Linux laptops/desktops.
    for chip_name in ("coretemp", "k10temp", "zenpower", "cpu_thermal"):
        entries = temps.get(chip_name)
        if entries:
            for entry in entries:
                label = (entry.label or "").lower()
                if "package" in label or "tdie" in label or label == "":
                    return round(entry.current, 1)
            # fallback: first entry for that chip
            return round(entries[0].current, 1)

    # Last resort: any sensor at all.
    for entries in temps.values():
        if entries:
            return round(entries[0].current, 1)

    return None


def get_cpu_model() -> str:
    """CPU model name, read from /proc/cpuinfo (Linux-only, as expected
    for this app's target platform)."""
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return "Unknown CPU"


def get_cache_sizes() -> dict:
    """L1/L2/L3 cache sizes in KB, read via lscpu. Returns 'N/A' strings
    for any cache level lscpu doesn't report (varies by CPU vendor)."""
    import subprocess

    result = {"L1": "N/A", "L2": "N/A", "L3": "N/A"}
    try:
        proc = subprocess.run(
            ["lscpu"], capture_output=True, text=True, timeout=5
        )
        for line in proc.stdout.splitlines():
            line_lower = line.lower()
            if "l1d cache" in line_lower or "l1 cache" in line_lower:
                result["L1"] = line.split(":", 1)[1].strip()
            elif "l2 cache" in line_lower:
                result["L2"] = line.split(":", 1)[1].strip()
            elif "l3 cache" in line_lower:
                result["L3"] = line.split(":", 1)[1].strip()
    except (subprocess.SubprocessError, OSError, IndexError):
        pass
    return result


def get_architecture() -> str:
    import platform

    return platform.machine() or "Unknown"


def get_full_snapshot() -> dict:
    """Convenience bundle used by the dashboard refresh cycle — one call
    instead of five, keeping the QTimer tick handler simple."""
    return {
        "percent": get_cpu_percent(),
        "per_core": get_per_core_percent(),
        "frequency": get_cpu_frequency(),
        "temperature": get_cpu_temperature(),
        "core_count": get_core_count(),
    }
