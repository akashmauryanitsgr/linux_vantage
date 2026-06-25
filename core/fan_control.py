"""
core/fan_control.py

Fan boost control for Lenovo Legion Pro 5.

Reality: fan_mode sysfs on this hardware gets immediately overridden by EC.
Real fan boost is achieved via platform_profile — same as what Lenovo
Vantage does on Windows internally.

  Auto  → platform_profile = balanced  (EC controls fans normally)
  Boost → platform_profile = max-power (EC runs fans at maximum)
"""

import subprocess

FAN_MODE_PATH = (
    "/sys/devices/pci0000:00/0000:00:1f.0/PNP0C09:00/VPC2004:00/fan_mode"
)

PLATFORM_PROFILE_PATH = "/sys/firmware/acpi/platform_profile"

MODE_TO_PROFILE = {
    "auto": "balanced",
    "boost": "max-power",
}

PROFILE_TO_MODE = {
    "balanced": "auto",
    "max-power": "boost",
    "low-power": "auto",
    "performance": "auto",
    "custom": "auto",
}


def _write_platform_profile(profile: str) -> tuple[bool, str]:
    """Write platform_profile via sudo -n tee (passwordless sudoers required)."""
    try:
        result = subprocess.run(
            ["sudo", "-n", "tee", PLATFORM_PROFILE_PATH],
            input=profile,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            return True, ""
        return False, result.stderr.strip()
    except Exception as e:
        return False, str(e)


def set_fan_mode(mode: str) -> tuple[bool, str]:
    """
    Auto  → balanced profile  (fans controlled by EC normally)
    Boost → max-power profile (EC pushes fans to maximum)
    """
    mode = mode.lower()
    profile = MODE_TO_PROFILE.get(mode)
    if profile is None:
        return False, f"Unknown mode: {mode}"

    ok, err = _write_platform_profile(profile)
    if ok:
        return True, ""

    # Fallback: direct write (works if user owns the file)
    try:
        with open(PLATFORM_PROFILE_PATH, "w") as f:
            f.write(profile)
        return True, ""
    except Exception:
        pass

    return False, f"Permission denied. Run: bash setup_fan_control.sh\n{err}"


def get_current_fan_mode() -> str:
    """Read current mode from platform_profile."""
    try:
        with open(PLATFORM_PROFILE_PATH) as f:
            profile = f.read().strip()
        return PROFILE_TO_MODE.get(profile, "auto")
    except Exception:
        return "auto"


def is_available() -> bool:
    try:
        with open(PLATFORM_PROFILE_PATH):
            return True
    except Exception:
        return False
