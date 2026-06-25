"""
ui/pages/dashboard_page.py

Home page: the five usage rings (CPU/GPU/RAM/Disk/Battery), temp/fan
gauges + GPU VRAM ring, the Network + Battery detail cards, the top-5
process table, and the two 60-second history graphs — plus the Quick
Action Bar (Quiet/Balanced/Performance/Turbo) in the top-right.

Fan speed is shown read-only via the gauge; there is no fan control
here (see ui/pages/performance_page.py note on why fan control was
removed).

Every page in this app follows the same contract: a constructor that
builds the static layout (no data yet), and an update_ui(data) method
that MainWindow's refresh timer calls with a fresh data bundle each tick.
Only the currently-visible page receives update_ui() calls — see
MainWindow.refresh_all_data() for that dispatch logic.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from assets.styles.theme import COLORS
from core import battery_monitor
from ui.widgets.arc_gauge import ArcGauge
from ui.widgets.circular_ring import CircularRing
from ui.widgets.mini_graph import MiniGraph
from ui.widgets.process_table import ProcessTable
from ui.widgets.stat_card import StatCard, StatRow

MODES = ["Quiet", "Balanced", "Performance", "Turbo"]


class DashboardPage(QWidget):
    def __init__(self, settings, power_manager_module, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._power_manager = power_manager_module

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer_layout.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        root.addLayout(self._build_header_section())
        root.addLayout(self._build_rings_row())
        root.addLayout(self._build_middle_section())
        root.addWidget(self._build_process_card())
        root.addLayout(self._build_history_graphs_row())
        root.addStretch()

    # ------------------------------------------------------------------
    # Header: page title + quick action bar + mode-switch status line
    # ------------------------------------------------------------------
    def _build_header_section(self):
        section = QVBoxLayout()
        section.setSpacing(4)
        section.addLayout(self._build_header_row())

        self.mode_status_label = QLabel("")
        self.mode_status_label.setVisible(False)
        status_font = self.mode_status_label.font()
        status_font.setPointSize(9)
        self.mode_status_label.setFont(status_font)
        section.addWidget(self.mode_status_label, alignment=Qt.AlignmentFlag.AlignRight)

        return section

    def _build_header_row(self):
        row = QHBoxLayout()

        title = QLabel("Dashboard")
        title_font = title.font()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)
        row.addWidget(title)

        row.addStretch()

        self.mode_buttons = QButtonGroup(self)
        self.mode_buttons.setExclusive(True)
        for i, mode in enumerate(MODES):
            btn = QPushButton(mode)
            btn.setObjectName("modeToggle")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, m=mode: self._on_mode_clicked(m))
            self.mode_buttons.addButton(btn, i)
            row.addWidget(btn)

        default_mode = self._settings.get("default_performance_mode", "balanced")
        for btn in self.mode_buttons.buttons():
            if btn.text().lower() == default_mode:
                btn.setChecked(True)

        return row

    def _on_mode_clicked(self, mode: str):
        success, message = self._power_manager.set_mode(mode.lower())
        if success:
            self._settings.set("default_performance_mode", mode.lower())
            self._show_mode_status(message, error=False)
        else:
            # Revert the visual selection back to whatever mode is
            # actually still active, so the toggle bar never claims a
            # mode switch succeeded when the underlying system call
            # failed (e.g. powerprofilesctl missing on this machine).
            self.sync_mode_buttons()
            self._show_mode_status(message, error=True)

    def _show_mode_status(self, message: str, error: bool):
        color = COLORS["danger"] if error else COLORS["success"]
        self.mode_status_label.setStyleSheet(f"color: {color};")
        self.mode_status_label.setText(message)
        self.mode_status_label.setVisible(True)

    # ------------------------------------------------------------------
    # Rings row: CPU / GPU / RAM / Disk / Battery
    # ------------------------------------------------------------------
    def _build_rings_row(self):
        row = QHBoxLayout()
        row.setSpacing(12)

        self.cpu_ring = CircularRing(label="CPU Usage", color=COLORS["cpu_color"], size=150)
        self.gpu_ring = CircularRing(label="GPU Usage", color=COLORS["gpu_color"], size=150)
        self.ram_ring = CircularRing(label="RAM Usage", color=COLORS["ram_color"], size=150)
        self.disk_ring = CircularRing(label="Disk Usage", color=COLORS["disk_color"], size=150)
        self.battery_ring = CircularRing(label="Battery", color=COLORS["accent"], size=150)

        for ring in (self.cpu_ring, self.gpu_ring, self.ram_ring, self.disk_ring, self.battery_ring):
            wrapper = self._wrap_in_card(ring)
            row.addWidget(wrapper)

        return row

    def _build_fan_card(self):
        card = StatCard()

        # Gauge centered (display-only — no control buttons)
        gauge_wrapper = QHBoxLayout()
        gauge_wrapper.addStretch()
        self.fan_gauge = ArcGauge(
            label="Fan Speed", unit=" RPM", max_value=6000,
            thermal_coloring=False, fixed_color=COLORS["cpu_color"],
        )
        gauge_wrapper.addWidget(self.fan_gauge)
        gauge_wrapper.addStretch()
        card.add_layout(gauge_wrapper)

        return card

    def _wrap_in_card(self, widget):
        card = StatCard()
        card.content_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card.add_widget(widget)
        return card

    # ------------------------------------------------------------------
    # Middle section: left (gauges) + right (network/battery cards)
    # ------------------------------------------------------------------
    def _build_middle_section(self):
        row = QHBoxLayout()
        row.setSpacing(12)

        # ---- Left column: temp gauges + fan gauge + VRAM ring ----
        left_col = QGridLayout()
        left_col.setSpacing(12)

        self.cpu_temp_gauge = ArcGauge(label="CPU Temp", unit="°C", max_value=100)
        self.gpu_temp_gauge = ArcGauge(label="GPU Temp", unit="°C", max_value=100)
        self.fan_gauge = ArcGauge(
            label="Fan Speed", unit=" RPM", max_value=6000,
            thermal_coloring=False, fixed_color=COLORS["cpu_color"],
        )
        self.vram_ring = CircularRing(label="GPU VRAM", color=COLORS["gpu_color"], size=150)

        left_col.addWidget(self._wrap_in_card(self.cpu_temp_gauge), 0, 0)
        left_col.addWidget(self._wrap_in_card(self.gpu_temp_gauge), 0, 1)
        left_col.addWidget(self._build_fan_card(), 1, 0)
        left_col.addWidget(self._wrap_in_card(self.vram_ring), 1, 1)

        left_widget = QWidget()
        left_widget.setLayout(left_col)
        row.addWidget(left_widget, stretch=1)

        # ---- Right column: network card + battery detail card ----
        right_col = QVBoxLayout()
        right_col.setSpacing(12)

        self.network_card = StatCard(title="Network")
        self.network_upload_row = StatRow("↑ Upload", "0.0 MB/s", COLORS["success"])
        self.network_download_row = StatRow("↓ Download", "0.0 MB/s", COLORS["cpu_color"])
        self.network_interface_row = StatRow("Interface", "—")
        self.network_card.add_widget(self.network_upload_row)
        self.network_card.add_widget(self.network_download_row)
        self.network_card.add_widget(self.network_interface_row)
        right_col.addWidget(self.network_card)

        self.battery_card = StatCard(title="Battery Detail")
        self.battery_health_row = StatRow("Health", "—")
        self.battery_cycles_row = StatRow("Cycles", "—")
        self.battery_rate_row = StatRow("Rate", "—")
        self.battery_time_row = StatRow("Time Remaining", "—")
        self.battery_card.add_widget(self.battery_health_row)
        self.battery_card.add_widget(self.battery_cycles_row)
        self.battery_card.add_widget(self.battery_rate_row)
        self.battery_card.add_widget(self.battery_time_row)
        right_col.addWidget(self.battery_card)

        right_widget = QWidget()
        right_widget.setLayout(right_col)
        row.addWidget(right_widget, stretch=1)

        return row

    # ------------------------------------------------------------------
    # Bottom: top-5 processes
    # ------------------------------------------------------------------
    def _build_process_card(self):
        self.process_card = StatCard(title="Top 5 Processes")
        self.process_table = ProcessTable()
        self.process_card.add_widget(self.process_table)
        return self.process_card

    # ------------------------------------------------------------------
    # Bottom: history graphs
    # ------------------------------------------------------------------
    def _build_history_graphs_row(self):
        row = QHBoxLayout()
        row.setSpacing(12)

        self.cpu_history_card = StatCard(title="CPU History (60s)")
        self.cpu_history_graph = MiniGraph(color=COLORS["cpu_color"])
        self.cpu_history_card.add_widget(self.cpu_history_graph)
        row.addWidget(self.cpu_history_card)

        self.gpu_history_card = StatCard(title="GPU History (60s)")
        self.gpu_history_graph = MiniGraph(color=COLORS["gpu_color"])
        self.gpu_history_card.add_widget(self.gpu_history_graph)
        row.addWidget(self.gpu_history_card)

        return row

    # ------------------------------------------------------------------
    # Data refresh
    # ------------------------------------------------------------------
    def update_ui(self, data: dict):
        """data is the bundle built by MainWindow.refresh_all_data():
        {cpu: {...}, gpu: {...}, ram: {...}, disk: {...}, battery: {...},
         network: {...}, fan: {...}, processes: [...]}
        """
        cpu = data.get("cpu", {})
        gpu = data.get("gpu", {})
        ram = data.get("ram", {})
        disk = data.get("disk", {})
        battery = data.get("battery", {})
        network = data.get("network", {})
        fan = data.get("fan", {})
        processes = data.get("processes", [])

        # Rings
        self.cpu_ring.set_value(cpu.get("percent", 0))
        if gpu.get("available"):
            self.gpu_ring.set_value(gpu.get("usage") or 0)
        else:
            self.gpu_ring.set_label("No GPU")
            self.gpu_ring.set_value(0)
        self.ram_ring.set_value(ram.get("ram", {}).get("percent", 0))

        disk_partitions = disk.get("partitions", [])
        disk_percent = disk_partitions[0]["percent"] if disk_partitions else 0
        self.disk_ring.set_value(disk_percent)

        if battery.get("present"):
            self.battery_ring.set_value(battery.get("percent") or 0)
        else:
            self.battery_ring.set_label("No Battery")
            self.battery_ring.set_value(0)

        # Gauges
        self.cpu_temp_gauge.set_value(cpu.get("temperature"))
        self.gpu_temp_gauge.set_value(gpu.get("temperature"))
        fan_rpm = fan.get("fans", [{}])[0].get("rpm") if fan.get("fans") else None
        self.fan_gauge.set_value(fan_rpm)
        if fan_rpm is None:
            from core.fan_monitor import get_fan_unavailable_reason
            reason = get_fan_unavailable_reason()
            self.fan_gauge.set_na_tooltip(reason or "Fan sensor not available")

        vram = gpu.get("vram", {})
        self.vram_ring.set_value(vram.get("percent") or 0)

        # Network card
        speed = network.get("speed", {})
        self.network_upload_row.set_value(f"{speed.get('upload_mbps', 0.0):.1f} MB/s")
        self.network_download_row.set_value(f"{speed.get('download_mbps', 0.0):.1f} MB/s")
        iface_info = network.get("interface_info", {})
        iface_text = f"{iface_info.get('interface', '—')} | {iface_info.get('ipv4', '—')}"
        self.network_interface_row.set_value(iface_text)

        # Battery detail card
        if battery.get("present"):
            health = battery.get("health_percent")
            health_color = COLORS["success"] if (health or 0) > 80 else (
                COLORS["warning"] if (health or 0) > 50 else COLORS["danger"]
            )
            self.battery_health_row.set_value(
                f"{health:.0f}%" if health is not None else "N/A", health_color
            )
            self.battery_cycles_row.set_value(str(battery.get("cycle_count") or "N/A"))
            rate = battery.get("charge_rate_watts")
            self.battery_rate_row.set_value(f"{rate:+.1f}W" if rate is not None else "N/A")
            self.battery_time_row.set_value(
                battery_monitor.format_time_remaining(battery.get("time_remaining_minutes"))
            )
        else:
            self.battery_health_row.set_value("No battery")
            self.battery_cycles_row.set_value("—")
            self.battery_rate_row.set_value("—")
            self.battery_time_row.set_value("—")

        # Process table
        self.process_table.update_data(processes[:5])

        # History graphs
        self.cpu_history_graph.add_value(cpu.get("percent", 0))
        self.gpu_history_graph.add_value(gpu.get("usage") or 0)

    def sync_mode_buttons(self):
        """Re-check the correct mode button if the mode was changed from
        another page (e.g. the Performance page's mode cards)."""
        current_mode = self._settings.get("default_performance_mode", "balanced")
        for btn in self.mode_buttons.buttons():
            btn.setChecked(btn.text().lower() == current_mode)
