"""
ui/pages/performance_page.py

Performance Mode cards, per-core CPU usage ring grid, fan RPM display,
and GPU controls (boost toggle, clock speed, VRAM ring, power draw).
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from assets.styles.theme import COLORS
from ui.widgets.arc_gauge import ArcGauge
from ui.widgets.circular_ring import CircularRing
from ui.widgets.stat_card import StatCard, StatRow

MODES = [
    ("quiet", "Quiet", "Optimized for battery life"),
    ("balanced", "Balanced", "Balanced performance and efficiency"),
    ("performance", "Performance", "Maximum performance for demanding tasks"),
    ("turbo", "Turbo", "Unrestricted performance and GPU boost"),
]


class ModeCard(QPushButton):
    """A large, checkable card-style button for one performance mode."""

    def __init__(self, key: str, name: str, description: str, parent=None):
        super().__init__(parent)
        self.mode_key = key
        self.setCheckable(True)
        self.setObjectName("modeCard")
        self.setMinimumHeight(110)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        name_label = QLabel(name)
        name_font = name_label.font()
        name_font.setPointSize(13)
        name_font.setBold(True)
        name_label.setFont(name_font)
        name_label.setStyleSheet(f"color: {COLORS['text_primary']}; background: transparent;")

        desc_label = QLabel(description)
        desc_label.setWordWrap(True)
        desc_label.setStyleSheet(f"color: {COLORS['text_secondary']}; background: transparent;")

        layout.addWidget(name_label)
        layout.addWidget(desc_label)
        layout.addStretch()

        self.setStyleSheet(f"""
            QPushButton#modeCard {{
                background-color: {COLORS['surface']};
                border: 1px solid {COLORS['border']};
                border-radius: 16px;
                text-align: left;
            }}
            QPushButton#modeCard:hover {{
                background-color: {COLORS['surface_hover']};
            }}
            QPushButton#modeCard:checked {{
                border: 2px solid {COLORS['accent']};
                background-color: {COLORS['surface_hover']};
            }}
        """)


class PerformancePage(QWidget):
    def __init__(self, settings, power_manager_module, gpu_monitor_module, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._power_manager = power_manager_module
        self._gpu_monitor = gpu_monitor_module
        self._core_rings: list[CircularRing] = []

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer_layout.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(20)

        title = QLabel("Performance")
        title_font = title.font()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)
        root.addWidget(title)

        root.addWidget(self._build_mode_section())
        root.addWidget(self._build_cores_section())

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(16)
        bottom_row.addWidget(self._build_fan_section(), stretch=1)
        bottom_row.addWidget(self._build_gpu_section(), stretch=1)
        root.addLayout(bottom_row)

        root.addStretch()

    # ------------------------------------------------------------------
    def _build_mode_section(self):
        card = StatCard(title="Performance Mode")
        grid = QGridLayout()
        grid.setSpacing(12)

        self.mode_card_group = QButtonGroup(self)
        self.mode_card_group.setExclusive(True)

        default_mode = self._settings.get("default_performance_mode", "balanced")

        for i, (key, name, desc) in enumerate(MODES):
            mode_card = ModeCard(key, name, desc)
            mode_card.clicked.connect(lambda checked, k=key: self._on_mode_selected(k))
            self.mode_card_group.addButton(mode_card, i)
            if key == default_mode:
                mode_card.setChecked(True)
            grid.addWidget(mode_card, 0, i)

        card.add_layout(grid)

        self.mode_status_label = QLabel("")
        self.mode_status_label.setVisible(False)
        status_font = self.mode_status_label.font()
        status_font.setPointSize(9)
        self.mode_status_label.setFont(status_font)
        card.add_widget(self.mode_status_label)

        return card

    def _on_mode_selected(self, mode_key: str):
        success, message = self._power_manager.set_mode(mode_key)
        if success:
            self._settings.set("default_performance_mode", mode_key)
            self._show_mode_status(message, error=False)
        else:
            # Switching failed (e.g. powerprofilesctl missing on this
            # machine) — revert the checked card back to the mode that's
            # actually still active rather than letting the UI claim a
            # mode change happened when it didn't.
            self.sync_mode_buttons()
            self._show_mode_status(message, error=True)

    def _show_mode_status(self, message: str, error: bool):
        color = COLORS["danger"] if error else COLORS["success"]
        self.mode_status_label.setStyleSheet(f"color: {color};")
        self.mode_status_label.setText(message)
        self.mode_status_label.setVisible(True)

    # ------------------------------------------------------------------
    def _build_cores_section(self):
        self.cores_card = StatCard(title="CPU Per-Core Usage")
        self.cores_grid = QGridLayout()
        self.cores_grid.setSpacing(12)
        self.cores_card.add_layout(self.cores_grid)
        # Populated lazily once we know the real core count, in update_ui().
        return self.cores_card

    def _ensure_core_rings(self, core_count: int):
        if len(self._core_rings) == core_count:
            return

        # Clear any existing rings (core count can't really change at
        # runtime, but this keeps the method idempotent/safe).
        for ring in self._core_rings:
            ring.setParent(None)
        self._core_rings.clear()

        columns = 8 if core_count > 8 else max(core_count, 1)
        for i in range(core_count):
            ring = CircularRing(label=f"Core {i}", color=COLORS["cpu_color"], size=90)
            row, col = divmod(i, columns)
            self.cores_grid.addWidget(ring, row, col)
            self._core_rings.append(ring)

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # Fan section: RPM display only. Fan control (Auto/Boost) was
    # removed — on this hardware the EC overrides platform_profile
    # almost immediately, so the toggle didn't reliably change anything.
    # core/fan_control.py is kept around in case a working control path
    # is found later, but the UI no longer calls into it.
    def _build_fan_section(self):
        card = StatCard(title="Fan Control")

        # RPM gauge (display-only — no control buttons)
        gauge_row = QHBoxLayout()
        gauge_row.addStretch()
        self.fan_rpm_gauge = ArcGauge(
            label="Fan RPM", unit=" RPM", max_value=6000,
            thermal_coloring=False, fixed_color=COLORS["cpu_color"], size=140,
        )
        gauge_row.addWidget(self.fan_rpm_gauge)
        gauge_row.addStretch()
        card.add_layout(gauge_row)

        return card

    # ------------------------------------------------------------------
    def _build_gpu_section(self):
        card = StatCard(title="GPU Controls")

        boost_row = QHBoxLayout()
        boost_label = QLabel("GPU Boost")
        self.gpu_boost_checkbox = QCheckBox()
        self.gpu_boost_checkbox.setChecked(self._settings.get("gpu_boost", False))
        self.gpu_boost_checkbox.toggled.connect(self._on_gpu_boost_toggled)
        boost_row.addWidget(boost_label)
        boost_row.addStretch()
        boost_row.addWidget(self.gpu_boost_checkbox)
        card.add_layout(boost_row)

        self.gpu_clock_row = StatRow("Clock Speed", "N/A")
        self.gpu_power_row = StatRow("Power Draw", "N/A")
        card.add_widget(self.gpu_clock_row)
        card.add_widget(self.gpu_power_row)

        ring_row = QHBoxLayout()
        ring_row.addStretch()
        self.gpu_vram_ring_detail = CircularRing(label="VRAM Usage", color=COLORS["gpu_color"], size=140)
        ring_row.addWidget(self.gpu_vram_ring_detail)
        ring_row.addStretch()
        card.add_layout(ring_row)

        return card

    def _on_gpu_boost_toggled(self, checked: bool):
        self._settings.set("gpu_boost", checked)
        self._gpu_monitor.set_gpu_boost(checked)

    # ------------------------------------------------------------------
    def update_ui(self, data: dict):
        cpu = data.get("cpu", {})
        gpu = data.get("gpu", {})
        fan = data.get("fan", {})

        per_core = cpu.get("per_core", [])
        self._ensure_core_rings(len(per_core))
        for ring, value in zip(self._core_rings, per_core):
            ring.set_value(value)

        fans = fan.get("fans", [])
        fan_rpm = fans[0]["rpm"] if fans else None
        self.fan_rpm_gauge.set_value(fan_rpm)
        if fan_rpm is None:
            from core.fan_monitor import get_fan_unavailable_reason
            reason = get_fan_unavailable_reason()
            self.fan_rpm_gauge.set_na_tooltip(reason or "Fan sensor not available")

        clock = gpu.get("clock", {})
        if clock.get("graphics") is not None:
            self.gpu_clock_row.set_value(f"{clock['graphics']} MHz")
        else:
            self.gpu_clock_row.set_value("N/A")

        power = gpu.get("power_draw")
        self.gpu_power_row.set_value(f"{power} W" if power is not None else "N/A")

        vram = gpu.get("vram", {})
        self.gpu_vram_ring_detail.set_value(vram.get("percent") or 0)

    def sync_mode_buttons(self):
        current_mode = self._settings.get("default_performance_mode", "balanced")
        for btn in self.mode_card_group.buttons():
            btn.setChecked(btn.mode_key == current_mode)
