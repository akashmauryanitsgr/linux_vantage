"""
ui/widgets/arc_gauge.py

Reusable half-circle arc gauge used for temperature and fan-speed display
(CPU Temp, GPU Temp, Fan Speed gauges on the dashboard/performance pages).
"""

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QPointF, QRectF, Qt, pyqtProperty
import math

from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QBrush
from PyQt6.QtWidgets import QWidget

from assets.styles.theme import COLORS, temp_color


class ArcGauge(QWidget):
    def __init__(
        self,
        label: str = "",
        unit: str = "",
        min_value: float = 0.0,
        max_value: float = 100.0,
        size: int = 160,
        thickness: int = 12,
        thermal_coloring: bool = True,
        fixed_color: str = None,
        parent=None,
    ):
        super().__init__(parent)
        self._value = min_value
        self._display_value = min_value
        self._min_value = min_value
        self._max_value = max_value if max_value != min_value else min_value + 1
        self._label = label
        self._unit = unit
        self._thickness = thickness
        self._thermal_coloring = thermal_coloring
        self._fixed_color = QColor(fixed_color) if fixed_color else QColor(COLORS["accent"])
        self._track_color = QColor(COLORS["border"])
        self._text_color = QColor(COLORS["text_primary"])
        self._label_color = QColor(COLORS["text_secondary"])
        self._is_na = False
        self._tooltip_reason = ""

        # Widget height: arc radius + top margin + bottom text area
        # arc visible height = diameter/2, diameter = size - 2*margin
        margin = thickness / 2 + 4
        diameter = size - 2 * margin
        arc_height = diameter / 2 + margin       # top half of arc
        text_area = diameter * 0.18              # value text
        label_area = diameter * 0.16             # label text
        padding = 6
        total_height = int(arc_height + text_area + label_area + padding)

        self.setFixedSize(size, total_height)

        self._animation = QPropertyAnimation(self, b"displayValue")
        self._animation.setDuration(800)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def get_display_value(self) -> float:
        return self._display_value

    def set_display_value(self, value: float):
        self._display_value = value
        self.update()

    displayValue = pyqtProperty(float, get_display_value, set_display_value)

    def set_value(self, value, animate: bool = True):
        if value is None:
            self._is_na = True
            self.update()
            return

        self._is_na = False
        value = max(self._min_value, min(float(value), self._max_value))
        self._value = value

        if not animate:
            self._animation.stop()
            self.set_display_value(value)
            return

        self._animation.stop()
        self._animation.setStartValue(self._display_value)
        self._animation.setEndValue(value)
        self._animation.start()

    def set_na_tooltip(self, reason: str):
        self._tooltip_reason = reason
        if reason:
            self.setToolTip(reason)

    def value(self) -> float:
        return self._value

    def set_label(self, label: str):
        self._label = label
        self.update()

    def _current_color(self) -> QColor:
        if self._thermal_coloring:
            return QColor(temp_color(self._display_value))
        return self._fixed_color

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        margin = self._thickness / 2 + 4
        diameter = w - 2 * margin

        # Arc bounding box — half-circle: only top half visible
        # Place arc at top, flat edge at margin + diameter/2
        rect = QRectF(margin, margin, diameter, diameter)

        # bottom of visible arc (flat edge y position)
        arc_bottom_y = margin + diameter / 2

        # Track arc
        track_pen = QPen(self._track_color)
        track_pen.setWidth(self._thickness)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(rect, 180 * 16, -180 * 16)

        if not self._is_na:
            fraction = (self._display_value - self._min_value) / (
                self._max_value - self._min_value
            )
            fraction = max(0.0, min(1.0, fraction))
            span_degrees = -180 * fraction

            progress_pen = QPen(self._current_color())
            progress_pen.setWidth(self._thickness)
            progress_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(progress_pen)
            painter.drawArc(rect, 180 * 16, int(span_degrees * 16))

            # Marker dot
            angle_rad = math.radians(180 - 180 * fraction)
            center_x = rect.center().x()
            center_y = rect.center().y()
            radius = diameter / 2
            dot_x = center_x + radius * math.cos(angle_rad)
            dot_y = center_y - radius * math.sin(angle_rad)

            painter.setPen(QPen(QColor(COLORS["background"]), 2))
            painter.setBrush(QBrush(self._current_color()))
            dot_radius = self._thickness / 2 + 2
            painter.drawEllipse(QPointF(dot_x, dot_y), dot_radius, dot_radius)

        # Value text — positioned just below arc_bottom_y
        painter.setPen(QPen(self._text_color))
        value_font = QFont("Inter", max(13, w // 8))
        value_font.setBold(True)
        painter.setFont(value_font)

        value_text = "N/A" if self._is_na else f"{round(self._display_value)}{self._unit}"

        text_y = arc_bottom_y + 2
        text_h = (h - text_y) * 0.55
        value_rect = QRectF(0, text_y, w, text_h)
        painter.drawText(value_rect, Qt.AlignmentFlag.AlignCenter, value_text)

        # Label text — below value text
        if self._label:
            painter.setPen(QPen(self._label_color))
            label_font = QFont("Inter", max(8, w // 16))
            painter.setFont(label_font)
            label_y = text_y + text_h
            label_rect = QRectF(0, label_y, w, h - label_y)
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self._label)

        painter.end()
