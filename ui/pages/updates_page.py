"""
ui/pages/updates_page.py

Check Updates button (runs apt list --upgradable in a QThread), package
list table with a count badge, Install button that opens a password
dialog + QProcess with live terminal output, and a BIOS & Driver Info
card.

Per the build prompt's security notes, the sudo password is written
directly to the QProcess's stdin (never echoed through a shell, never
logged, never stored) and the dialog text field uses Password echo mode.
"""

from PyQt6.QtCore import QProcess, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from assets.styles.theme import COLORS
from core import update_checker
from ui.widgets.stat_card import StatCard, StatRow


class UpdateCheckWorker(QThread):
    """Runs the (potentially slow) `apt list --upgradable` call off the
    main thread so the UI doesn't freeze while apt does its thing."""

    finished_check = pyqtSignal(list)

    def run(self):
        packages = update_checker.get_upgradable_packages()
        self.finished_check.emit(packages)


class InstallDialog(QDialog):
    """Password prompt + live terminal output for the privileged
    `apt upgrade` run. The password the user types is written once to
    the QProcess's stdin and never touches a log, a variable we keep
    around, or the visible command line."""

    def __init__(self, password: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Installing Updates")
        self.setMinimumSize(640, 420)

        layout = QVBoxLayout(self)

        self.output_view = QTextEdit()
        self.output_view.setReadOnly(True)
        layout.addWidget(self.output_view)

        self.close_button = QPushButton("Close")
        self.close_button.setEnabled(False)
        self.close_button.clicked.connect(self.accept)
        layout.addWidget(self.close_button)

        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process.readyReadStandardOutput.connect(self._on_output)
        self._process.finished.connect(self._on_finished)

        self._process.start("sudo", ["-S", "apt", "upgrade", "-y"])
        # Write the password once, terminated by a newline as `sudo -S`
        # expects on stdin, then close stdin so apt's own prompts (if
        # any) don't hang waiting for more input.
        self._process.write((password + "\n").encode())
        self._process.closeWriteChannel()

    def _on_output(self):
        text = bytes(self._process.readAllStandardOutput()).decode(errors="replace")
        self.output_view.append(text)

    def _on_finished(self, exit_code, _exit_status):
        self.output_view.append(
            f"\n--- Finished with exit code {exit_code} ---"
        )
        self.close_button.setEnabled(True)


class UpdatesPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._check_worker: UpdateCheckWorker | None = None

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

        title = QLabel("Updates")
        title_font = title.font()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)
        root.addWidget(title)

        root.addWidget(self._build_updates_card())
        root.addWidget(self._build_bios_card())
        root.addStretch()

    # ------------------------------------------------------------------
    def _build_updates_card(self):
        card = StatCard(title="Available Updates")

        header_row = QHBoxLayout()
        self.count_badge = QLabel("0 updates available")
        self.count_badge.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-weight: 600;"
        )
        header_row.addWidget(self.count_badge)
        header_row.addStretch()

        self.check_button = QPushButton("Check Updates")
        self.check_button.clicked.connect(self.check_updates)
        header_row.addWidget(self.check_button)

        self.install_button = QPushButton("Install")
        self.install_button.setObjectName("accentButton")
        self.install_button.setEnabled(False)
        self.install_button.clicked.connect(self._on_install_clicked)
        header_row.addWidget(self.install_button)

        card.add_layout(header_row)

        self.packages_table = QTableWidget()
        self.packages_table.setColumnCount(3)
        self.packages_table.setHorizontalHeaderLabels(
            ["Package", "Current Version", "New Version"]
        )
        self.packages_table.verticalHeader().setVisible(False)
        self.packages_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.packages_table.setMinimumHeight(240)
        self.packages_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        card.add_widget(self.packages_table)

        return card

    def check_updates(self):
        self.check_button.setEnabled(False)
        self.check_button.setText("Checking...")

        self._check_worker = UpdateCheckWorker()
        self._check_worker.finished_check.connect(self._on_check_finished)
        self._check_worker.start()

    def _on_check_finished(self, packages: list[dict]):
        self.check_button.setEnabled(True)
        self.check_button.setText("Check Updates")

        self.count_badge.setText(f"{len(packages)} updates available")
        self.install_button.setEnabled(len(packages) > 0)

        self.packages_table.setRowCount(len(packages))
        for row, pkg in enumerate(packages):
            self.packages_table.setItem(row, 0, QTableWidgetItem(pkg["name"]))
            self.packages_table.setItem(row, 1, QTableWidgetItem(pkg["current_version"]))
            self.packages_table.setItem(row, 2, QTableWidgetItem(pkg["new_version"]))

    def _on_install_clicked(self):
        password, ok = QInputDialog.getText(
            self,
            "Authentication Required",
            "Enter your password to install updates:",
            QLineEdit.EchoMode.Password,
        )
        if not ok or not password:
            return

        dialog = InstallDialog(password, parent=self)
        # The password local variable goes out of scope once this method
        # returns; InstallDialog itself doesn't retain it after writing
        # it to the process's stdin.
        dialog.exec()

    # ------------------------------------------------------------------
    def _build_bios_card(self):
        card = StatCard(title="BIOS & Driver Info")
        self.bios_version_row = StatRow("BIOS Version", "—")
        self.bios_vendor_row = StatRow("Vendor", "—")
        self.bios_date_row = StatRow("Last Updated", "—")
        card.add_widget(self.bios_version_row)
        card.add_widget(self.bios_vendor_row)
        card.add_widget(self.bios_date_row)

        note = QLabel(
            "Check your laptop manufacturer's support page for the latest "
            "BIOS and driver downloads."
        )
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 9pt;")
        card.add_widget(note)

        bios = update_checker.get_bios_info()
        self.bios_version_row.set_value(bios["version"])
        self.bios_vendor_row.set_value(bios["vendor"])
        self.bios_date_row.set_value(bios["date"])

        return card
