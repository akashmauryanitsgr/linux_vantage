"""
core/battery_monitor.py

Battery percentage and basic charging state come from psutil, which works
on virtually any laptop. Deeper details (cycle count, health %, charge
rate in Watts, voltage, manufacture date) aren't exposed by psutil at all,
so we read them straight from sysfs under /sys/class/power_supply/, which
is the standard Linux kernel interface ACPI exposes battery info through.

On desktops with no battery, every function here returns None/"N/A" so
the Battery page can hide itself or show "No battery detected" instead
of crashing, per the build prompt's "graceful fallback" requirement.
"""

import glob
import os

import psutil


def _find_battery_path() -> str | None:
    """First BAT* entry under /sys/class/power_supply/, or None if this
    machine has no battery (desktop, server, etc.)."""
    candidates = sorted(glob.glob("/sys/class/power_supply/BAT*"))
    return candidates[0] if candidates else None


def _read_sysfs(path: str, filename: str) -> str | None:
    full_path = os.path.join(path, filename)
    try:
        with open(full_path) as f:
            return f.read().strip()
    except (OSError, FileNotFoundError):
        return None


def has_battery() -> bool:
    return _find_battery_path() is not None or psutil.sensors_battery() is not None


def get_battery_basic() -> dict:
    """Percent, charging status, and seconds-remaining estimate — the
    fields psutil itself can provide on every platform."""
    sensor = psutil.sensors_battery()
    if sensor is None:
        return {
            "percent": None,
            "charging": None,
            "seconds_left": None,
            "present": False,
        }

    seconds_left = sensor.secsleft
    if seconds_left in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN):
        seconds_left = None

    return {
        "percent": round(sensor.percent, 1),
        "charging": sensor.power_plugged,
        "seconds_left": seconds_left,
        "present": True,
    }


def get_battery_detail() -> dict:
    """Cycle count, health %, charge rate (W), voltage (V), and status
    string, read from sysfs. Any field the kernel doesn't expose for this
    particular battery model comes back as None."""
    path = _find_battery_path()
    if path is None:
        return {
            "cycle_count": None,
            "health_percent": None,
            "charge_rate_watts": None,
            "voltage": None,
            "status": "No battery detected",
            "time_remaining_minutes": None,
        }

    cycle_count = _read_sysfs(path, "cycle_count")
    status = _read_sysfs(path, "status") or "Unknown"

    energy_full = _read_sysfs(path, "energy_full")
    energy_full_design = _read_sysfs(path, "energy_full_design")
    health_percent = None
    if energy_full and energy_full_design:
        try:
            health_percent = round(
                (int(energy_full) / int(energy_full_design)) * 100, 1
            )
            health_percent = min(health_percent, 100.0)
        except (ValueError, ZeroDivisionError):
            health_percent = None

    # power_now is in microwatts; convert to Watts. Sign convention varies
    # by driver, so we infer sign from charging status instead of trusting
    # the raw value's sign.
    power_now = _read_sysfs(path, "power_now")
    charge_rate_watts = None
    if power_now:
        try:
            watts = int(power_now) / 1_000_000
            charge_rate_watts = watts if status.lower() == "charging" else -watts
            charge_rate_watts = round(charge_rate_watts, 1)
        except ValueError:
            charge_rate_watts = None

    voltage_now = _read_sysfs(path, "voltage_now")
    voltage = None
    if voltage_now:
        try:
            voltage = round(int(voltage_now) / 1_000_000, 2)
        except ValueError:
            voltage = None

    time_remaining_minutes = None
    basic = get_battery_basic()
    if basic["seconds_left"] is not None:
        time_remaining_minutes = round(basic["seconds_left"] / 60)

    return {
        "cycle_count": int(cycle_count) if cycle_count and cycle_count.isdigit() else None,
        "health_percent": health_percent,
        "charge_rate_watts": charge_rate_watts,
        "voltage": voltage,
        "status": status,
        "time_remaining_minutes": time_remaining_minutes,
    }


def format_time_remaining(minutes: int | None) -> str:
    """Human-readable 'Xh Ym remaining' string for the dashboard card."""
    if minutes is None:
        return "N/A"
    hours, mins = divmod(minutes, 60)
    if hours > 0:
        return f"{hours}h {mins}m remaining"
    return f"{mins}m remaining"


def get_full_snapshot() -> dict:
    basic = get_battery_basic()
    detail = get_battery_detail()
    return {**basic, **detail}
