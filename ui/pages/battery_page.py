"""
ui/pages/battery_page.py

Battery Health card (big ring + cycle count/status), Charge Settings
(charging limit slider, conservation mode toggle, rapid charge toggle),
and Live Stats (charge rate, time remaining, voltage, temperature).

Charge limit / conservation mode / rapid charge are saved to Settings
but, per the build prompt's hardware notes, actually enforcing them
requires vendor-specific ACPI calls that vary by laptop model — this
page stores user intent and reflects it in the UI; wiring it to real
hardware control is a follow-up hardware-integration task per device.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from assets.styles.theme import COLORS
from core import battery_monitor
from ui.widgets.circular_ring import CircularRing
from ui.widgets.stat_card import StatCard, StatRow


class BatteryPage(QWidget):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self._settings = settings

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

        title = QLabel("Battery")
        title_font = title.font()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)
        root.addWidget(title)

        root.addWidget(self._build_health_card())

        middle_row = QHBoxLayout()
        middle_row.setSpacing(16)
        middle_row.addWidget(self._build_charge_settings_card(), stretch=1)
        middle_row.addWidget(self._build_live_stats_card(), stretch=1)
        root.addLayout(middle_row)

        root.addStretch()

    # ------------------------------------------------------------------
    def _build_health_card(self):
        card = StatCard(title="Battery Health")
        row = QHBoxLayout()

        self.health_ring = CircularRing(label="Health", color=COLORS["success"], size=150)
        row.addWidget(self.health_ring)

        info_col = QVBoxLayout()
        self.cycle_count_row = StatRow("Cycle Count", "—")
        self.manufacture_date_row = StatRow("Manufacture Date", "N/A")
        self.status_row = StatRow("Status", "—")
        info_col.addWidget(self.cycle_count_row)
        info_col.addWidget(self.manufacture_date_row)
        info_col.addWidget(self.status_row)
        info_col.addStretch()

        row.addLayout(info_col, stretch=1)
        card.add_layout(row)
        return card

    # ------------------------------------------------------------------
    def _build_charge_settings_card(self):
        card = StatCard(title="Charge Settings")

        limit_enabled = self._settings.get("charge_limit_enabled", False)
        limit_percent = self._settings.get("charge_limit_percent", 80)

        limit_toggle_row = QHBoxLayout()
        limit_toggle_row.addWidget(QLabel("Charging Limit"))
        limit_toggle_row.addStretch()
        self.charge_limit_checkbox = QCheckBox()
        self.charge_limit_checkbox.setChecked(limit_enabled)
        self.charge_limit_checkbox.toggled.connect(self._on_charge_limit_toggled)
        limit_toggle_row.addWidget(self.charge_limit_checkbox)
        card.add_layout(limit_toggle_row)

        self.charge_limit_slider = QSlider(Qt.Orientation.Horizontal)
        self.charge_limit_slider.setRange(60, 100)
        self.charge_limit_slider.setValue(limit_percent)
        self.charge_limit_slider.setEnabled(limit_enabled)
        self.charge_limit_slider.valueChanged.connect(self._on_charge_limit_slider_changed)
        card.add_widget(self.charge_limit_slider)

        self.charge_limit_label = QLabel(f"Battery will stop charging at {limit_percent}%")
        self.charge_limit_label.setStyleSheet(f"color: {COLORS['text_secondary']};")
        card.add_widget(self.charge_limit_label)

        conservation_row = QHBoxLayout()
        conservation_label = QLabel("Conservation Mode")
        self.conservation_checkbox = QCheckBox()
        self.conservation_checkbox.setChecked(self._settings.get("conservation_mode", False))
        self.conservation_checkbox.toggled.connect(self._on_conservation_toggled)
        conservation_row.addWidget(conservation_label)
        conservation_row.addStretch()
        conservation_row.addWidget(self.conservation_checkbox)
        card.add_layout(conservation_row)

        conservation_desc = QLabel("Limits charge to 60% for maximum longevity")
        conservation_desc.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 9pt;")
        conservation_desc.setWordWrap(True)
        card.add_widget(conservation_desc)

        rapid_row = QHBoxLayout()
        rapid_label = QLabel("Rapid Charge")
        self.rapid_charge_checkbox = QCheckBox()
        self.rapid_charge_checkbox.setChecked(self._settings.get("rapid_charge", False))
        self.rapid_charge_checkbox.toggled.connect(
            lambda checked: self._settings.set("rapid_charge", checked)
        )
        rapid_row.addWidget(rapid_label)
        rapid_row.addStretch()
        rapid_row.addWidget(self.rapid_charge_checkbox)
        card.add_layout(rapid_row)

        return card

    def _on_charge_limit_toggled(self, checked: bool):
        self._settings.set("charge_limit_enabled", checked)
        self.charge_limit_slider.setEnabled(checked)

    def _on_charge_limit_slider_changed(self, value: int):
        self._settings.set("charge_limit_percent", value)
        self.charge_limit_label.setText(f"Battery will stop charging at {value}%")

    def _on_conservation_toggled(self, checked: bool):
        self._settings.set("conservation_mode", checked)
        if checked:
            # Conservation mode and a custom charge limit are mutually
            # exclusive strategies — enabling one disables the other's
            # slider so the two don't silently fight over the real
            # hardware limit.
            self.charge_limit_checkbox.setChecked(False)

    # ------------------------------------------------------------------
    def _build_live_stats_card(self):
        card = StatCard(title="Live Stats")
        self.charge_rate_row = StatRow("Charge Rate", "—")
        self.time_remaining_row = StatRow("Time Remaining", "—")
        self.voltage_row = StatRow("Voltage", "—")
        self.temperature_row = StatRow("Temperature", "—")
        for row in (
            self.charge_rate_row,
            self.time_remaining_row,
            self.voltage_row,
            self.temperature_row,
        ):
            card.add_widget(row)
        return card

    # ------------------------------------------------------------------
    def update_ui(self, data: dict):
        battery = data.get("battery", {})

        if not battery.get("present"):
            self.health_ring.set_label("No Battery")
            self.health_ring.set_value(0)
            self.cycle_count_row.set_value("N/A")
            self.status_row.set_value("No battery detected")
            self.charge_rate_row.set_value("N/A")
            self.time_remaining_row.set_value("N/A")
            self.voltage_row.set_value("N/A")
            self.temperature_row.set_value("N/A")
            return

        health = battery.get("health_percent")
        if health is not None:
            health_color = (
                COLORS["success"] if health > 80 else
                COLORS["warning"] if health > 50 else COLORS["danger"]
            )
            self.health_ring.set_color(health_color)
            self.health_ring.set_value(health)
        else:
            self.health_ring.set_value(0)
            self.health_ring.set_label("Health N/A")

        self.cycle_count_row.set_value(
            str(battery.get("cycle_count")) if battery.get("cycle_count") is not None else "N/A"
        )
        self.status_row.set_value(battery.get("status", "Unknown"))

        rate = battery.get("charge_rate_watts")
        rate_color = COLORS["success"] if (rate or 0) >= 0 else COLORS["warning"]
        self.charge_rate_row.set_value(
            f"{rate:+.1f} W" if rate is not None else "N/A", rate_color
        )

        self.time_remaining_row.set_value(
            battery_monitor.format_time_remaining(battery.get("time_remaining_minutes"))
        )

        voltage = battery.get("voltage")
        self.voltage_row.set_value(f"{voltage} V" if voltage is not None else "N/A")

        # Battery temperature isn't always exposed by the kernel driver;
        # this app currently relies on get_battery_detail()'s fields only,
        # which doesn't include temp — show N/A rather than fabricating it.
        self.temperature_row.set_value("N/A")
