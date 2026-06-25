"""
ui/tray_icon.py

System tray icon: left-click toggles the main window's visibility,
right-click shows a context menu with Open/Performance-Mode-submenu/Quit.
Closing the main window hides it to tray instead of quitting — only the
tray menu's Quit actually exits the app (wired in MainWindow.closeEvent
+ main.py's app.setQuitOnLastWindowClosed(False)).
"""

import os

from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

from core import power_manager

ICON_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "assets", "icons", "tray_icon.png"
)


class TrayIcon(QSystemTrayIcon):
    def __init__(self, main_window, settings, parent=None):
        # Fall back to a built-in Qt icon if the asset file isn't present
        # (e.g. a fresh checkout before icons are added) so the tray icon
        # still shows something instead of silently failing to appear.
        if os.path.exists(ICON_PATH):
            icon = QIcon(ICON_PATH)
        else:
            icon = QApplication.style().standardIcon(
                QStyle.StandardPixmap.SP_ComputerIcon
            )

        super().__init__(icon, parent)
        self._main_window = main_window
        self._settings = settings

        self.setToolTip("Linux Vantage")
        self.activated.connect(self._on_activated)

        self._build_menu()
        self.show()

    def _build_menu(self):
        menu = QMenu()

        open_action = QAction("Open Linux Vantage", menu)
        open_action.triggered.connect(self._show_window)
        menu.addAction(open_action)

        mode_menu = QMenu("Performance Mode", menu)
        for mode_key, mode_name in (
            ("quiet", "Quiet"),
            ("balanced", "Balanced"),
            ("performance", "Performance"),
            ("turbo", "Turbo"),
        ):
            action = QAction(mode_name, mode_menu)
            action.triggered.connect(lambda checked, k=mode_key: self._set_mode(k))
            mode_menu.addAction(action)
        menu.addMenu(mode_menu)

        menu.addSeparator()

        quit_action = QAction("Quit", menu)
        quit_action.triggered.connect(self._quit_app)
        menu.addAction(quit_action)

        self.setContextMenu(menu)

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._toggle_window()

    def _toggle_window(self):
        if self._main_window.isVisible():
            self._main_window.hide()
        else:
            self._show_window()

    def _show_window(self):
        self._main_window.show()
        self._main_window.raise_()
        self._main_window.activateWindow()

    def _set_mode(self, mode_key: str):
        success, _message = power_manager.set_mode(mode_key)
        if success:
            self._settings.set("default_performance_mode", mode_key)
            if hasattr(self._main_window, "sync_mode_buttons"):
                self._main_window.sync_mode_buttons()

    def _quit_app(self):
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def update_tooltip(self, cpu_percent: float, gpu_percent, temp: float):
        """Called from MainWindow's refresh cycle to keep the tray
        tooltip's live stats current, per the build spec's
        'Linux Vantage | CPU: 45% | GPU: 23% | Temp: 67°C' example."""
        gpu_text = f"{gpu_percent:.0f}%" if gpu_percent is not None else "N/A"
        temp_text = f"{temp:.0f}°C" if temp is not None else "N/A"
        self.setToolTip(
            f"Linux Vantage | CPU: {cpu_percent:.0f}% | GPU: {gpu_text} | Temp: {temp_text}"
        )
