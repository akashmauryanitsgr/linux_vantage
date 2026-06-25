"""
core/process_monitor.py

Top-N processes by CPU% or RAM%, used by the dashboard's process table
and the Security page's "high CPU" flagging. Iterating psutil.process_iter
with cpu_percent(interval=None) relies on each Process object having been
seen before (psutil caches per-pid CPU deltas internally), so the very
first call after app startup will show 0% for everything — this is normal
and self-corrects on the next refresh tick, same as `top`/`htop` behave.
"""

import psutil


def _safe_process_info(proc) -> dict | None:
    try:
        info = proc.info
        return {
            "pid": info["pid"],
            "name": info.get("name") or "Unknown",
            "username": info.get("username") or "N/A",
            "cpu_percent": round(info.get("cpu_percent") or 0.0, 1),
            "memory_percent": round(info.get("memory_percent") or 0.0, 1),
        }
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        # Process exited between iteration and info access, or we lack
        # permission to read it (some root-owned processes) — skip safely.
        return None


def get_all_processes() -> list[dict]:
    """Snapshot of every readable process. Processes psutil can't read
    (permission-denied, already exited) are silently skipped rather than
    crashing the whole table."""
    results = []
    for proc in psutil.process_iter(
        ["pid", "name", "username", "cpu_percent", "memory_percent"]
    ):
        info = _safe_process_info(proc)
        if info is not None:
            results.append(info)
    return results


def get_top_processes(n: int = 5, sort_by: str = "cpu_percent") -> list[dict]:
    """Top N processes sorted by 'cpu_percent' or 'memory_percent'."""
    processes = get_all_processes()
    processes.sort(key=lambda p: p.get(sort_by, 0.0), reverse=True)
    return processes[:n]


def get_root_processes() -> list[dict]:
    """All processes currently running as root — used on the Security
    page's read-only awareness view."""
    return [p for p in get_all_processes() if p["username"] == "root"]


def get_high_cpu_processes(threshold: float = 80.0) -> list[dict]:
    """Processes using more than `threshold`% CPU, for the Security
    page's orange-flag warning."""
    return [p for p in get_all_processes() if p["cpu_percent"] > threshold]
