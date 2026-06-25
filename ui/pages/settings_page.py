"""
ui/pages/settings_page.py

All user preferences, organized into the five sections from the build
spec: Appearance, Behavior, Notifications, Power, About. Every control
writes straight to Settings on change — there's no separate "Save"
button since config/settings.py already persists on every set() call.
"""

import sys

from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from assets.styles.theme import ACCENT_PRESETS, COLORS, FONT_SCALE, set_accent_color
from core import startup_manager
from ui.widgets.stat_card import StatCard


class ColorSwatch(QPushButton):
    """A small round, checkable color swatch button for the accent
    color picker."""

    def __init__(self, hex_color: str, parent=None):
        super().__init__(parent)
        self.hex_color = hex_color
        self.setCheckable(True)
        self.setFixedSize(32, 32)
        self._apply_style()

    def _apply_style(self):
        border = f"3px solid {COLORS['text_primary']}" if self.isChecked() else "2px solid transparent"
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.hex_color};
                border-radius: 16px;
                border: {border};
            }}
        """)

    def setChecked(self, checked: bool):
        super().setChecked(checked)
        self._apply_style()


class SettingsPage(QWidget):
    def __init__(self, settings, on_accent_changed=None, on_restyle_needed=None, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._on_accent_changed = on_accent_changed
        self._on_restyle_needed = on_restyle_needed
        self._swatches: list[ColorSwatch] = []

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer_layout.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        title = QLabel("Settings")
        title_font = title.font()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)
        root.addWidget(title)

        root.addWidget(self._build_appearance_card())
        root.addWidget(self._build_behavior_card())
        root.addWidget(self._build_notifications_card())
        root.addWidget(self._build_power_card())
        root.addWidget(self._build_about_card())
        root.addStretch()

    # ------------------------------------------------------------------
    def _build_appearance_card(self):
        card = StatCard(title="Appearance")

        swatch_row = QHBoxLayout()
        swatch_row.addWidget(QLabel("Accent Color"))
        swatch_row.addStretch()

        current_accent = self._settings.get("accent_color", COLORS["accent"])
        for name, hex_color in ACCENT_PRESETS.items():
            swatch = ColorSwatch(hex_color)
            swatch.setToolTip(name)
            swatch.setChecked(hex_color.lower() == current_accent.lower())
            swatch.clicked.connect(lambda checked, c=hex_color: self._on_swatch_clicked(c))
            self._swatches.append(swatch)
            swatch_row.addWidget(swatch)

        card.add_layout(swatch_row)

        font_row = QHBoxLayout()
        font_row.addWidget(QLabel("Font Size"))
        font_row.addStretch()
        self.font_size_combo = QComboBox()
        self.font_size_combo.addItems(list(FONT_SCALE.keys()))
        self.font_size_combo.setCurrentText(self._settings.get("font_size", "Medium"))
        self.font_size_combo.currentTextChanged.connect(self._on_font_size_changed)
        font_row.addWidget(self.font_size_combo)
        card.add_layout(font_row)

        return card

    def _on_swatch_clicked(self, hex_color: str):
        for swatch in self._swatches:
            swatch.setChecked(swatch.hex_color.lower() == hex_color.lower())

        self._settings.set("accent_color", hex_color)
        set_accent_color(hex_color)
        if self._on_accent_changed:
            self._on_accent_changed(hex_color)

    def _on_font_size_changed(self, size: str):
        self._settings.set("font_size", size)
        if self._on_restyle_needed:
            self._on_restyle_needed()

    # ------------------------------------------------------------------
    def _build_behavior_card(self):
        card = StatCard(title="Behavior")

        self.launch_at_startup_checkbox = self._add_toggle_row(
            card, "Launch at startup", self._settings.get("launch_at_startup", False),
            self._on_launch_at_startup_toggled,
        )
        self.minimize_to_tray_checkbox = self._add_toggle_row(
            card, "Minimize to tray on close", self._settings.get("minimize_to_tray", True),
            lambda checked: self._settings.set("minimize_to_tray", checked),
        )
        self.start_minimized_checkbox = self._add_toggle_row(
            card, "Start minimized to tray", self._settings.get("start_minimized", False),
            lambda checked: self._settings.set("start_minimized", checked),
        )

        refresh_row = QHBoxLayout()
        refresh_row.addWidget(QLabel("Data Refresh Rate"))
        refresh_row.addStretch()
        self.refresh_combo = QComboBox()
        self.refresh_combo.addItems(["2s", "5s", "10s"])
        current_interval = self._settings.get("refresh_interval", 5000)
        self.refresh_combo.setCurrentText(f"{current_interval // 1000}s")
        self.refresh_combo.currentTextChanged.connect(self._on_refresh_rate_changed)
        refresh_row.addWidget(self.refresh_combo)
        card.add_layout(refresh_row)

        return card

    def _on_launch_at_startup_toggled(self, checked: bool):
        self._settings.set("launch_at_startup", checked)
        exec_path = sys.argv[0] if sys.argv else "linux-vantage"
        startup_manager.set_launch_at_startup(checked, exec_path)

    def _on_refresh_rate_changed(self, text: str):
        seconds = int(text.rstrip("s"))
        self._settings.set("refresh_interval", seconds * 1000)

    # ------------------------------------------------------------------
    def _build_notifications_card(self):
        card = StatCard(title="Notifications")

        labels = [
            ("cpu_temp", "CPU temperature > 90°C alert"),
            ("gpu_temp", "GPU temperature > 85°C alert"),
            ("ram_usage", "RAM usage > 90% alert"),
            ("battery_low", "Battery low < 20% alert"),
            ("battery_full", "Battery fully charged alert"),
            ("failed_logins", "Failed login attempt detected alert"),
            ("updates", "Updates available alert"),
        ]

        for key, label in labels:
            self._add_toggle_row(
                card, label, self._settings.get_notification(key),
                lambda checked, k=key: self._settings.set_notification(k, checked),
            )

        return card

    # ------------------------------------------------------------------
    def _build_power_card(self):
        card = StatCard(title="Power")

        self._add_toggle_row(
            card, "Auto switch to Performance when plugged in",
            self._settings.get("auto_performance_on_ac", True),
            lambda checked: self._settings.set("auto_performance_on_ac", checked),
        )
        self._add_toggle_row(
            card, "Auto switch to Balanced when unplugged",
            self._settings.get("auto_balanced_on_battery", True),
            lambda checked: self._settings.set("auto_balanced_on_battery", checked),
        )

        default_row = QHBoxLayout()
        default_row.addWidget(QLabel("Default Performance Mode"))
        default_row.addStretch()
        self.default_mode_combo = QComboBox()
        self.default_mode_combo.addItems(["Quiet", "Balanced", "Performance", "Turbo"])
        self.default_mode_combo.setCurrentText(
            self._settings.get("default_performance_mode", "balanced").capitalize()
        )
        self.default_mode_combo.currentTextChanged.connect(
            lambda text: self._settings.set("default_performance_mode", text.lower())
        )
        default_row.addWidget(self.default_mode_combo)
        card.add_layout(default_row)

        return card

    # ------------------------------------------------------------------
    def _build_about_card(self):
        card = StatCard(title="About")

        from PyQt6.QtCore import QT_VERSION_STR
        import platform as platform_module

        rows = [
            ("App Name", "Linux Vantage"),
            ("Version", "1.0.0"),
            ("Python Version", platform_module.python_version()),
            ("PyQt6 Version", QT_VERSION_STR),
        ]
        for label, value in rows:
            row = QHBoxLayout()
            label_widget = QLabel(label)
            label_widget.setStyleSheet(f"color: {COLORS['text_secondary']};")
            value_widget = QLabel(value)
            value_widget.setStyleSheet("font-weight: 600;")
            row.addWidget(label_widget)
            row.addStretch()
            row.addWidget(value_widget)
            card.add_layout(row)

        link_label = QLabel('<a href="https://github.com/">GitHub Repository</a>')
        link_label.setOpenExternalLinks(True)
        link_label.setStyleSheet(f"color: {COLORS['accent_light']};")
        card.add_widget(link_label)

        return card

    # ------------------------------------------------------------------
    @staticmethod
    def _add_toggle_row(card: StatCard, label: str, initial: bool, on_toggle) -> QCheckBox:
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        row.addStretch()
        checkbox = QCheckBox()
        checkbox.setChecked(initial)
        checkbox.toggled.connect(on_toggle)
        row.addWidget(checkbox)
        card.add_layout(row)
        return checkbox
