"""
core/security_monitor.py

Read-only security awareness data: failed login attempts and recent sudo
usage (parsed from /var/log/auth.log), firewall status (ufw), open ports
(ss), and disk encryption status (lsblk). Per the build prompt, this page
never offers "fix" actions — it's purely informational.

Reading /var/log/auth.log requires the user to be in the 'adm' group
(README instructs `sudo usermod -aG adm $USER`) — if it's not readable,
every log-parsing function here returns an empty list rather than raising,
and the UI can show "Log access unavailable — see README" instead.
"""

import re
import subprocess
from datetime import datetime, timedelta

AUTH_LOG_PATH = "/var/log/auth.log"


def _read_auth_log_lines() -> list[str]:
    try:
        with open(AUTH_LOG_PATH, "r", errors="replace") as f:
            return f.readlines()
    except (OSError, PermissionError):
        return []


def is_auth_log_readable() -> bool:
    import os

    return os.access(AUTH_LOG_PATH, os.R_OK)


def get_failed_logins(hours: int = 24, limit: int = 5) -> dict:
    """Count of failed SSH/local login attempts in the last `hours` hours,
    plus the most recent `limit` attempts with timestamp/user/IP."""
    lines = _read_auth_log_lines()
    if not lines:
        return {"count_24h": 0, "recent": [], "log_readable": is_auth_log_readable()}

    cutoff = datetime.now() - timedelta(hours=hours)
    current_year = datetime.now().year

    # Two distinct line shapes appear in auth.log for failed logins, so
    # they get separate patterns rather than one fragile combined regex:
    #   1) "Failed password for [invalid user] <name> from <ip> port ..."
    #   2) "...authentication failure; ... rhost=<ip> user=<name>"
    pattern_failed_password = re.compile(
        r"^(\w{3}\s+\d+\s+\d+:\d+:\d+).*Failed password for "
        r"(?:invalid user )?(\S+) from ([\d.:a-fA-F]+)"
    )
    pattern_auth_failure = re.compile(
        r"^(\w{3}\s+\d+\s+\d+:\d+:\d+).*authentication failure.*?"
        r"rhost=([\d.:a-fA-F]+)(?:\s+user=(\S+))?"
    )

    matches = []
    for line in lines:
        timestamp_str = user = ip = None

        if "Failed password" in line:
            match = pattern_failed_password.search(line)
            if match:
                timestamp_str, user, ip = match.groups()
        elif "authentication failure" in line:
            match = pattern_auth_failure.search(line)
            if match:
                timestamp_str, ip, user = match.groups()

        if timestamp_str is None:
            continue

        try:
            ts = datetime.strptime(
                f"{current_year} {timestamp_str}", "%Y %b %d %H:%M:%S"
            )
        except ValueError:
            continue

        matches.append(
            {
                "timestamp": ts,
                "user": user or "unknown",
                "ip": ip or "unknown",
            }
        )

    recent_count = sum(1 for m in matches if m["timestamp"] >= cutoff)
    matches.sort(key=lambda m: m["timestamp"], reverse=True)

    recent = [
        {
            "timestamp": m["timestamp"].strftime("%Y-%m-%d %H:%M:%S"),
            "user": m["user"],
            "ip": m["ip"],
        }
        for m in matches[:limit]
    ]

    return {"count_24h": recent_count, "recent": recent, "log_readable": True}


def get_recent_sudo_commands(limit: int = 10) -> list[dict]:
    """Last `limit` sudo invocations parsed from auth.log: timestamp,
    user, and command run."""
    lines = _read_auth_log_lines()
    if not lines:
        return []

    current_year = datetime.now().year
    pattern = re.compile(
        r"^(\w{3}\s+\d+\s+\d+:\d+:\d+).*sudo:\s*(\S+)\s*:.*COMMAND=(.+)$"
    )

    results = []
    for line in lines:
        if "sudo:" not in line or "COMMAND=" not in line:
            continue
        match = pattern.search(line)
        if not match:
            continue
        timestamp_str, user, command = match.groups()
        try:
            ts = datetime.strptime(
                f"{current_year} {timestamp_str}", "%Y %b %d %H:%M:%S"
            )
        except ValueError:
            continue
        results.append(
            {
                "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "user": user,
                "command": command.strip(),
            }
        )

    results.sort(key=lambda r: r["timestamp"], reverse=True)
    return results[:limit]


def get_firewall_status() -> dict:
    """ufw status + parsed rule list. Requires root, so a permission
    failure shows 'Unknown' rather than crashing."""
    try:
        proc = subprocess.run(
            ["sudo", "-n", "ufw", "status"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        output = proc.stdout
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return {"active": None, "rules": [], "status_text": "ufw not available"}

    if not output:
        return {"active": None, "rules": [], "status_text": "Unknown (needs sudo)"}

    active = "Status: active" in output
    rules = []
    in_rules_section = False
    for line in output.splitlines():
        if line.strip().startswith("To") and "Action" in line:
            in_rules_section = True
            continue
        if in_rules_section and line.strip() and not line.strip().startswith("--"):
            parts = line.split()
            if len(parts) >= 3:
                rules.append(
                    {
                        "to": parts[0],
                        "action": parts[1],
                        "from": " ".join(parts[2:]),
                    }
                )

    return {
        "active": active,
        "rules": rules,
        "status_text": "Active" if active else "Inactive",
    }


RISKY_PORTS = {21: "FTP", 23: "Telnet", 25: "SMTP", 110: "POP3", 139: "NetBIOS"}


def get_open_ports() -> list[dict]:
    """Listening TCP/UDP ports via `ss -tulnp`, flagging well-known risky
    ports (FTP, Telnet, etc.) for the UI to highlight in yellow."""
    try:
        proc = subprocess.run(
            ["ss", "-tulnp"], capture_output=True, text=True, timeout=5
        )
        lines = proc.stdout.splitlines()[1:]  # skip header
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return []

    results = []
    for line in lines:
        parts = line.split()
        if len(parts) < 5:
            continue
        protocol = parts[0]
        local_addr = parts[4]

        port_match = re.search(r":(\d+)$", local_addr)
        if not port_match:
            continue
        port = int(port_match.group(1))

        process_name, pid = "Unknown", "N/A"
        proc_match = re.search(r'users:\(\("([^"]+)",pid=(\d+)', line)
        if proc_match:
            process_name, pid = proc_match.group(1), proc_match.group(2)

        results.append(
            {
                "port": port,
                "protocol": protocol,
                "process": process_name,
                "pid": pid,
                "risky": port in RISKY_PORTS,
                "risky_label": RISKY_PORTS.get(port),
            }
        )

    # De-duplicate (TCP/UDP listeners often appear twice for v4/v6).
    seen = set()
    deduped = []
    for r in results:
        key = (r["port"], r["protocol"], r["pid"])
        if key not in seen:
            seen.add(key)
            deduped.append(r)

    return deduped


def get_disk_encryption_status() -> dict:
    """Whether any block device is using LUKS encryption, via lsblk."""
    try:
        proc = subprocess.run(
            ["lsblk", "-o", "NAME,TYPE,FSTYPE"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        output = proc.stdout
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return {"encrypted": None, "status_text": "Unable to check"}

    encrypted = "crypto_LUKS" in output
    return {
        "encrypted": encrypted,
        "status_text": "LUKS Encrypted" if encrypted else "Not Encrypted",
    }


def get_full_snapshot() -> dict:
    return {
        "failed_logins": get_failed_logins(),
        "sudo_commands": get_recent_sudo_commands(),
        "firewall": get_firewall_status(),
        "open_ports": get_open_ports(),
        "encryption": get_disk_encryption_status(),
    }
