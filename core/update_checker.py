"""
core/update_checker.py

apt update checking via `apt list --upgradable`. The actual install step
is intentionally NOT a blocking subprocess.run() call here — per the
build prompt, the Updates page runs the privileged install through a
QProcess so it can stream live terminal output into a dialog and prompt
for sudo via QInputDialog rather than a terminal prompt. This module only
provides the command list / parsing helpers; ui/pages/updates_page.py
owns the actual QProcess lifecycle.
"""

import subprocess


def get_upgradable_packages() -> list[dict]:
    """Parse `apt list --upgradable` output into structured rows.
    Typical line: 'pkgname/repo new_version arch [upgradable from: old]'
    """
    try:
        proc = subprocess.run(
            ["apt", "list", "--upgradable"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        lines = proc.stdout.splitlines()
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return []

    results = []
    for line in lines:
        if "/" not in line or "upgradable from" not in line:
            continue
        try:
            name_repo, rest = line.split(" ", 1)
            name = name_repo.split("/")[0]
            new_version = rest.split()[0]
            old_version = rest.split("upgradable from:")[1].strip().strip("]")
            results.append(
                {
                    "name": name,
                    "current_version": old_version,
                    "new_version": new_version,
                }
            )
        except (IndexError, ValueError):
            continue
    return results


def get_update_count() -> int:
    return len(get_upgradable_packages())


def refresh_package_index() -> tuple[bool, str]:
    """Runs `apt update` (no sudo — relies on caller already having
    privileges, or being run via the same QProcess+password flow as the
    upgrade step). Kept separate from get_upgradable_packages() so the
    UI can show a spinner specifically during the (slower) index refresh."""
    try:
        proc = subprocess.run(
            ["apt", "update"], capture_output=True, text=True, timeout=60
        )
        if proc.returncode == 0:
            return True, "Package index refreshed."
        return False, proc.stderr.strip() or "apt update failed."
    except (subprocess.SubprocessError, OSError, FileNotFoundError) as exc:
        return False, str(exc)


def build_install_command(password: str) -> list[str]:
    """Builds the argv list for the privileged upgrade command. The
    Updates page's QProcess is expected to invoke this with `sudo -S`
    reading the password from stdin (written once, then closed) — NOT
    via the `echo password | sudo -S ...` shell pattern, since piping a
    password through `echo` leaves it visible in the process list (`ps`)
    for the brief moment the pipeline runs. Writing to QProcess's stdin
    directly avoids that.

    The password itself is never logged, written to disk, or returned
    by this function in any logged/printed form — the caller must also
    avoid printing the returned command's surrounding context."""
    return ["sudo", "-S", "apt", "upgrade", "-y"]


def get_bios_info() -> dict:
    """Current BIOS version and vendor, read from sysfs (no sudo
    required) — used on the Updates page's 'BIOS & Driver Info' card."""

    def _read(path: str) -> str | None:
        try:
            with open(path) as f:
                return f.read().strip()
        except OSError:
            return None

    return {
        "version": _read("/sys/class/dmi/id/bios_version") or "N/A",
        "vendor": _read("/sys/class/dmi/id/bios_vendor") or "N/A",
        "date": _read("/sys/class/dmi/id/bios_date") or "N/A",
    }
