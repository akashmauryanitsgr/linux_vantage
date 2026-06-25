"""
ui/widgets/circular_ring.py

Reusable animated circular progress ring used across the dashboard and
Performance page (CPU/GPU/RAM/Disk/Battery rings, per-core rings).

Visual spec (from the build prompt):
  - Outer ring: thin #2A2A35 track (full circle)
  - Inner ring: colored arc filling from bottom-center, clockwise, by value%
  - Center: large bold percentage number
  - Below center: small secondary-colored label
  - Default size 160x160, ring thickness 10px
  - Animates to new value over 800ms with OutCubic easing
"""

from PyQt6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    Qt,
    pyqtProperty,
)
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from assets.styles.theme import COLORS, usage_color

START_ANGLE_DEGREES = -90


class CircularRing(QWidget):
    """Animated circular progress ring with dynamic warning colors.

    Usage:
        ring = CircularRing(label="CPU", color=COLORS["cpu_color"], size=160)
        ring.set_value(72)  # animates to 72%; color shifts amber at 70%, red at 90%
    """

    def __init__(
        self,
        label: str = "",
        color: str = None,
        size: int = 160,
        thickness: int = 10,
        max_value: float = 100.0,
        suffix: str = "%",
        warn_threshold: bool = True,   # enable dynamic warning color
        parent=None,
    ):
        super().__init__(parent)
        self._value = 0.0
        self._display_value = 0.0
        self._max_value = max_value if max_value else 100.0
        self._label = label
        self._base_color = color or COLORS["accent"]
        self._color = QColor(self._base_color)
        self._track_color = QColor(COLORS["border"])
        self._text_color = QColor(COLORS["text_primary"])
        self._label_color = QColor(COLORS["text_secondary"])
        self._thickness = thickness
        self._suffix = suffix
        self._warn_threshold = warn_threshold

        self.setFixedSize(size, size)

        self._animation = QPropertyAnimation(self, b"displayValue")
        self._animation.setDuration(800)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    # -- animated property -------------------------------------------------
    def get_display_value(self) -> float:
        return self._display_value

    def set_display_value(self, value: float):
        self._display_value = value
        self.update()

    displayValue = pyqtProperty(float, get_display_value, set_display_value)

    # -- public API ----------------------------------------------------------
    def set_value(self, value: float, animate: bool = True):
        value = max(0.0, min(float(value), self._max_value))
        self._value = value

        # Update color based on threshold
        if self._warn_threshold and self._max_value == 100.0:
            self._color = QColor(usage_color(value))
        else:
            self._color = QColor(self._base_color)

        if not animate:
            self._animation.stop()
            self.set_display_value(value)
            return

        self._animation.stop()
        self._animation.setStartValue(self._display_value)
        self._animation.setEndValue(value)
        self._animation.start()

    def value(self) -> float:
        return self._value

    def set_color(self, color: str):
        self._color = QColor(color)
        self.update()

    def set_label(self, label: str):
        self._label = label
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        side = min(self.width(), self.height())
        margin = self._thickness / 2 + 2
        rect = QRectF(margin, margin, side - 2 * margin, side - 2 * margin)

        # Track
        track_pen = QPen(self._track_color)
        track_pen.setWidth(self._thickness)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(rect, 0, 360 * 16)

        # Dynamic color during animation
        if self._warn_threshold and self._max_value == 100.0:
            arc_color = QColor(usage_color(self._display_value))
        else:
            arc_color = self._color

        fraction = self._display_value / self._max_value if self._max_value else 0
        span_degrees = -360 * fraction

        progress_pen = QPen(arc_color)
        progress_pen.setWidth(self._thickness)
        progress_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(progress_pen)
        painter.drawArc(rect, 90 * 16, int(span_degrees * 16))

        # Value text — color matches arc when warning
        if self._warn_threshold and self._display_value >= 90:
            text_color = arc_color
        else:
            text_color = self._text_color

        painter.setPen(QPen(text_color))
        value_font = QFont("Inter", max(14, side // 7))
        value_font.setBold(True)
        painter.setFont(value_font)

        display_int = round(self._display_value)
        value_text = f"{display_int}{self._suffix}"

        text_rect = QRectF(0, side * 0.32, side, side * 0.28)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, value_text)

        if self._label:
            painter.setPen(QPen(self._label_color))
            label_font = QFont("Inter", max(8, side // 16))
            painter.setFont(label_font)
            label_rect = QRectF(0, side * 0.58, side, side * 0.18)
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self._label)

        painter.end()
