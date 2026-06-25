"""
core/power_manager.py

Performance mode switching via `powerprofilesctl` (the standard CLI for
power-profiles-daemon on Pop!_OS/Ubuntu/Fedora). Linux Vantage exposes
four modes in the UI (Quiet/Balanced/Performance/Turbo) but the system
daemon itself only knows three (power-saver/balanced/performance), so
"Quiet" and "Turbo" are mapped onto the nearest system profile — Turbo
still uses "performance" since that's the most aggressive profile the
daemon supports; the distinction mainly matters for the GPU boost toggle,
which Turbo additionally engages.
"""

import subprocess

MODE_MAP = {
    "quiet": "power-saver",
    "balanced": "balanced",
    "performance": "performance",
    "turbo": "performance",
}

DISPLAY_NAMES = {
    "quiet": "Quiet",
    "balanced": "Balanced",
    "performance": "Performance",
    "turbo": "Turbo",
}

MODE_DESCRIPTIONS = {
    "quiet": "Optimized for battery life",
    "balanced": "Balanced performance and efficiency",
    "performance": "Maximum performance for demanding tasks",
    "turbo": "Unrestricted performance and GPU boost",
}


def is_available() -> bool:
    """Whether powerprofilesctl is installed and the daemon is reachable."""
    try:
        proc = subprocess.run(
            ["powerprofilesctl", "list"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return proc.returncode == 0
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return False


def get_current_mode() -> str:
    """Current mode as one of our four app-level keys ('quiet', 'balanced',
    'performance', 'turbo'). Since the daemon can't distinguish
    performance from turbo, we default ambiguous 'performance' readings
    to 'performance' rather than guessing 'turbo'."""
    try:
        proc = subprocess.run(
            ["powerprofilesctl", "get"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        system_mode = proc.stdout.strip()
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return "balanced"

    reverse_map = {"power-saver": "quiet", "balanced": "balanced", "performance": "performance"}
    return reverse_map.get(system_mode, "balanced")


def set_mode(mode: str) -> tuple[bool, str]:
    """Switch performance mode. Returns (success, message) so the UI can
    show an error toast instead of silently failing if powerprofilesctl
    isn't installed or the daemon refuses the request."""
    mode = mode.lower()
    system_profile = MODE_MAP.get(mode)
    if system_profile is None:
        return False, f"Unknown mode: {mode}"

    try:
        proc = subprocess.run(
            ["powerprofilesctl", "set", system_profile],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            return True, f"Switched to {DISPLAY_NAMES[mode]} mode."
        return False, proc.stderr.strip() or "powerprofilesctl returned non-zero."
    except FileNotFoundError:
        return False, "powerprofilesctl not found. Install power-profiles-daemon."
    except subprocess.SubprocessError as exc:
        return False, str(exc)


def get_all_modes() -> list[dict]:
    """Metadata for the four mode cards on the Performance page."""
    return [
        {
            "key": key,
            "name": DISPLAY_NAMES[key],
            "description": MODE_DESCRIPTIONS[key],
        }
        for key in ("quiet", "balanced", "performance", "turbo")
    ]
