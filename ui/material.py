"""Flat surface containers for the AEGIS workbench."""

from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QWidget

from .theme import Theme


def paint_atmosphere(painter, bounds, base, strength=0):
    """Fill canvas or backdrop with a clean, flat theme surface."""
    painter.fillRect(bounds, QColor(base))


class FrostedPanel(QWidget):
    """Flat tonal surface container (kept under its legacy import name)."""

    def __init__(self, parent=None, *, backdrop=False, radius=0, role="panel"):
        super().__init__(parent)
        self._backdrop = backdrop
        self._radius = radius
        self._role = role

    def paintEvent(self, event):
        painter = QPainter(self)
        if self._backdrop:
            fill = QColor(Theme.BG_COLOR)
        elif self._role == "toolbar":
            fill = QColor(Theme.panel_surface())
        else:
            fill = QColor(Theme.panel_surface())
        painter.fillRect(self.rect(), fill)
