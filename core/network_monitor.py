"""
core/network_monitor.py

Network speed (MB/s) is computed as a delta between two psutil counter
reads, so this module keeps a small amount of internal state (the last
reading + timestamp) rather than being purely stateless like the other
monitors. Call get_speed() on a regular cadence (the same QTimer tick
that drives the rest of the dashboard) for sensible numbers.
"""

import socket
import subprocess
import time

import psutil

_last_bytes = None  # (sent, recv) at _last_time
_last_time = None


def get_active_interface() -> str | None:
    """Best-guess 'main' interface: the one with an IPv4 address that
    isn't loopback, preferring interfaces that are currently up."""
    try:
        stats = psutil.net_if_stats()
        addrs = psutil.net_if_addrs()
    except Exception:
        return None

    candidates = []
    for name, addr_list in addrs.items():
        if name == "lo":
            continue
        has_ipv4 = any(a.family == socket.AF_INET for a in addr_list)
        if has_ipv4:
            is_up = stats.get(name).isup if name in stats else False
            candidates.append((is_up, name))

    if not candidates:
        return None

    # Prefer an interface that's up; psutil dict order is insertion order
    # so this isn't alphabetical, but it's stable across calls.
    candidates.sort(key=lambda pair: not pair[0])
    return candidates[0][1]


def get_interface_info(interface: str | None = None) -> dict:
    """IPv4, IPv6, and MAC address for the given (or auto-detected)
    interface, plus a guess at connection type (WiFi vs Ethernet)."""
    if interface is None:
        interface = get_active_interface()

    result = {
        "interface": interface,
        "ipv4": None,
        "ipv6": None,
        "mac": None,
        "connection_type": "Unknown",
    }

    if interface is None:
        return result

    try:
        addrs = psutil.net_if_addrs().get(interface, [])
    except Exception:
        addrs = []

    for addr in addrs:
        if addr.family == socket.AF_INET:
            result["ipv4"] = addr.address
        elif addr.family == socket.AF_INET6:
            # Strip the %scope suffix link-local IPv6 addresses carry.
            result["ipv6"] = addr.address.split("%")[0]
        elif addr.family == psutil.AF_LINK:
            result["mac"] = addr.address

    if interface.startswith(("wl", "wlan")):
        result["connection_type"] = "WiFi"
    elif interface.startswith(("en", "eth")):
        result["connection_type"] = "Ethernet"

    return result


def get_wifi_signal_strength(interface: str | None = None) -> int | None:
    """WiFi signal strength as a percentage, parsed from `iwconfig`.
    Returns None for wired connections or if iwconfig isn't installed."""
    if interface is None:
        interface = get_active_interface()
    if interface is None or not interface.startswith(("wl", "wlan")):
        return None

    try:
        proc = subprocess.run(
            ["iwconfig", interface], capture_output=True, text=True, timeout=5
        )
        for line in proc.stdout.splitlines():
            if "Signal level" in line:
                # Typical line: "... Link Quality=70/70  Signal level=-40 dBm"
                import re

                match = re.search(r"Signal level=(-?\d+)", line)
                if match:
                    dbm = int(match.group(1))
                    # Rough dBm-to-percent conversion (common heuristic).
                    percent = max(0, min(100, 2 * (dbm + 100)))
                    return percent
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        pass
    return None


def get_speed() -> dict:
    """Upload/download speed in MB/s since the last call."""
    global _last_bytes, _last_time

    counters = psutil.net_io_counters()
    now = time.monotonic()

    if _last_bytes is None or _last_time is None:
        _last_bytes = (counters.bytes_sent, counters.bytes_recv)
        _last_time = now
        return {"upload_mbps": 0.0, "download_mbps": 0.0}

    elapsed = now - _last_time
    if elapsed < 0.1:
        # Too soon — return cached values to avoid division artifacts
        return {"upload_mbps": 0.0, "download_mbps": 0.0}

    sent_delta = max(counters.bytes_sent - _last_bytes[0], 0)
    recv_delta = max(counters.bytes_recv - _last_bytes[1], 0)

    upload_mbps = (sent_delta / elapsed) / (1024 ** 2)
    download_mbps = (recv_delta / elapsed) / (1024 ** 2)

    _last_bytes = (counters.bytes_sent, counters.bytes_recv)
    _last_time = now

    return {
        "upload_mbps": round(upload_mbps, 3),
        "download_mbps": round(download_mbps, 3),
    }


def get_total_data_usage() -> dict:
    """Total sent/received since boot, in GB."""
    counters = psutil.net_io_counters()
    return {
        "sent_gb": round(counters.bytes_sent / (1024 ** 3), 3),
        "received_gb": round(counters.bytes_recv / (1024 ** 3), 3),
    }


def get_full_snapshot() -> dict:
    interface = get_active_interface()
    return {
        "speed": get_speed(),
        "interface_info": get_interface_info(interface),
        "wifi_signal": get_wifi_signal_strength(interface),
        "total_usage": get_total_data_usage(),
    }
