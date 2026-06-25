"""
ui/pages/hardware_page.py

Full hardware info: CPU card (model/cores/clock/cache), GPU card (model/
VRAM/driver/CUDA), RAM card (total/used/swap/speed), Storage cards (one
per disk, with usage bar + SMART health + temp + power-on hours), System
Info card (OS/kernel/hostname/uptime/BIOS), and the Startup Apps Manager.

SMART health scans run in a QThread (SmartScanWorker) since smartctl can
take noticeably longer than the other reads — per the build prompt's
"anything that takes > 100ms must run in a QThread" rule. Storage cards
render immediately with disk-usage info and show "Scanning..." for the
SMART fields until the worker thread's signal arrives.
"""

import platform
import socket
from datetime import timedelta

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from assets.styles.theme import COLORS
from core import cpu_monitor, disk_monitor, gpu_monitor, ram_monitor, startup_manager
from ui.widgets.stat_card import StatCard, StatRow


class SmartScanWorker(QThread):
    """Runs smartctl against every physical disk off the main thread,
    since each invocation can take several seconds on slow/spun-down
    drives. Emits one dict per call: {device: {...}}."""

    result_ready = pyqtSignal(str, dict)
    finished_scan = pyqtSignal()

    def run(self):
        for device in disk_monitor.list_physical_devices():
            health = disk_monitor.get_smart_health(device)
            self.result_ready.emit(device, health)
        self.finished_scan.emit()


class HardwarePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._storage_cards: dict[str, dict] = {}  # device -> {smart_row, temp_row, hours_row}
        self._smart_worker: SmartScanWorker | None = None

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer_layout.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)

        self._root = QVBoxLayout(content)
        self._root.setContentsMargins(24, 24, 24, 24)
        self._root.setSpacing(16)

        title = QLabel("Hardware Info")
        title_font = title.font()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)
        self._root.addWidget(title)

        top_row = QHBoxLayout()
        top_row.setSpacing(16)
        top_row.addWidget(self._build_cpu_card(), stretch=1)
        top_row.addWidget(self._build_gpu_card(), stretch=1)
        top_row.addWidget(self._build_ram_card(), stretch=1)
        self._root.addLayout(top_row)

        self._storage_section = QVBoxLayout()
        self._storage_section.setSpacing(16)
        self._root.addLayout(self._storage_section)
        self._build_storage_cards()

        self._root.addWidget(self._build_system_info_card())
        self._root.addWidget(self._build_startup_apps_card())

        self._root.addStretch()

        self._populate_static_hardware_info()
        self._start_smart_scan()

    # ------------------------------------------------------------------
    def _build_cpu_card(self):
        card = StatCard(title="CPU")
        self.cpu_model_row = StatRow("Model", "—")
        self.cpu_arch_row = StatRow("Architecture", "—")
        self.cpu_cores_row = StatRow("Cores / Threads", "—")
        self.cpu_clock_row = StatRow("Clock Speed", "—")
        self.cpu_cache_row = StatRow("L1 / L2 / L3", "—")
        for row in (
            self.cpu_model_row, self.cpu_arch_row, self.cpu_cores_row,
            self.cpu_clock_row, self.cpu_cache_row,
        ):
            card.add_widget(row)
        return card

    def _build_gpu_card(self):
        card = StatCard(title="GPU")
        self.gpu_model_row = StatRow("Model", "—")
        self.gpu_vram_row = StatRow("VRAM", "—")
        self.gpu_driver_row = StatRow("Driver Version", "—")
        self.gpu_cuda_row = StatRow("CUDA Version", "—")
        for row in (self.gpu_model_row, self.gpu_vram_row, self.gpu_driver_row, self.gpu_cuda_row):
            card.add_widget(row)
        return card

    def _build_ram_card(self):
        card = StatCard(title="RAM")
        self.ram_total_row = StatRow("Total", "—")
        self.ram_used_row = StatRow("Used", "—")
        self.ram_available_row = StatRow("Available", "—")
        self.ram_swap_row = StatRow("Swap (Total / Used)", "—")
        self.ram_speed_row = StatRow("Speed", "—")
        for row in (
            self.ram_total_row, self.ram_used_row, self.ram_available_row,
            self.ram_swap_row, self.ram_speed_row,
        ):
            card.add_widget(row)
        return card

    # ------------------------------------------------------------------
    def _build_storage_cards(self):
        partitions = disk_monitor.get_partitions()
        for part in partitions:
            card = StatCard(title=f"Storage — {part['device']}")

            mount_row = StatRow("Mount Point", part["mountpoint"])
            card.add_widget(mount_row)

            usage_label = QLabel(
                f"{part['used']:.1f} GB used of {part['total']:.1f} GB "
                f"({part['percent']:.0f}%)"
            )
            usage_label.setStyleSheet(f"color: {COLORS['text_secondary']};")
            card.add_widget(usage_label)

            usage_bar = QProgressBar()
            usage_bar.setRange(0, 100)
            usage_bar.setValue(int(part["percent"]))
            usage_bar.setTextVisible(False)
            card.add_widget(usage_bar)

            smart_row = StatRow("S.M.A.R.T. Health", "Scanning...")
            temp_row = StatRow("Temperature", "Scanning...")
            hours_row = StatRow("Power-On Hours", "Scanning...")
            card.add_widget(smart_row)
            card.add_widget(temp_row)
            card.add_widget(hours_row)

            self._storage_section.addWidget(card)

            # Map by the partition's underlying physical device best-effort:
            # smartctl wants e.g. /dev/sda not /dev/sda1, so we strip any
            # trailing partition-number digits for matching against the
            # SmartScanWorker's device list.
            base_device = part["device"].rstrip("0123456789")
            # NVMe devices look like /dev/nvme0n1p1 -> base /dev/nvme0n1
            if "nvme" in base_device and "p" not in part["device"]:
                base_device = part["device"]
            elif "nvme" in part["device"]:
                base_device = part["device"].split("p")[0]

            self._storage_cards[base_device] = {
                "smart_row": smart_row,
                "temp_row": temp_row,
                "hours_row": hours_row,
            }

    def _start_smart_scan(self):
        self._smart_worker = SmartScanWorker()
        self._smart_worker.result_ready.connect(self._on_smart_result)
        self._smart_worker.finished_scan.connect(self._on_smart_scan_finished)
        self._smart_worker.start()

    def _on_smart_result(self, device: str, health: dict):
        mapping = self._storage_cards.get(device)
        if mapping is None:
            return

        health_status = health.get("health", "Unknown")
        color = {
            "Good": COLORS["success"],
            "Warning": COLORS["warning"],
            "Failed": COLORS["danger"],
        }.get(health_status, COLORS["text_secondary"])
        mapping["smart_row"].set_value(health_status, color)

        temp = health.get("temperature")
        mapping["temp_row"].set_value(f"{temp}°C" if temp is not None else "N/A")

        hours = health.get("power_on_hours")
        mapping["hours_row"].set_value(f"{hours:,} hrs" if hours is not None else "N/A")

    def _on_smart_scan_finished(self):
        # Any storage card whose device never matched a smartctl result
        # (e.g. no smartmontools installed) should fall back to "N/A"
        # instead of being left on "Scanning..." forever.
        for mapping in self._storage_cards.values():
            if mapping["smart_row"].value_widget.text() == "Scanning...":
                mapping["smart_row"].set_value("N/A")
                mapping["temp_row"].set_value("N/A")
                mapping["hours_row"].set_value("N/A")

    # ------------------------------------------------------------------
    def _build_system_info_card(self):
        card = StatCard(title="System Info")
        self.os_row = StatRow("OS", "—")
        self.kernel_row = StatRow("Kernel Version", "—")
        self.hostname_row = StatRow("Hostname", "—")
        self.uptime_row = StatRow("Uptime", "—")
        self.bios_row = StatRow("BIOS Version", "—")
        for row in (
            self.os_row, self.kernel_row, self.hostname_row,
            self.uptime_row, self.bios_row,
        ):
            card.add_widget(row)
        return card

    def _build_startup_apps_card(self):
        card = StatCard(title="Startup Apps Manager")
        self._startup_list_layout = QVBoxLayout()
        card.add_layout(self._startup_list_layout)
        self._refresh_startup_apps()
        return card

    def _refresh_startup_apps(self):
        while self._startup_list_layout.count():
            item = self._startup_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        items = startup_manager.list_startup_items()
        if not items:
            empty_label = QLabel("No startup apps found.")
            empty_label.setStyleSheet(f"color: {COLORS['text_secondary']};")
            self._startup_list_layout.addWidget(empty_label)
            return

        for item in items:
            row_widget = QWidget()
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 4, 0, 4)

            name_label = QLabel(item["name"])
            desc_label = QLabel(item.get("description", ""))
            desc_label.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 9pt;")

            text_col = QVBoxLayout()
            text_col.addWidget(name_label)
            if item.get("description"):
                text_col.addWidget(desc_label)

            toggle_btn = QPushButton("Enabled" if item["enabled"] else "Disabled")
            toggle_btn.setCheckable(True)
            toggle_btn.setChecked(item["enabled"])
            toggle_btn.setObjectName("modeToggle")
            toggle_btn.clicked.connect(
                lambda checked, t=item["type"], i=item["id"], b=toggle_btn: self._on_startup_toggle(t, i, b, checked)
            )

            row_layout.addLayout(text_col)
            row_layout.addStretch()
            row_layout.addWidget(toggle_btn)

            self._startup_list_layout.addWidget(row_widget)

    def _on_startup_toggle(self, item_type: str, item_id: str, button: QPushButton, enabled: bool):
        success, _message = startup_manager.set_item_enabled(item_type, item_id, enabled)
        if success:
            button.setText("Enabled" if enabled else "Disabled")
        else:
            # Revert the visual toggle if the underlying systemctl/file
            # write failed (e.g. permissions), so the UI never shows a
            # state that didn't actually take effect.
            button.setChecked(not enabled)

    # ------------------------------------------------------------------
    # Static info — gathered once at page construction since none of
    # this changes during a session (model names, cache sizes, etc).
    # ------------------------------------------------------------------
    def _populate_static_hardware_info(self):
        self.cpu_model_row.set_value(cpu_monitor.get_cpu_model())
        self.cpu_arch_row.set_value(cpu_monitor.get_architecture())
        cores = cpu_monitor.get_core_count()
        self.cpu_cores_row.set_value(f"{cores['physical']} / {cores['logical']}")
        freq = cpu_monitor.get_cpu_frequency()
        if freq.get("current"):
            self.cpu_clock_row.set_value(f"{freq['current']:.0f} MHz")
        else:
            self.cpu_clock_row.set_value("N/A")
        cache = cpu_monitor.get_cache_sizes()
        self.cpu_cache_row.set_value(f"{cache['L1']} / {cache['L2']} / {cache['L3']}")

        if gpu_monitor.is_gpu_available():
            self.gpu_model_row.set_value(gpu_monitor.get_gpu_name())
            vram = gpu_monitor.get_vram_usage()
            if vram.get("total"):
                self.gpu_vram_row.set_value(f"{vram['used']:.0f} / {vram['total']:.0f} MB")
            else:
                self.gpu_vram_row.set_value("N/A")
            self.gpu_driver_row.set_value(gpu_monitor.get_driver_version() or "N/A")
            self.gpu_cuda_row.set_value(gpu_monitor.get_cuda_version() or "N/A")
        else:
            self.gpu_model_row.set_value("No NVIDIA GPU detected")
            self.gpu_vram_row.set_value("N/A")
            self.gpu_driver_row.set_value("N/A")
            self.gpu_cuda_row.set_value("N/A")

        ram = ram_monitor.get_ram_usage()
        self.ram_total_row.set_value(f"{ram['total']:.1f} GB")
        swap = ram_monitor.get_swap_usage()
        self.ram_swap_row.set_value(f"{swap['total']:.1f} GB / {swap['used']:.1f} GB")
        self.ram_speed_row.set_value(ram_monitor.get_ram_speed())

        self.os_row.set_value(self._get_os_name())
        self.kernel_row.set_value(platform.release())
        self.hostname_row.set_value(socket.gethostname())
        self.bios_row.set_value(self._get_bios_version())

    def _get_os_name(self) -> str:
        try:
            with open("/etc/os-release") as f:
                for line in f:
                    if line.startswith("PRETTY_NAME="):
                        return line.split("=", 1)[1].strip().strip('"')
        except OSError:
            pass
        return platform.system()

    def _get_bios_version(self) -> str:
        try:
            with open("/sys/class/dmi/id/bios_version") as f:
                return f.read().strip()
        except OSError:
            return "N/A"

    # ------------------------------------------------------------------
    # Dynamic refresh — called every tick by MainWindow while visible.
    # ------------------------------------------------------------------
    def update_ui(self, data: dict):
        ram = data.get("ram", {}).get("ram", {})
        if ram:
            self.ram_used_row.set_value(f"{ram.get('used', 0):.1f} GB")
            self.ram_available_row.set_value(f"{ram.get('available', 0):.1f} GB")

        gpu = data.get("gpu", {})
        if gpu.get("available"):
            vram = gpu.get("vram", {})
            if vram.get("total"):
                self.gpu_vram_row.set_value(f"{vram['used']:.0f} / {vram['total']:.0f} MB")

        uptime_seconds = data.get("uptime_seconds")
        if uptime_seconds is not None:
            self.uptime_row.set_value(self._format_uptime(uptime_seconds))

    @staticmethod
    def _format_uptime(seconds: float) -> str:
        delta = timedelta(seconds=seconds)
        days, remainder = divmod(delta.total_seconds(), 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes, _ = divmod(remainder, 60)
        return f"{int(days)}d {int(hours)}h {int(minutes)}m"
