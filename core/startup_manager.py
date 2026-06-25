"""
core/startup_manager.py

Manages two kinds of autostart entries on Linux:
  1. systemd user services (~/.config/systemd/user/*.service), toggled
     via `systemctl --user enable/disable`.
  2. XDG .desktop autostart entries (~/.config/autostart/*.desktop),
     toggled by adding/removing a "Hidden=true" or "X-GNOME-Autostart-
     enabled=false" line — this is the standard way desktop environments
     themselves disable an autostart entry without deleting the file.

Both are surfaced together in a single list for the Hardware page's
"Startup Apps Manager" section, with a shared enable/disable API.
"""

import configparser
import os
import subprocess

SYSTEMD_USER_DIR = os.path.expanduser("~/.config/systemd/user")
AUTOSTART_DIR = os.path.expanduser("~/.config/autostart")

LINUX_VANTAGE_AUTOSTART_PATH = os.path.join(AUTOSTART_DIR, "linux-vantage.desktop")
LINUX_VANTAGE_DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name=Linux Vantage
Comment=System monitoring and control
Exec={exec_path}
Icon=linux-vantage
X-GNOME-Autostart-enabled=true
Hidden=false
"""


def _list_systemd_user_services() -> list[dict]:
    results = []
    if not os.path.isdir(SYSTEMD_USER_DIR):
        return results

    for filename in os.listdir(SYSTEMD_USER_DIR):
        if not filename.endswith(".service"):
            continue
        service_name = filename
        enabled = _is_systemd_service_enabled(service_name)
        results.append(
            {
                "type": "systemd",
                "id": service_name,
                "name": service_name.replace(".service", ""),
                "description": "systemd user service",
                "enabled": enabled,
            }
        )
    return results


def _is_systemd_service_enabled(service_name: str) -> bool:
    try:
        proc = subprocess.run(
            ["systemctl", "--user", "is-enabled", service_name],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return proc.stdout.strip() == "enabled"
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return False


def _list_desktop_autostart_entries() -> list[dict]:
    results = []
    if not os.path.isdir(AUTOSTART_DIR):
        return results

    for filename in os.listdir(AUTOSTART_DIR):
        if not filename.endswith(".desktop"):
            continue
        path = os.path.join(AUTOSTART_DIR, filename)
        entry = _parse_desktop_entry(path)
        if entry is None:
            continue
        results.append(
            {
                "type": "desktop",
                "id": filename,
                "name": entry.get("Name", filename.replace(".desktop", "")),
                "description": entry.get("Comment", ""),
                "enabled": entry.get("_enabled", True),
            }
        )
    return results


def _parse_desktop_entry(path: str) -> dict | None:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read(path)
    except (configparser.Error, OSError):
        return None

    if "Desktop Entry" not in parser:
        return None

    section = parser["Desktop Entry"]
    hidden = section.get("Hidden", "false").lower() == "true"
    gnome_disabled = section.get(
        "X-GNOME-Autostart-enabled", "true"
    ).lower() == "false"

    return {
        "Name": section.get("Name", ""),
        "Comment": section.get("Comment", ""),
        "_enabled": not (hidden or gnome_disabled),
    }


def list_startup_items() -> list[dict]:
    """Combined list of systemd user services + desktop autostart entries
    for the Hardware page's startup apps manager."""
    return _list_systemd_user_services() + _list_desktop_autostart_entries()


def set_systemd_service_enabled(service_name: str, enabled: bool) -> tuple[bool, str]:
    action = "enable" if enabled else "disable"
    try:
        proc = subprocess.run(
            ["systemctl", "--user", action, service_name],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            return True, f"{service_name} {action}d."
        return False, proc.stderr.strip() or f"Failed to {action} {service_name}."
    except (subprocess.SubprocessError, OSError, FileNotFoundError) as exc:
        return False, str(exc)


def set_desktop_autostart_enabled(filename: str, enabled: bool) -> tuple[bool, str]:
    path = os.path.join(AUTOSTART_DIR, filename)
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read(path)
        if "Desktop Entry" not in parser:
            return False, "Not a valid .desktop file."

        parser["Desktop Entry"]["X-GNOME-Autostart-enabled"] = (
            "true" if enabled else "false"
        )
        with open(path, "w") as f:
            parser.write(f, space_around_delimiters=False)
        return True, f"{filename} {'enabled' if enabled else 'disabled'}."
    except (configparser.Error, OSError) as exc:
        return False, str(exc)


def set_item_enabled(item_type: str, item_id: str, enabled: bool) -> tuple[bool, str]:
    """Dispatch helper so the UI doesn't need to know which backend a
    given startup item uses."""
    if item_type == "systemd":
        return set_systemd_service_enabled(item_id, enabled)
    if item_type == "desktop":
        return set_desktop_autostart_enabled(item_id, enabled)
    return False, f"Unknown startup item type: {item_type}"


def is_launch_at_startup_enabled() -> bool:
    """Whether Linux Vantage itself is registered to autostart."""
    return os.path.exists(LINUX_VANTAGE_AUTOSTART_PATH)


def set_launch_at_startup(enabled: bool, exec_path: str = "linux-vantage") -> tuple[bool, str]:
    """Create or remove Linux Vantage's own autostart .desktop entry —
    backs the 'Launch at startup' toggle on the Settings page."""
    try:
        if enabled:
            os.makedirs(AUTOSTART_DIR, exist_ok=True)
            with open(LINUX_VANTAGE_AUTOSTART_PATH, "w") as f:
                f.write(LINUX_VANTAGE_DESKTOP_ENTRY.format(exec_path=exec_path))
            return True, "Linux Vantage will launch at startup."
        else:
            if os.path.exists(LINUX_VANTAGE_AUTOSTART_PATH):
                os.remove(LINUX_VANTAGE_AUTOSTART_PATH)
            return True, "Linux Vantage removed from startup."
    except OSError as exc:
        return False, str(exc)
