"""
config/settings.py

Reads/writes user preferences to ~/.config/linux-vantage/settings.json.
A single Settings instance is created in main.py and passed down to the
MainWindow, tray icon, and every page that needs to read or change a
preference, so there is exactly one in-memory copy and one file on disk.
"""

import json
import os

DEFAULT_SETTINGS = {
    "accent_color": "#9B59B6",
    "font_size": "Medium",            # Small / Medium / Large
    "refresh_interval": 5000,         # ms
    "launch_at_startup": False,
    "minimize_to_tray": True,
    "start_minimized": False,
    "auto_performance_on_ac": True,
    "auto_balanced_on_battery": True,
    "default_performance_mode": "balanced",
    "charge_limit_enabled": False,
    "charge_limit_percent": 80,
    "conservation_mode": False,
    "rapid_charge": False,
    "fan_mode": "auto",               # auto / manual
    "fan_manual_speed": 50,
    "gpu_boost": False,
    "notifications": {
        "cpu_temp": True,
        "gpu_temp": True,
        "ram_usage": True,
        "battery_low": True,
        "battery_full": True,
        "failed_logins": True,
        "updates": True,
    },
}

CONFIG_DIR = os.path.expanduser("~/.config/linux-vantage")
CONFIG_PATH = os.path.join(CONFIG_DIR, "settings.json")


def _deep_merge(base: dict, override: dict) -> dict:
    """Merge override into base recursively so new keys added in a future
    DEFAULT_SETTINGS version don't get wiped out by an older saved file,
    and nested dicts (like 'notifications') merge key-by-key instead of
    replacing the whole sub-dict."""
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


class Settings:
    def __init__(self):
        # Deep-copy DEFAULT_SETTINGS so mutating self._data never touches
        # the module-level template (notifications dict is nested).
        self._data = json.loads(json.dumps(DEFAULT_SETTINGS))
        self.load()

    def load(self):
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r") as f:
                    saved = json.load(f)
                _deep_merge(self._data, saved)
            except (json.JSONDecodeError, OSError):
                # Corrupt or unreadable settings file — fall back to
                # defaults rather than crashing the whole app on launch.
                pass

    def save(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(CONFIG_PATH, "w") as f:
                json.dump(self._data, f, indent=2)
        except OSError:
            pass

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value
        self.save()

    def get_notification(self, key: str) -> bool:
        return self._data.get("notifications", {}).get(key, True)

    def set_notification(self, key: str, value: bool):
        self._data.setdefault("notifications", {})[key] = value
        self.save()

    def all(self) -> dict:
        return self._data
