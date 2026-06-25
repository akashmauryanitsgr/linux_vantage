"""
ui/widgets/stat_card.py

Reusable card container used everywhere a "card" appears in the build
spec: Network Card, Battery Detail Card, CPU/GPU/RAM/Storage info cards,
etc. Provides the standard 16px-radius, bordered surface plus a title
row, and a content area that callers fill with their own layout.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from assets.styles.theme import COLORS


class StatCard(QFrame):
    """A titled card with a vertical content area.

    Usage:
        card = StatCard(title="Network")
        card.content_layout.addWidget(QLabel("Upload: 2.3 MB/s"))
    """

    def __init__(self, title: str = "", subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setFrameShape(QFrame.Shape.NoFrame)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 16)
        outer.setSpacing(10)

        if title:
            header_row = QHBoxLayout()
            header_row.setSpacing(8)

            title_label = QLabel(title)
            title_label.setObjectName("cardTitle")
            # Accent dot before title
            title_label.setStyleSheet(
                f"color: {COLORS['text_primary']}; font-size: 11pt; font-weight: 600;"
            )
            header_row.addWidget(title_label)
            header_row.addStretch()
            outer.addLayout(header_row)

            # Thin accent line under title
            line = QFrame()
            line.setFixedHeight(1)
            line.setStyleSheet(
                f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
                f"stop:0 {COLORS['accent']}, stop:0.5 {COLORS['accent_dim']}, stop:1 transparent);"
                f"border: none; margin: 0px;"
            )
            outer.addWidget(line)

            self.title_label = title_label
        else:
            self.title_label = None

        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setObjectName("cardSubtitle")
            outer.addWidget(subtitle_label)
            self.subtitle_label = subtitle_label
        else:
            self.subtitle_label = None

        self.content_widget = QWidget()
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(8)
        outer.addWidget(self.content_widget)

    def set_title(self, text: str):
        if self.title_label:
            self.title_label.setText(text)

    def add_widget(self, widget):
        self.content_layout.addWidget(widget)

    def add_layout(self, layout):
        self.content_layout.addLayout(layout)


class StatRow(QWidget):
    """A single label/value row used inside cards, e.g.
    'Health: 94%' or 'Cycles: 127' on the Battery Detail Card."""

    def __init__(self, label: str, value: str = "—", value_color: str = None, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.label_widget = QLabel(label)
        self.label_widget.setStyleSheet(f"color: {COLORS['text_secondary']};")
        # Label keeps its natural width and never gets compressed below it.
        self.label_widget.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

        self.value_widget = QLabel(value)
        color = value_color or COLORS["text_primary"]
        self.value_widget.setStyleSheet(f"color: {color}; font-weight: 600;")
        self.value_widget.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        # Let the value grow to fit its text (e.g. "eth0 | 192.168.1.42")
        # instead of being squeezed to near-zero width by the stretch.
        self.value_widget.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Preferred)
        self.value_widget.setMinimumWidth(0)

        layout.addWidget(self.label_widget)
        layout.addStretch(1)
        layout.addWidget(self.value_widget)

    def set_value(self, value: str, value_color: str = None):
        self.value_widget.setText(value)
        if value_color:
            self.value_widget.setStyleSheet(f"color: {value_color}; font-weight: 600;")
