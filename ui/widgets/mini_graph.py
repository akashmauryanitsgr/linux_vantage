"""
ui/widgets/mini_graph.py

Small rolling line-graph used for the "60-second CPU History" /
"60-second GPU History" graphs on the dashboard, and the network speed
history graph on the Network page. Keeps its own fixed-length buffer of
recent values — callers just call add_value() on every refresh tick and
the widget handles scrolling/repainting itself.
"""

from collections import deque

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

from assets.styles.theme import COLORS


class MiniGraph(QWidget):
    """Minimal-style rolling line graph.

    Usage:
        graph = MiniGraph(label="CPU", color=COLORS["cpu_color"], max_points=60)
        graph.add_value(42.0)   # call once per refresh tick
    """

    def __init__(
        self,
        label: str = "",
        color: str = None,
        max_points: int = 60,
        max_value: float = 100.0,
        size=(260, 90),
        parent=None,
    ):
        super().__init__(parent)
        self._label = label
        self._color = QColor(color or COLORS["accent"])
        self._max_points = max_points
        self._max_value = max_value
        self._values = deque([0.0] * max_points, maxlen=max_points)
        self.setFixedSize(*size)

    def add_value(self, value: float):
        if value is None:
            value = 0.0
        self._values.append(max(0.0, min(float(value), self._max_value)))
        self.update()

    def set_max_value(self, max_value: float):
        self._max_value = max_value if max_value else 100.0
        self.update()

    def clear(self):
        self._values = deque([0.0] * self._max_points, maxlen=self._max_points)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        width = self.width()
        height = self.height()
        label_height = 18 if self._label else 0
        graph_top = label_height
        graph_height = height - label_height

        if self._label:
            painter.setPen(QPen(QColor(COLORS["text_secondary"])))
            painter.setFont(QFont("Inter", 9))
            painter.drawText(
                QRectF(0, 0, width, label_height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                self._label,
            )

        # Faint horizontal gridlines (25/50/75%) for readability.
        grid_pen = QPen(QColor(COLORS["border"]))
        grid_pen.setWidth(1)
        painter.setPen(grid_pen)
        for fraction in (0.25, 0.5, 0.75):
            y = graph_top + graph_height * (1 - fraction)
            painter.drawLine(QPointF(0, y), QPointF(width, y))

        values = list(self._values)
        n = len(values)
        if n < 2:
            painter.end()
            return

        step_x = width / (n - 1)

        def point_for(i, v):
            x = i * step_x
            fraction = v / self._max_value if self._max_value else 0
            fraction = max(0.0, min(1.0, fraction))
            y = graph_top + graph_height * (1 - fraction)
            return QPointF(x, y)

        path = QPainterPath()
        path.moveTo(point_for(0, values[0]))
        for i in range(1, n):
            path.lineTo(point_for(i, values[i]))

        # Filled area under the line, fading toward transparent.
        fill_path = QPainterPath(path)
        fill_path.lineTo(width, graph_top + graph_height)
        fill_path.lineTo(0, graph_top + graph_height)
        fill_path.closeSubpath()

        gradient = QLinearGradient(0, graph_top, 0, graph_top + graph_height)
        fill_color_top = QColor(self._color)
        fill_color_top.setAlpha(70)
        fill_color_bottom = QColor(self._color)
        fill_color_bottom.setAlpha(0)
        gradient.setColorAt(0.0, fill_color_top)
        gradient.setColorAt(1.0, fill_color_bottom)
        painter.fillPath(fill_path, gradient)

        line_pen = QPen(self._color)
        line_pen.setWidth(2)
        line_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(line_pen)
        painter.drawPath(path)

        painter.end()
