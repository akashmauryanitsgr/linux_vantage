"""
main.py

Entry point — launches the QApplication, applies the global QSS theme,
constructs the MainWindow and TrayIcon, and starts the event loop.
Mirrors the build prompt's main.py example, with the addition of
applying the theme stylesheet at startup (per "Key Implementation
Notes" point 8: apply global QSS once via app.setStyleSheet()).
"""

import sys

from PyQt6.QtWidgets import QApplication

from assets.styles.theme import build_global_qss
from config.settings import Settings
from ui.main_window import MainWindow
from ui.tray_icon import TrayIcon


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Linux Vantage")
    app.setQuitOnLastWindowClosed(False)  # keeps running in tray

    app.setStyleSheet(build_global_qss())

    settings = Settings()
    window = MainWindow(settings)
    tray = TrayIcon(window, settings)
    window.set_tray_icon(tray)

    if not settings.get("start_minimized"):
        window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
