"""
ui/pages/security_page.py

Read-only security awareness page — no fix buttons, per the build prompt.
Sections: Failed Login Attempts, Firewall Status, Open Ports, Running
Processes (security view), Recent Sudo Commands, Disk Encryption.
"""

from PyQt6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from assets.styles.theme import COLORS
from ui.widgets.stat_card import StatCard, StatRow


def _make_readonly_table(columns: list[str]) -> QTableWidget:
    table = QTableWidget()
    table.setColumnCount(len(columns))
    table.setHorizontalHeaderLabels(columns)
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setShowGrid(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.setMinimumHeight(160)
    return table


class SecurityPage(QWidget):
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

        title = QLabel("Security")
        title_font = title.font()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)
        root.addWidget(title)

        subtitle = QLabel("Read-only awareness — no automated fixes are applied here.")
        subtitle.setStyleSheet(f"color: {COLORS['text_secondary']};")
        root.addWidget(subtitle)

        top_row = QHBoxLayout()
        top_row.setSpacing(16)
        top_row.addWidget(self._build_failed_logins_card(), stretch=1)
        top_row.addWidget(self._build_firewall_card(), stretch=1)
        root.addLayout(top_row)

        root.addWidget(self._build_open_ports_card())
        root.addWidget(self._build_processes_card())
        root.addWidget(self._build_sudo_card())
        root.addWidget(self._build_encryption_card())

        root.addStretch()

    # ------------------------------------------------------------------
    def _build_failed_logins_card(self):
        card = StatCard(title="Failed Login Attempts")
        self.failed_count_row = StatRow("Last 24h", "—")
        card.add_widget(self.failed_count_row)

        self.failed_logins_table = _make_readonly_table(["Timestamp", "User", "IP"])
        self.failed_logins_table.setRowCount(5)
        card.add_widget(self.failed_logins_table)
        return card

    def _build_firewall_card(self):
        card = StatCard(title="Firewall Status")
        self.firewall_status_row = StatRow("Status", "—")
        card.add_widget(self.firewall_status_row)

        self.firewall_rules_table = _make_readonly_table(["To", "Action", "From"])
        card.add_widget(self.firewall_rules_table)
        return card

    def _build_open_ports_card(self):
        card = StatCard(title="Open Ports")
        self.open_ports_table = _make_readonly_table(["Port", "Protocol", "Process", "PID"])
        card.add_widget(self.open_ports_table)
        return card

    def _build_processes_card(self):
        card = StatCard(title="Running Processes — Security View")
        self.security_processes_table = _make_readonly_table(
            ["PID", "Name", "User", "CPU %", "RAM %"]
        )
        card.add_widget(self.security_processes_table)
        return card

    def _build_sudo_card(self):
        card = StatCard(title="Recent Sudo Commands")
        self.sudo_table = _make_readonly_table(["Timestamp", "User", "Command"])
        card.add_widget(self.sudo_table)
        return card

    def _build_encryption_card(self):
        card = StatCard(title="Disk Encryption")
        self.encryption_row = StatRow("Status", "—")
        card.add_widget(self.encryption_row)
        return card

    # ------------------------------------------------------------------
    def update_ui(self, data: dict):
        security = data.get("security", {})
        processes = data.get("processes", [])

        # Failed logins
        failed = security.get("failed_logins", {})
        count = failed.get("count_24h", 0)
        count_color = (
            COLORS["success"] if count == 0 else
            COLORS["warning"] if count <= 5 else COLORS["danger"]
        )
        self.failed_count_row.set_value(str(count), count_color)

        recent = failed.get("recent", [])
        self._fill_table(self.failed_logins_table, recent, ["timestamp", "user", "ip"])

        # Firewall
        firewall = security.get("firewall", {})
        status_text = firewall.get("status_text", "Unknown")
        status_color = COLORS["success"] if firewall.get("active") else COLORS["warning"]
        self.firewall_status_row.set_value(status_text, status_color)
        self._fill_table(self.firewall_rules_table, firewall.get("rules", []), ["to", "action", "from"])

        # Open ports
        ports = security.get("open_ports", [])
        self.open_ports_table.setRowCount(max(len(ports), 1))
        for row, port in enumerate(ports):
            self._set_cell(self.open_ports_table, row, 0, str(port["port"]), port.get("risky"))
            self._set_cell(self.open_ports_table, row, 1, port["protocol"], port.get("risky"))
            self._set_cell(self.open_ports_table, row, 2, port["process"], port.get("risky"))
            self._set_cell(self.open_ports_table, row, 3, str(port["pid"]), port.get("risky"))
        if not ports:
            self._clear_row(self.open_ports_table, 0, 4)

        # Processes — root + high CPU flagged
        root_processes = [p for p in processes if p.get("username") == "root"]
        display_processes = root_processes[:10] if root_processes else processes[:10]
        self.security_processes_table.setRowCount(max(len(display_processes), 1))
        for row, proc in enumerate(display_processes):
            high_cpu = proc["cpu_percent"] > 80
            self._set_cell(self.security_processes_table, row, 0, str(proc["pid"]), high_cpu)
            self._set_cell(self.security_processes_table, row, 1, proc["name"], high_cpu)
            self._set_cell(self.security_processes_table, row, 2, proc["username"], high_cpu)
            self._set_cell(self.security_processes_table, row, 3, f"{proc['cpu_percent']:.1f}%", high_cpu)
            self._set_cell(self.security_processes_table, row, 4, f"{proc['memory_percent']:.1f}%", high_cpu)
        if not display_processes:
            self._clear_row(self.security_processes_table, 0, 5)

        # Sudo commands
        sudo_commands = security.get("sudo_commands", [])
        self._fill_table(self.sudo_table, sudo_commands, ["timestamp", "user", "command"])

        # Disk encryption
        encryption = security.get("encryption", {})
        enc_status = encryption.get("status_text", "Unknown")
        enc_color = COLORS["success"] if encryption.get("encrypted") else COLORS["warning"]
        self.encryption_row.set_value(enc_status, enc_color)

    # ------------------------------------------------------------------
    @staticmethod
    def _fill_table(table: QTableWidget, rows: list[dict], keys: list[str]):
        table.setRowCount(max(len(rows), 1))
        for row_idx, row_data in enumerate(rows):
            for col_idx, key in enumerate(keys):
                table.setItem(row_idx, col_idx, QTableWidgetItem(str(row_data.get(key, "—"))))
        if not rows:
            for col_idx in range(len(keys)):
                table.setItem(0, col_idx, QTableWidgetItem("—"))

    @staticmethod
    def _set_cell(table: QTableWidget, row: int, col: int, text: str, highlight: bool):
        from PyQt6.QtGui import QColor

        item = QTableWidgetItem(text)
        if highlight:
            item.setForeground(QColor(COLORS["warning"]))
        table.setItem(row, col, item)

    @staticmethod
    def _clear_row(table: QTableWidget, row: int, col_count: int):
        for col in range(col_count):
            table.setItem(row, col, QTableWidgetItem("—"))
