"""
ui/pages/network_page.py

Live Speed card (upload/download + 60s history graph), Interface Info
card (interface/IPv4/IPv6/MAC/connection type/WiFi signal), and Data
Usage card (total sent/received since boot).
"""

from PyQt6.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from assets.styles.theme import COLORS
from ui.widgets.mini_graph import MiniGraph
from ui.widgets.stat_card import StatCard, StatRow


class NetworkPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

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

        title = QLabel("Network")
        title_font = title.font()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)
        root.addWidget(title)

        root.addWidget(self._build_speed_card())

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(16)
        bottom_row.addWidget(self._build_interface_card(), stretch=1)
        bottom_row.addWidget(self._build_data_usage_card(), stretch=1)
        root.addLayout(bottom_row)

        root.addStretch()

    # ------------------------------------------------------------------
    def _build_speed_card(self):
        card = StatCard(title="Live Speed")

        rows = QHBoxLayout()
        self.upload_row = StatRow("↑ Upload", "0.0 MB/s", COLORS["success"])
        self.download_row = StatRow("↓ Download", "0.0 MB/s", COLORS["cpu_color"])
        rows_col = QVBoxLayout()
        rows_col.addWidget(self.upload_row)
        rows_col.addWidget(self.download_row)
        rows.addLayout(rows_col)
        card.add_layout(rows)

        self.speed_graph = MiniGraph(label="Speed History (60s)", color=COLORS["cpu_color"], max_value=10, size=(900, 110))
        card.add_widget(self.speed_graph)

        return card

    # ------------------------------------------------------------------
    def _build_interface_card(self):
        card = StatCard(title="Interface Info")
        self.interface_row = StatRow("Active Interface", "—")
        self.connection_type_row = StatRow("Connection Type", "—")
        self.ipv4_row = StatRow("IPv4 Address", "—")
        self.ipv6_row = StatRow("IPv6 Address", "—")
        self.mac_row = StatRow("MAC Address", "—")
        self.wifi_signal_row = StatRow("WiFi Signal", "N/A")
        for row in (
            self.interface_row, self.connection_type_row, self.ipv4_row,
            self.ipv6_row, self.mac_row, self.wifi_signal_row,
        ):
            card.add_widget(row)
        return card

    def _build_data_usage_card(self):
        card = StatCard(title="Data Usage (Since Boot)")
        self.sent_row = StatRow("Total Sent", "—")
        self.received_row = StatRow("Total Received", "—")
        card.add_widget(self.sent_row)
        card.add_widget(self.received_row)
        return card

    # ------------------------------------------------------------------
    def update_ui(self, data: dict):
        network = data.get("network", {})
        speed = network.get("speed", {})
        iface_info = network.get("interface_info", {})
        wifi_signal = network.get("wifi_signal")
        total_usage = network.get("total_usage", {})

        upload = speed.get("upload_mbps", 0.0)
        download = speed.get("download_mbps", 0.0)

        self.upload_row.set_value(f"{upload:.2f} MB/s")
        self.download_row.set_value(f"{download:.2f} MB/s")
        self.speed_graph.add_value(max(upload, download))

        self.interface_row.set_value(iface_info.get("interface") or "N/A")
        self.connection_type_row.set_value(iface_info.get("connection_type") or "Unknown")
        self.ipv4_row.set_value(iface_info.get("ipv4") or "N/A")
        self.ipv6_row.set_value(iface_info.get("ipv6") or "N/A")
        self.mac_row.set_value(iface_info.get("mac") or "N/A")
        self.wifi_signal_row.set_value(f"{wifi_signal}%" if wifi_signal is not None else "N/A")

        sent_gb = total_usage.get("sent_gb", 0.0)
        received_gb = total_usage.get("received_gb", 0.0)
        self.sent_row.set_value(self._format_gb(sent_gb))
        self.received_row.set_value(self._format_gb(received_gb))

    @staticmethod
    def _format_gb(value_gb: float) -> str:
        if value_gb < 1.0:
            return f"{value_gb * 1024:.1f} MB"
        return f"{value_gb:.2f} GB"
