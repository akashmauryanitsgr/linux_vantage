"""
ui/widgets/process_table.py

Top-5-processes table used on the dashboard. Wraps QTableWidget with the
exact columns from the build spec (Rank, Process Name, CPU %, RAM %, PID)
and a single update_data() method the dashboard's refresh cycle calls.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

from assets.styles.theme import COLORS

COLUMNS = ["Rank", "Process Name", "CPU %", "RAM %", "PID"]


class ProcessTable(QTableWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setColumnCount(len(COLUMNS))
        self.setHorizontalHeaderLabels(COLUMNS)
        self.setRowCount(5)

        self.verticalHeader().setVisible(False)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setShowGrid(False)
        self.setAlternatingRowColors(False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        header = self.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col in (0, 2, 3, 4):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)

        self.setMinimumHeight(200)
        self._populate_placeholder()

    def _populate_placeholder(self):
        for row in range(5):
            self._set_row(row, str(row + 1), "—", "—", "—", "—")

    def _set_row(self, row, rank, name, cpu, ram, pid):
        items = [
            QTableWidgetItem(rank),
            QTableWidgetItem(name),
            QTableWidgetItem(cpu),
            QTableWidgetItem(ram),
            QTableWidgetItem(pid),
        ]
        for col, item in enumerate(items):
            item.setTextAlignment(
                Qt.AlignmentFlag.AlignCenter if col != 1 else
                (Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            )
            self.setItem(row, col, item)

    def update_data(self, processes: list[dict]):
        """processes: list of dicts with keys pid/name/cpu_percent/memory_percent,
        already sorted and truncated to top 5 by the caller (process_monitor)."""
        for row in range(5):
            if row < len(processes):
                p = processes[row]
                cpu_color = COLORS["danger"] if p["cpu_percent"] > 80 else COLORS["text_primary"]
                self._set_row(
                    row,
                    str(row + 1),
                    p["name"],
                    f"{p['cpu_percent']:.1f}%",
                    f"{p['memory_percent']:.1f}%",
                    str(p["pid"]),
                )
                cpu_item = self.item(row, 2)
                if cpu_item:
                    from PyQt6.QtGui import QColor
                    cpu_item.setForeground(QColor(cpu_color))
            else:
                self._set_row(row, str(row + 1), "—", "—", "—", "—")
