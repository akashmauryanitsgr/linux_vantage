"""
core/fan_monitor.py

Fan RPM via multiple sources in priority order:
1. psutil.sensors_fans() — works if hwmon driver is loaded
2. Direct /sys/class/hwmon scan — works on most laptops without lm-sensors
3. lm-sensors CLI (`sensors -j`) — if installed and configured
"""

import glob
import json
import os
import subprocess

import psutil


def _read_hwmon_direct() -> list[dict]:
    """Read fan RPM directly from /sys/class/hwmon — no lm-sensors needed."""
    results = []
    try:
        for hwmon_path in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
            # Get chip name
            name_file = os.path.join(hwmon_path, "name")
            try:
                with open(name_file) as f:
                    chip_name = f.read().strip()
            except OSError:
                chip_name = os.path.basename(hwmon_path)

            # Find all fan input files: fan1_input, fan2_input, etc.
            for fan_input in sorted(glob.glob(os.path.join(hwmon_path, "fan*_input"))):
                try:
                    with open(fan_input) as f:
                        rpm = int(f.read().strip())
                except (OSError, ValueError):
                    continue

                # Get label if exists: fan1_label for fan1_input
                base = os.path.basename(fan_input)          # e.g. fan1_input
                label_file = fan_input.replace("_input", "_label")
                try:
                    with open(label_file) as f:
                        fan_label = f.read().strip()
                except OSError:
                    fan_label = base.replace("_input", "")  # fallback: fan1

                results.append({
                    "name": f"{chip_name} - {fan_label}",
                    "rpm": rpm,
                })
    except Exception:
        pass
    return results


def _read_lm_sensors() -> list[dict]:
    """Parse `sensors -j` output for fan entries."""
    try:
        out = subprocess.check_output(
            ["sensors", "-j"], stderr=subprocess.DEVNULL, timeout=3
        )
        data = json.loads(out)
    except Exception:
        return []

    results = []
    for chip_name, chip_data in data.items():
        if not isinstance(chip_data, dict):
            continue
        for key, val in chip_data.items():
            if not isinstance(val, dict):
                continue
            # Fan entries have keys like "fan1_input"
            for subkey, subval in val.items():
                if "fan" in subkey.lower() and "input" in subkey.lower():
                    try:
                        results.append({"name": f"{chip_name} - {key}", "rpm": int(subval)})
                    except (TypeError, ValueError):
                        pass
    return results


def get_fan_speeds() -> list[dict]:
    """RPM for every fan sensor found, trying all available methods."""
    # 1. psutil
    try:
        fans = psutil.sensors_fans()
        if fans:
            results = []
            for chip_name, entries in fans.items():
                for entry in entries:
                    label = entry.label or "fan"
                    results.append({"name": f"{chip_name} - {label}", "rpm": entry.current})
            if results:
                return results
    except Exception:
        pass

    # 2. Direct hwmon sysfs read
    results = _read_hwmon_direct()
    if results:
        return results

    # 3. lm-sensors CLI
    results = _read_lm_sensors()
    if results:
        return results

    return []


def get_primary_fan_rpm() -> int | None:
    fans = get_fan_speeds()
    return fans[0]["rpm"] if fans else None


def get_fan_unavailable_reason() -> str:
    """Return a human-readable reason why fan data is unavailable."""
    try:
        fans = psutil.sensors_fans()
        if fans:
            return ""
    except AttributeError:
        return "psutil.sensors_fans() not supported on this platform"
    except Exception:
        pass

    # Check if hwmon has any fan files at all
    fan_files = glob.glob("/sys/class/hwmon/hwmon*/fan*_input")
    if not fan_files:
        return (
            "No fan sensors found in /sys/class/hwmon.\n"
            "Try: sudo sensors-detect  (installs via: sudo apt install lm-sensors)"
        )

    return "Fan files found but could not be read (check permissions)"


def get_full_snapshot() -> dict:
    return {"fans": get_fan_speeds()}
