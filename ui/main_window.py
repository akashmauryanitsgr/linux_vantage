"""
ui/main_window.py

Main window: 220px fixed sidebar with icon+label nav buttons, a
QStackedWidget holding all 8 pages, and a single QTimer that polls every
core monitor and forwards a data bundle to whichever page is currently
visible (per the build prompt: "Only the currently visible page updates
its UI — background pages update when switched to").

Closing the window hides it to the tray instead of quitting, unless the
user has disabled "minimize to tray" in Settings, in which case closing
actually quits the app.
"""

import os

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from assets.styles.theme import build_global_qss, COLORS
from core import (
    battery_monitor,
    cpu_monitor,
    disk_monitor,
    fan_monitor,
    gpu_monitor,
    network_monitor,
    power_manager,
    process_monitor,
    ram_monitor,
    security_monitor,
)
from ui.pages.battery_page import BatteryPage
from ui.pages.dashboard_page import DashboardPage
from ui.pages.hardware_page import HardwarePage
from ui.pages.network_page import NetworkPage
from ui.pages.performance_page import PerformancePage
from ui.pages.security_page import SecurityPage
from ui.pages.settings_page import SettingsPage
from ui.pages.updates_page import UpdatesPage
from ui.widgets.notification_manager import NotificationManager

NAV_ITEMS = [
    ("dashboard", "🏠", "Dashboard"),
    ("performance", "⚡", "Performance"),
    ("battery", "🔋", "Battery"),
    ("hardware", "🖥", "Hardware"),
    ("network", "🌐", "Network"),
    ("security", "🛡", "Security"),
    ("updates", "⬆", "Updates"),
    ("settings", "⚙", "Settings"),
]

# Sections of the data bundle that are slow/expensive and don't need a
# fresh read every single tick — security log parsing in particular can
# involve scanning a multi-MB auth.log, so it's refreshed less often.
SECURITY_REFRESH_EVERY_N_TICKS = 4


class MainWindow(QMainWindow):
    def __init__(self, settings):
        super().__init__()
        self._settings = settings
        self._tray_icon = None  # set externally by main.py after construction
        self._notification_manager = NotificationManager(settings)
        self._tick_count = 0
        self._cached_security_data = {}

        self.setWindowTitle("Linux Vantage")
        self.setMinimumSize(1280, 800)
        self.resize(1600, 900)

        icon_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "assets", "icons", "app_icon.png"
        )
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self._build_layout()
        self._start_refresh_timer()

    # ------------------------------------------------------------------
    def _build_layout(self):
        central = QWidget()
        self.setCentralWidget(central)

        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_sidebar())

        self.page_stack = QStackedWidget()
        root_layout.addWidget(self.page_stack)

        self._pages = {}
        self._add_page("dashboard", DashboardPage(self._settings, power_manager))
        self._add_page("performance", PerformancePage(self._settings, power_manager, gpu_monitor))
        self._add_page("battery", BatteryPage(self._settings))
        self._add_page("hardware", HardwarePage())
        self._add_page("network", NetworkPage())
        self._add_page("security", SecurityPage())
        self._add_page("updates", UpdatesPage())
        self._add_page(
            "settings",
            SettingsPage(
                self._settings,
                on_accent_changed=self._on_accent_changed,
                on_restyle_needed=self._on_restyle_needed,
            ),
        )

        self._switch_page("dashboard")

    def _add_page(self, key: str, widget: QWidget):
        self._pages[key] = widget
        self.page_stack.addWidget(widget)

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 20, 0, 20)
        layout.setSpacing(2)

        # Brand block
        brand_widget = QWidget()
        brand_layout = QVBoxLayout(brand_widget)
        brand_layout.setContentsMargins(20, 0, 16, 20)
        brand_layout.setSpacing(2)

        app_title = QLabel("Linux Vantage")
        title_font = app_title.font()
        title_font.setPointSize(14)
        title_font.setBold(True)
        app_title.setFont(title_font)
        app_title.setStyleSheet(f"color: {COLORS['text_primary']}; letter-spacing: 0.5px;")

        app_sub = QLabel("System Monitor")
        sub_font = app_sub.font()
        sub_font.setPointSize(8)
        app_sub.setFont(sub_font)
        app_sub.setStyleSheet(f"color: {COLORS['accent']}; letter-spacing: 1.5px; font-weight: 600; font-size: 8pt;")

        brand_layout.addWidget(app_title)
        brand_layout.addWidget(app_sub)
        layout.addWidget(brand_widget)

        # Divider
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background-color: {COLORS['border']}; margin: 0 16px;")
        layout.addWidget(divider)
        layout.addSpacing(8)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self._nav_buttons = {}

        for key, icon, label in NAV_ITEMS:
            btn = QPushButton(f"  {icon}   {label}")
            btn.setObjectName("navButton")
            btn.setCheckable(True)
            btn.setMinimumHeight(42)
            btn.clicked.connect(lambda checked, k=key: self._switch_page(k))
            self.nav_group.addButton(btn)
            self._nav_buttons[key] = btn
            layout.addWidget(btn)

        layout.addStretch()

        # Version tag at bottom
        ver_label = QLabel("v1.0.0")
        ver_label.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 9pt; padding: 0 20px;")
        layout.addWidget(ver_label)

        return sidebar

    def _switch_page(self, key: str):
        widget = self._pages.get(key)
        if widget is None:
            return
        self.page_stack.setCurrentWidget(widget)
        self._nav_buttons[key].setChecked(True)

        # Immediately refresh the page we just switched to, so the user
        # never sees stale/placeholder data while waiting for the next
        # timer tick — matches the build prompt's "background pages
        # update when switched to" requirement.
        self.refresh_all_data(force_full=True)

    # ------------------------------------------------------------------
    def _start_refresh_timer(self):
        self.refresh_timer = QTimer(self)
        interval = self._settings.get("refresh_interval", 1000)
        self.refresh_timer.setInterval(interval)
        self.refresh_timer.timeout.connect(self.refresh_all_data)
        self.refresh_timer.start()

    def set_refresh_interval(self, milliseconds: int):
        self.refresh_timer.setInterval(milliseconds)

    # ------------------------------------------------------------------
    def refresh_all_data(self, force_full: bool = False):
        """Gathers a fresh data bundle from every core monitor and
        forwards it to the currently visible page's update_ui(). Cheap
        monitors (cpu/ram/network/...) run every tick; the security
        monitor (log parsing) runs every Nth tick to keep refreshes snappy,
        unless force_full=True (right after switching to the Security page)."""
        self._tick_count += 1

        data = {
            "cpu": cpu_monitor.get_full_snapshot(),
            "gpu": gpu_monitor.get_full_snapshot(),
            "ram": ram_monitor.get_full_snapshot(),
            "disk": disk_monitor.get_full_snapshot(),
            "battery": battery_monitor.get_full_snapshot(),
            "network": network_monitor.get_full_snapshot(),
            "fan": fan_monitor.get_full_snapshot(),
            "processes": process_monitor.get_top_processes(10, "cpu_percent"),
        }

        current_widget = self.page_stack.currentWidget()
        is_security_page = current_widget is self._pages.get("security")

        if is_security_page and (
            force_full or self._tick_count % SECURITY_REFRESH_EVERY_N_TICKS == 0
        ):
            self._cached_security_data = security_monitor.get_full_snapshot()
        data["security"] = self._cached_security_data

        if hasattr(current_widget, "update_ui"):
            current_widget.update_ui(data)

        self._check_notifications(data)
        self._update_tray_tooltip(data)

    def _check_notifications(self, data: dict):
        cpu_temp = data["cpu"].get("temperature")
        gpu_temp = data["gpu"].get("temperature") if data["gpu"].get("available") else None
        ram_percent = data["ram"].get("ram", {}).get("percent")
        battery = data["battery"]
        failed_logins = data.get("security", {}).get("failed_logins", {}).get("count_24h")

        self._notification_manager.check_and_notify(
            cpu_temp=cpu_temp,
            gpu_temp=gpu_temp,
            ram_percent=ram_percent,
            battery_percent=battery.get("percent"),
            battery_charging=battery.get("charging"),
            failed_logins_count=failed_logins,
        )

    def _update_tray_tooltip(self, data: dict):
        if self._tray_icon is None:
            return
        cpu_percent = data["cpu"].get("percent", 0)
        gpu_percent = data["gpu"].get("usage") if data["gpu"].get("available") else None
        temp = data["cpu"].get("temperature")
        self._tray_icon.update_tooltip(cpu_percent, gpu_percent, temp)

    def set_tray_icon(self, tray_icon):
        self._tray_icon = tray_icon

    # ------------------------------------------------------------------
    def sync_mode_buttons(self):
        """Called after the performance mode changes from outside the
        Dashboard/Performance pages (e.g. the tray menu), so all three
        mode-selector UIs stay in agreement."""
        dashboard = self._pages.get("dashboard")
        if dashboard and hasattr(dashboard, "sync_mode_buttons"):
            dashboard.sync_mode_buttons()
        performance = self._pages.get("performance")
        if performance and hasattr(performance, "sync_mode_buttons"):
            performance.sync_mode_buttons()

    # ------------------------------------------------------------------
    def _on_accent_changed(self, _hex_color: str):
        self._on_restyle_needed()

    def _on_restyle_needed(self):
        from PyQt6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_global_qss())

    # ------------------------------------------------------------------
    def closeEvent(self, event):
        if self._settings.get("minimize_to_tray", True) and self._tray_icon is not None:
            event.ignore()
            self.hide()
        else:
            event.accept()
