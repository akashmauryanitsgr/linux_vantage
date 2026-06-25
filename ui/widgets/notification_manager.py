"""
ui/widgets/notification_manager.py

Desktop notifications via notify2, with per-condition state tracking so
each alert only fires once until the condition clears (per the build
prompt: "Each notification only fires once per condition — store last
state to avoid spam"). The Settings page's per-notification toggles are
checked here too, so a single call site (check_and_notify) can be wired
into the dashboard's refresh cycle without the page-level UI needing to
know about notify2 at all.

notify2 requires a D-Bus session (a real desktop environment) to actually
display anything — init() is wrapped in try/except so the app still runs
fine on systems without a notification daemon (e.g. this CI sandbox),
just silently skipping the visual popup.
"""

try:
    import notify2
    _NOTIFY2_IMPORT_OK = True
except Exception:
    notify2 = None
    _NOTIFY2_IMPORT_OK = False

_initialized = False


def _ensure_init() -> bool:
    global _initialized
    if not _NOTIFY2_IMPORT_OK:
        return False
    if _initialized:
        return True
    try:
        notify2.init("Linux Vantage")
        _initialized = True
    except Exception:
        return False
    return True


def send_alert(title: str, message: str, urgency: str = "normal") -> bool:
    """Show a desktop notification. Returns False (silently) if no
    notification daemon is available rather than raising."""
    if not _ensure_init():
        return False
    try:
        n = notify2.Notification(title, message, "dialog-warning")
        n.set_urgency(
            notify2.URGENCY_CRITICAL if urgency == "critical" else notify2.URGENCY_NORMAL
        )
        n.show()
        return True
    except Exception:
        return False


class NotificationManager:
    """Stateful wrapper around send_alert() that tracks which conditions
    have already fired, so a sustained high-CPU-temp reading triggers
    exactly one notification instead of one every refresh tick.

    Usage (wired into MainWindow's refresh_all_data):
        manager = NotificationManager(settings)
        manager.check_and_notify(cpu_temp=72, gpu_temp=58, ram_percent=91, ...)
    """

    def __init__(self, settings):
        self._settings = settings
        # Tracks whether each condition was already "firing" on the last
        # check, so we only notify on the rising edge (False -> True).
        self._last_state = {
            "cpu_temp": False,
            "gpu_temp": False,
            "ram_usage": False,
            "battery_low": False,
            "battery_full": False,
            "failed_logins": False,
        }
        self._updates_notified_this_session = False
        self._last_failed_login_count = 0

    def _enabled(self, key: str) -> bool:
        return self._settings.get_notification(key)

    def _fire_once(self, condition_key: str, is_active: bool, title: str, message: str, urgency="normal"):
        was_active = self._last_state.get(condition_key, False)
        if is_active and not was_active and self._enabled(condition_key):
            send_alert(title, message, urgency)
        self._last_state[condition_key] = is_active

    def check_and_notify(
        self,
        cpu_temp: float = None,
        gpu_temp: float = None,
        ram_percent: float = None,
        battery_percent: float = None,
        battery_charging: bool = None,
        failed_logins_count: int = None,
        updates_available: int = None,
    ):
        if cpu_temp is not None:
            self._fire_once(
                "cpu_temp",
                cpu_temp > 90,
                "CPU Overheating!",
                f"Current: {cpu_temp:.0f}°C",
                "critical",
            )

        if gpu_temp is not None:
            self._fire_once(
                "gpu_temp",
                gpu_temp > 85,
                "GPU Running Hot!",
                f"Current: {gpu_temp:.0f}°C",
                "critical",
            )

        if ram_percent is not None:
            self._fire_once(
                "ram_usage",
                ram_percent > 90,
                "RAM Almost Full!",
                f"{ram_percent:.0f}% used",
            )

        if battery_percent is not None and battery_charging is not None:
            self._fire_once(
                "battery_low",
                battery_percent < 20 and not battery_charging,
                "Battery Low!",
                "Plug in charger",
                "critical",
            )
            self._fire_once(
                "battery_full",
                battery_percent >= 100 and battery_charging,
                "Battery Full!",
                "Unplug to preserve health",
            )

        if failed_logins_count is not None:
            new_logins = failed_logins_count - self._last_failed_login_count
            if new_logins > 0 and self._enabled("failed_logins"):
                send_alert(
                    "Security Alert",
                    f"{new_logins} failed login attempt(s) detected",
                    "critical",
                )
            self._last_failed_login_count = failed_logins_count

        if (
            updates_available is not None
            and updates_available > 0
            and not self._updates_notified_this_session
            and self._enabled("updates")
        ):
            send_alert(
                "Updates Available",
                f"{updates_available} system updates available",
            )
            self._updates_notified_this_session = True
