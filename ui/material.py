"""Paint the workspace backdrop and frosted panels with Qt."""

from functools import lru_cache
from random import Random

from PyQt6.QtCore import QRectF
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QGradient,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import QWidget

from .theme import Theme


@lru_cache(maxsize=1)
def grain_brush():
    """A repeatable fine grain tile shared by the workspace and its panels."""
    random = Random(17)
    tile = QImage(128, 128, QImage.Format.Format_ARGB32_Premultiplied)
    for y in range(tile.height()):
        for x in range(tile.width()):
            value = random.randrange(-8, 9)
            tone = 255 if value > 0 else 0
            tile.setPixelColor(x, y, QColor(tone, tone, tone, abs(value)))
    return QBrush(QPixmap.fromImage(tile))


def paint_atmosphere(painter, bounds, base, strength):
    painter.fillRect(bounds, base)
    for x, y, radius, tint, weight in (
        (0.12, 0.02, 0.83, Theme.PORT_BG_HOVER, 1.0),
        (0.84, 0.16, 0.66, QColor(Theme.UI_HIGHLIGHT), 0.8),
        (0.42, 1.08, 0.72, Theme.FROST_TINT, 1.0),
    ):
        glow = QRadialGradient(x, y, radius)
        glow.setCoordinateMode(QGradient.CoordinateMode.ObjectMode)
        color = QColor(tint)
        color.setAlpha(round(strength * weight))
        glow.setColorAt(0, color)
        color.setAlpha(0)
        glow.setColorAt(1, color)
        painter.fillRect(bounds, glow)


class FrostedPanel(QWidget):
    def __init__(self, parent=None, *, backdrop=False, radius=18):
        super().__init__(parent)
        self._backdrop = backdrop
        self._radius = radius

    def paintEvent(self, event):
        painter = QPainter(self)
        if self._backdrop:
            bounds = QRectF(self.rect())
            paint_atmosphere(painter, bounds, Theme.BG_COLOR, 105)
            painter.setOpacity(0.45)
            painter.fillRect(bounds, grain_brush())
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        shape = QPainterPath()
        shape.addRoundedRect(bounds, self._radius, self._radius)

        tint = QColor(Theme.SURFACE_ALT)
        milk = QColor(255, 255, 255, 34)
        glaze = QLinearGradient(bounds.topLeft(), bounds.bottomLeft())
        glaze.setColorAt(0, milk)
        milk.setAlpha(9)
        glaze.setColorAt(1, milk)
        tint.setAlpha(160)
        painter.fillPath(shape, tint)
        painter.fillPath(shape, glaze)
        painter.fillPath(shape, grain_brush())

        rim = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
        rim.setColorAt(0, QColor(255, 255, 255, 130))
        rim.setColorAt(0.5, QColor(255, 255, 255, 54))
        rim.setColorAt(1, QColor(Theme.INPUT_BORDER))
        painter.setPen(QPen(QBrush(rim), 1))
        painter.drawPath(shape)
