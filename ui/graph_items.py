from .i18n import (
    QCheckBox,
    QComboBox,
    QLabel,
    QMenu,
    QPushButton,
    QLineEdit,
    tr,
)
# ui/graph_items.py
import json
from math import hypot

from PyQt6.QtCore import (
    QObject,
    QPointF,
    QRectF,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QColorDialog,
    QFileDialog,
    QFrame,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsProxyWidget,
    QHBoxLayout,
    QInputDialog,
    QLayout,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.signals import normalise_signal_config

from .theme import Theme
from .node_help import wiring_note


CATEGORY_ICONS = {
    "动作": "⚡",
    "AI核心": "✦",
    "逻辑": "◇",
    "记忆": "◆",
    "网络与侦察": "◎",
    "通知": "●",
    "系统": "⌘",
    "文本": "T",
    "时间": "◷",
    "触发": "▶",
    "视觉": "◉",
    "OK-WW": "◈",
    "General": "•",
}


class NodeSignalBridge(QObject):
    moved = pyqtSignal(str)
    ports_changed = pyqtSignal(str)


class RouteRulesEditor(QWidget):
    """Small rule-table editor used by the data router node."""

    changed = pyqtSignal()
    OPERATORS = [
        "等于",
        "不等于",
        "包含",
        "大于",
        "大于等于",
        "小于",
        "小于等于",
        "存在",
        "不存在",
    ]
    DEFAULT_RULES = [
        {"port": "True", "path": "", "operator": "等于", "target": "true"},
        {"port": "False", "path": "", "operator": "等于", "target": "false"},
    ]

    def __init__(self, defaults=None, parent=None):
        super().__init__(parent)
        self.rows = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)
        self.rows_layout = QVBoxLayout()
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(7)
        layout.addLayout(self.rows_layout)
        add_button = QPushButton("＋ 添加输出规则")
        add_button.clicked.connect(lambda: self.add_rule())
        layout.addWidget(add_button)
        self.set_value(defaults or self.DEFAULT_RULES, emit=False)

    def add_rule(self, rule=None, emit=True):
        rule = rule or {}
        frame = QFrame()
        frame.setObjectName("routeRuleRow")
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(7, 7, 7, 7)
        frame_layout.setSpacing(5)

        top = QHBoxLayout()
        port = QLineEdit(str(rule.get("port", f"分支{len(self.rows) + 1}")))
        port.setPlaceholderText(tr("输出端口名称"))
        path = QLineEdit(str(rule.get("path", "")))
        path.setPlaceholderText(tr("字段路径；留空判断整个 value"))
        top.addWidget(port, 2)
        top.addWidget(path, 3)

        bottom = QHBoxLayout()
        operator = QComboBox()
        operator.addItems(self.OPERATORS)
        operator.setCurrentText(str(rule.get("operator", "等于")))
        target = QLineEdit(str(rule.get("target", "true")))
        target.setPlaceholderText(tr("目标值"))
        remove = QPushButton("－")
        remove.setFixedWidth(34)
        bottom.addWidget(operator, 2)
        bottom.addWidget(target, 3)
        bottom.addWidget(remove)

        frame_layout.addLayout(top)
        frame_layout.addLayout(bottom)
        row = {
            "frame": frame,
            "port": port,
            "path": path,
            "operator": operator,
            "target": target,
        }
        self.rows.append(row)
        self.rows_layout.addWidget(frame)

        # Commit a rename once. An empty intermediate edit must not delete wires.
        port.editingFinished.connect(self.changed.emit)
        path.textChanged.connect(self.changed.emit)
        operator.currentTextChanged.connect(self.changed.emit)
        target.textChanged.connect(self.changed.emit)
        remove.clicked.connect(lambda _=False, current=row: self.remove_rule(current))
        if emit:
            self.changed.emit()

    def remove_rule(self, row):
        if row not in self.rows:
            return
        self.rows.remove(row)
        self.rows_layout.removeWidget(row["frame"])
        row["frame"].deleteLater()
        self.changed.emit()

    def get_value(self):
        return [
            {
                "port": row["port"].text().strip(),
                "path": row["path"].text().strip(),
                "operator": row["operator"].currentText(),
                "target": row["target"].text(),
            }
            for row in self.rows
            if row["port"].text().strip()
        ]

    def set_value(self, value, emit=True):
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (TypeError, ValueError):
                value = []
        rules = value if isinstance(value, list) else []
        while self.rows:
            row = self.rows.pop()
            self.rows_layout.removeWidget(row["frame"])
            row["frame"].deleteLater()
        for rule in rules or self.DEFAULT_RULES:
            if isinstance(rule, dict):
                self.add_rule(rule, emit=False)
        if emit:
            self.changed.emit()


class NodeWidget(QWidget):
    config_changed = pyqtSignal()
    # Fields stay serialized when hidden, so switching modes preserves their values.
    CONDITIONAL_FIELDS = {
        "读取变量名": ("展示来源", {"运行变量"}),
        "要写入的值 (可接线)": ("写入来源", {"面板固定值", "兼容旧接线"}),
        "控制变量名": ("判断来源", {"运行变量"}),
        "检测信号列表": ("判断来源", {"运行变量"}),
        "检测变量名": ("判断来源", {"运行变量"}),
        "读取Prompt变量": ("提示词来源", {"运行变量"}),
    }

    def __init__(self, config_schema):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(10, 5, 10, 15)
        self.layout.setSpacing(6)

        self.inputs = {}
        self.field_labels = {}

        for key, value_def in config_schema.items():
            if key.startswith("__"):
                continue

            label = QLabel(key)
            self.field_labels[key] = label
            label.setWordWrap(True)
            # 删掉写死的 setStyleSheet
            self.layout.addWidget(label)

            if isinstance(value_def, dict) and value_def.get("$widget") == "route_rules":
                editor = RouteRulesEditor(value_def.get("default"))
                editor.changed.connect(self.config_changed.emit)
                self.layout.addWidget(editor)
                self.inputs[key] = editor

            elif isinstance(value_def, list):
                cb = QComboBox()
                cb.addItems([str(v) for v in value_def])
                cb.currentTextChanged.connect(lambda *_: self.config_changed.emit())
                self.layout.addWidget(cb)
                self.inputs[key] = cb

            elif value_def == "$FILE$":
                row = QWidget()
                hlay = QHBoxLayout(row)
                hlay.setContentsMargins(0, 0, 0, 0)
                hlay.setSpacing(4)

                le = QLineEdit()
                le.textChanged.connect(lambda *_: self.config_changed.emit())
                btn = QPushButton("...")
                btn.setFixedWidth(25)
                btn.clicked.connect(
                    lambda checked, le=le: le.setText(
                        QFileDialog.getOpenFileName(
                            None,
                            tr("选择文件"),
                            tr(""),
                            "All Files (*);;Executables (*.exe *.bat *.py)",
                        )[0]
                    )
                )

                hlay.addWidget(le)
                hlay.addWidget(btn)
                self.layout.addWidget(row)
                self.inputs[key] = le

            elif value_def == "$TEXTAREA$":
                te = QTextEdit()
                te.setReadOnly(key == "展示内容")
                te.setAcceptRichText(False)
                te.setMinimumHeight(100)
                te.textChanged.connect(self.config_changed.emit)
                self.layout.addWidget(te)
                self.inputs[key] = te

            else:
                le = QLineEdit(str(value_def))
                le.textChanged.connect(lambda *_: self.config_changed.emit())
                self.layout.addWidget(le)
                self.inputs[key] = le

        # 核心：初始化完毕后，立刻刷一遍当前的主题皮肤
        self.apply_theme()
        self.config_changed.connect(self._update_field_visibility)
        self._update_field_visibility()

    def _update_field_visibility(self):
        for field, (selector, values) in self.CONDITIONAL_FIELDS.items():
            if field in self.inputs and selector in self.inputs:
                visible = self.inputs[selector].currentText() in values
                self.field_labels[field].setVisible(visible)
                self.inputs[field].setVisible(visible)

    def apply_theme(self):
        border = Theme.input_border_subtle()
        accent = Theme.accent().name()
        qss = f"""
            QLabel {{
                color: {Theme.NODE_TEXT_DIM.name()};
                font-size: 11px;
                font-weight: 600;
                border: none;
                background: transparent;
                padding-top: 6px;
            }}
            QFrame#routeRuleRow {{
                background: {Theme.subtle_fill(10)};
                border: none;
                border-left: 2px solid {accent};
                border-radius: 3px;
            }}
            QLineEdit, QComboBox {{
                background: {Theme.subtle_fill(12)};
                color: {Theme.INPUT_TEXT};
                border: 1px solid {border};
                border-radius: 5px;
                padding: 5px 8px;
                min-height: 20px;
                font-size: 12px;
            }}
            QLineEdit:hover, QComboBox:hover, QTextEdit:hover {{
                border-color: {Theme.rgba(Theme.accent(), 145)};
            }}
            QLineEdit:focus, QComboBox:focus, QTextEdit:focus {{
                background: {Theme.INPUT_BG};
                border: 1px solid {accent};
            }}
            QTextEdit {{
                background: {Theme.TEXTAREA_BG};
                color: {Theme.TEXTAREA_TEXT};
                border: 1px solid {border};
                border-radius: 5px;
                padding: 7px 8px;
                font-size: 12px;
                font-family: "Cascadia Mono", Consolas, monospace;
            }}
            QPushButton {{
                background: {Theme.subtle_fill(14)};
                color: {Theme.NODE_TEXT.name()};
                border: none;
                border-radius: 5px;
                min-height: 28px;
                padding: 0 10px;
                font-weight: 600;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background: {Theme.subtle_fill(24)};
            }}
        """
        self.setStyleSheet(qss)

    def get_config(self):
        config = {}
        for k, v in self.inputs.items():
            if hasattr(v, "get_value"):
                config[k] = v.get_value()
            elif isinstance(v, QComboBox):
                config[k] = v.currentText()
            elif isinstance(v, QTextEdit):
                config[k] = v.toPlainText()
            else:
                config[k] = v.text()
        return config

    def set_config(self, config):
        """批量恢复配置，并避免每个字段都触发一次历史快照。"""
        self.blockSignals(True)
        try:
            for key, widget in self.inputs.items():
                value = config.get(key)
                if value is None:
                    continue
                widget.blockSignals(True)
                try:
                    if hasattr(widget, "set_value"):
                        widget.set_value(value, emit=False)
                    elif isinstance(widget, QComboBox):
                        widget.setCurrentText(str(value))
                    elif isinstance(widget, QTextEdit):
                        widget.setPlainText(str(value))
                    else:
                        widget.setText(str(value))
                finally:
                    widget.blockSignals(False)
        finally:
            self.blockSignals(False)
        self.config_changed.emit()

    def update_textarea(self, text):
        for v in self.inputs.values():
            if isinstance(v, QTextEdit):
                v.setPlainText(str(text))
                break


class PortItem(QGraphicsItem):
    def __init__(self, parent: QGraphicsItem, name: str, is_output: bool):
        super().__init__(parent)
        self.name = name
        self.is_output = is_output
        self.radius = 6.0
        self.is_connected = False
        self.is_drag_hovered = False
        self.setToolTip(tr(name))

    def set_drag_hover(self, state: bool):
        if self.is_drag_hovered != state:
            self.is_drag_hovered = state
            self.update()

    def set_connected(self, state: bool):
        if self.is_connected != state:
            self.is_connected = state
            self.update()

    def boundingRect(self) -> QRectF:
        return QRectF(
            -self.radius * 2, -self.radius * 2, self.radius * 4, self.radius * 4
        )

    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        parent_color = getattr(self.parentItem(), "category_color", Theme.PORT_BG_HOVER)
        if self.is_drag_hovered:
            color = QColor(parent_color).lighter(125)
        elif self.is_connected:
            color = QColor(parent_color)
        else:
            color = Theme.PORT_BG_DEFAULT

        if not self.is_output and self.name != "IN":
            r = self.radius + 1.0
            painter.setBrush(QBrush(Theme.NODE_BG))
            painter.setPen(QPen(color, 1.6))
            painter.drawEllipse(QRectF(-r, -r, r * 2, r * 2))
            font = painter.font()
            font.setPixelSize(9)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(Theme.NODE_TEXT)
            painter.drawText(self.boundingRect(), Qt.AlignmentFlag.AlignCenter, self.name)
            return

        r = 5.8 if self.is_drag_hovered else 4.6
        painter.setPen(QPen(Theme.SCENE_BG, 1.8))
        painter.setBrush(QBrush(color if (self.is_connected or self.is_drag_hovered) else Theme.NODE_BG))
        painter.drawEllipse(QRectF(-r, -r, r * 2, r * 2))
        if not self.is_connected and not self.is_drag_hovered:
            painter.setPen(QPen(color, 1.6))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QRectF(-r + 0.8, -r + 0.8, (r - 0.8) * 2, (r - 0.8) * 2))


class EdgeItem(QGraphicsPathItem):
    VALID_STYLES = {"curve", "orthogonal", "circuit"}

    def __init__(
        self, source_pos: QPointF, target_pos: QPointF, style: str = "curve"
    ):
        super().__init__()
        self.setZValue(-1)
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.source_pos = QPointF(source_pos)
        self.is_feedback = False
        self.target_pos = QPointF(target_pos)
        self.source_color = QColor(Theme.EDGE_ACTIVE)
        self.target_color = QColor(Theme.PORT_BG_HOVER)
        self.edge_style = style if style in self.VALID_STYLES else "curve"
        self.update_path(source_pos, target_pos)

    def set_endpoint_colors(self, source_color, target_color=None):
        self.source_color = QColor(source_color)
        self.target_color = QColor(target_color or source_color)
        self.update()

    def set_style(self, style: str):
        style = style if style in self.VALID_STYLES else "curve"
        if self.edge_style == style:
            return
        self.edge_style = style
        self.update_path(self.source_pos, self.target_pos)

    @staticmethod
    def _orthogonal_points(p1: QPointF, p2: QPointF):
        """Route a readable Manhattan path, including backwards connections."""
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        if dx >= 72.0:
            mid_x = (p1.x() + p2.x()) / 2.0
            return [
                QPointF(p1),
                QPointF(mid_x, p1.y()),
                QPointF(mid_x, p2.y()),
                QPointF(p2),
            ]

        lead = 48.0
        direction = 1.0 if dy >= 0 else -1.0
        lane_y = (
            max(p1.y(), p2.y()) + 64.0
            if direction > 0
            else min(p1.y(), p2.y()) - 64.0
        )
        return [
            QPointF(p1),
            QPointF(p1.x() + lead, p1.y()),
            QPointF(p1.x() + lead, lane_y),
            QPointF(p2.x() - lead, lane_y),
            QPointF(p2.x() - lead, p2.y()),
            QPointF(p2),
        ]

    @staticmethod
    def _circuit_points(p1: QPointF, p2: QPointF):
        """Build a PCB-like H/V/45 route without cosmetic corner nicks.

        Forward routes use one long 45-degree posture when space permits.  A
        large vertical delta uses two 45-degree shoulders and a vertical
        segment.  Backwards routes walk around the nodes using only horizontal,
        vertical and 45-degree segments, avoiding acute turns.
        """
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        direction_y = 1.0 if dy >= 0.0 else -1.0

        if dx >= 36.0:
            lead = min(34.0, max(10.0, dx * 0.16))
            left_x = p1.x() + lead
            right_x = p2.x() - lead
            available = max(0.0, right_x - left_x)
            vertical_delta = abs(dy)

            if vertical_delta <= available:
                # H -> long 45° diagonal -> H.  Split spare horizontal room
                # evenly so the route stays visually balanced.
                spare = available - vertical_delta
                diagonal_start_x = left_x + spare / 2.0
                diagonal_end_x = diagonal_start_x + vertical_delta
                return [
                    QPointF(p1),
                    QPointF(diagonal_start_x, p1.y()),
                    QPointF(diagonal_end_x, p2.y()),
                    QPointF(p2),
                ]

            # Not enough horizontal distance for one diagonal to absorb the
            # entire vertical delta.  Use two 45° shoulders joined vertically.
            diagonal_run = max(4.0, available / 2.0)
            return [
                QPointF(p1),
                QPointF(left_x, p1.y()),
                QPointF(
                    left_x + diagonal_run,
                    p1.y() + direction_y * diagonal_run,
                ),
                QPointF(
                    right_x - diagonal_run,
                    p2.y() - direction_y * diagonal_run,
                ),
                QPointF(right_x, p2.y()),
                QPointF(p2),
            ]

        # Feedback/backwards links leave the source to the right, travel in a
        # clear lane above or below both nodes, then approach the target from
        # its left.  Every transition is H/V/45 and contains no acute corner.
        lead = 42.0
        diagonal_run = 22.0
        lane_y = (
            max(p1.y(), p2.y()) + 76.0
            if direction_y > 0
            else min(p1.y(), p2.y()) - 76.0
        )
        source_x = p1.x() + lead
        target_x = p2.x() - lead
        return [
            QPointF(p1),
            QPointF(source_x, p1.y()),
            QPointF(
                source_x + diagonal_run,
                p1.y() + direction_y * diagonal_run,
            ),
            QPointF(
                source_x + diagonal_run,
                lane_y - direction_y * diagonal_run,
            ),
            QPointF(source_x, lane_y),
            QPointF(target_x, lane_y),
            QPointF(
                target_x - diagonal_run,
                lane_y - direction_y * diagonal_run,
            ),
            QPointF(
                target_x - diagonal_run,
                p2.y() + direction_y * diagonal_run,
            ),
            QPointF(target_x, p2.y()),
            QPointF(p2),
        ]

    @staticmethod
    def _polyline_path(points, chamfer=0.0):
        path = QPainterPath(points[0])
        if chamfer <= 0.0 or len(points) < 3:
            for point in points[1:]:
                path.lineTo(point)
            return path

        for index in range(1, len(points) - 1):
            previous = points[index - 1]
            corner = points[index]
            following = points[index + 1]
            previous_length = hypot(
                previous.x() - corner.x(), previous.y() - corner.y()
            )
            following_length = hypot(
                following.x() - corner.x(), following.y() - corner.y()
            )
            if previous_length == 0.0 or following_length == 0.0:
                path.lineTo(corner)
                continue
            trim = min(chamfer, previous_length / 2.0, following_length / 2.0)
            before = QPointF(
                corner.x()
                + (previous.x() - corner.x()) * trim / previous_length,
                corner.y()
                + (previous.y() - corner.y()) * trim / previous_length,
            )
            after = QPointF(
                corner.x()
                + (following.x() - corner.x()) * trim / following_length,
                corner.y()
                + (following.y() - corner.y()) * trim / following_length,
            )
            path.lineTo(before)
            path.lineTo(after)
        path.lineTo(points[-1])
        return path

    def update_path(self, p1: QPointF, p2: QPointF):
        self.source_pos = QPointF(p1)
        self.target_pos = QPointF(p2)
        if self.edge_style in {"orthogonal", "circuit"}:
            points = (
                self._circuit_points(p1, p2)
                if self.edge_style == "circuit"
                else self._orthogonal_points(p1, p2)
            )
            path = self._polyline_path(points)
            self.setPath(path)
            return

        path = QPainterPath(p1)
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        if dx >= 0:
            handle = max(64.0, abs(dx) * 0.46)
            ctrl1 = QPointF(p1.x() + handle, p1.y())
            ctrl2 = QPointF(p2.x() - handle, p2.y())
        else:
            bend = max(88.0, min(220.0, abs(dx) * 0.35 + abs(dy) * 0.18))
            direction = 1.0 if dy >= 0 else -1.0
            ctrl1 = QPointF(p1.x() + bend, p1.y() + direction * bend * 0.55)
            ctrl2 = QPointF(p2.x() - bend, p2.y() - direction * bend * 0.55)
        path.cubicTo(ctrl1, ctrl2, p2)
        self.setPath(path)

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(18.0)
        return stroker.createStroke(self.path())

    def boundingRect(self) -> QRectF:
        # QGraphicsPathItem only accounts for its default pen.  Our custom glow
        # is wider, so reserve a little extra paint area to avoid clipped edges.
        return super().boundingRect().adjusted(-8.0, -8.0, 8.0, 8.0)

    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        gradient = QLinearGradient(self.source_pos, self.target_pos)
        gradient.setColorAt(0.0, self.source_color)
        gradient.setColorAt(0.52, QColor(Theme.EDGE_ACTIVE))
        gradient.setColorAt(1.0, self.target_color)

        core_width = {
            "curve": 2.0,
            "orthogonal": 1.9,
            "circuit": 1.8,
        }[self.edge_style]

        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self.isSelected():
            sel = QColor(self.source_color)
            sel.setAlpha(65)
            painter.setPen(
                QPen(sel, 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            )
            painter.drawPath(self.path())

        pen = QPen(
            QBrush(gradient),
            2.8 if self.isSelected() else core_width,
            Qt.PenStyle.DashLine if self.is_feedback else Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )
        if self.is_feedback:
            pen.setDashPattern([6, 4.5])
        painter.setPen(pen)
        painter.drawPath(self.path())

        if self.edge_style == "circuit":
            for fraction, color in (
                (0.34, self.source_color),
                (0.68, self.target_color),
            ):
                pad = self.path().pointAtPercent(fraction)
                painter.setPen(QPen(color, 1.3))
                painter.setBrush(QBrush(QColor(Theme.SCENE_BG)))
                painter.drawEllipse(pad, 3.0, 3.0)

        # Clean directional endpoint chevron kissing the outer edge of the target port
        tip = self.target_pos
        arrow_tip_x = tip.x() - 5.6
        arrow_back_x = arrow_tip_x - 6.4
        arrow = QPolygonF(
            [
                QPointF(arrow_tip_x, tip.y()),
                QPointF(arrow_back_x, tip.y() - 3.6),
                QPointF(arrow_back_x + 1.8, tip.y()),
                QPointF(arrow_back_x, tip.y() + 3.6),
            ]
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(self.target_color))
        painter.drawPolygon(arrow)


# ===================================================
# NodeItem
# ===================================================
class NodeHoverLabel(QGraphicsItem):
    """Screen-sized output-port badge revealed while a node is hovered."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.text = ""
        self.font = QFont("Microsoft YaHei UI", 8)
        self.font.setBold(True)
        self._rect = QRectF()
        self.setZValue(20)
        self.setFlag(
            QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True
        )
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.hide()

    def set_text(self, text):
        self.prepareGeometryChange()
        self.text = str(text)
        metrics = QFontMetricsF(self.font)
        width = metrics.horizontalAdvance(self.text) + 16.0
        height = metrics.height() + 6.0
        self._rect = QRectF(11.0, -height / 2.0, width, height)
        self.update()

    def boundingRect(self):
        return self._rect

    def paint(self, painter, option, widget=None):
        if not self.text:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(QBrush(QColor(Theme.TOOLTIP_BG)))
        painter.setPen(QPen(Theme.hairline_color(), 1.0))
        painter.drawRoundedRect(self._rect, 4.0, 4.0)
        painter.setFont(self.font)
        painter.setPen(Theme.TOOLTIP_TEXT)
        painter.drawText(self._rect, Qt.AlignmentFlag.AlignCenter, tr(self.text))


class NodeItem(QGraphicsItem):
    MODE_SIZES = {
        "icon": (76.0, 76.0),
        "standard": (196.0, 84.0),
    }

    def __init__(
        self,
        id: str,
        name: str,
        config_schema: dict = None,
        category: str = "General",
    ):
        super().__init__()
        self.id = id
        self.node_type = name
        self.name = name
        self.category = category or "General"
        self.exec_status = "Idle"
        self.is_disabled = False
        self._is_hovered = False
        self.display_mode = "standard"
        self.is_collapsed = False  # 兼容旧工作流：icon 模式视为 collapsed
        schema = dict(config_schema) if config_schema else {}
        input_names = schema.pop("__in_ports__", ["IN"])
        self.out_ports_names = schema.pop("__out_ports__", ["OUT"])
        self.out_port_descriptions = schema.pop("__out_descriptions__", {}) or {}
        self.default_input_contract = {
            "type": schema.pop("__input_type__", "any"),
            "required": bool(schema.pop("__input_required__", False)),
        }
        self.dynamic_router = bool(schema.pop("__dynamic_router__", False))
        self.signal_config = normalise_signal_config(
            {}, self.out_ports_names, self.default_input_contract
        )
        self.config_schema = schema
        self.width, self.height = self.MODE_SIZES["standard"]
        self._expanded_height = self.height

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setZValue(1)
        self.setAcceptHoverEvents(True)

        self.in_ports = {name: PortItem(self, name, is_output=False) for name in input_names}
        self.in_port = self.in_ports["IN"]
        self.out_ports = [
            PortItem(self, port_name, is_output=True)
            for port_name in self.out_ports_names
        ]

        self.widget = NodeWidget(self.config_schema) if self.config_schema else None
        self.proxy = None  # 配置已迁移到右侧检查器，不再嵌入画布节点。
        if self.widget:
            self.widget.config_changed.connect(self._on_config_changed)

        self.signals = NodeSignalBridge()
        self.port_hover_labels = {
            port.name: NodeHoverLabel(self) for port in self.out_ports
        }
        self._update_port_positions()
        self._refresh_port_hover_labels()
        self._sync_dynamic_output_ports()

    @property
    def category_icon(self):
        return CATEGORY_ICONS.get(self.category, CATEGORY_ICONS["General"])

    @property
    def category_color(self):
        return QColor(
            Theme.CATEGORY_ACCENTS.get(
                self.category, Theme.CATEGORY_ACCENTS["General"]
            )
        )

    def _on_config_changed(self):
        self._sync_dynamic_output_ports()
        self.update()

    def get_config(self):
        return self.widget.get_config() if self.widget else {}

    def set_config(self, config):
        if self.widget:
            self.widget.set_config(config or {})

    def get_signal_config(self):
        return {
            "outputs": {
                port_name: {"value": config.get("value", "")}
                for port_name, config in self.signal_config["outputs"].items()
            },
            "input": dict(self.signal_config["input"]),
        }

    def set_signal_config(self, config):
        self.signal_config = normalise_signal_config(
            config, self.out_ports_names, self.default_input_contract
        )
        self._refresh_port_hover_labels()
        self.update()

    def get_port_hover_text(self, port_name):
        output = self.signal_config["outputs"].get(port_name, {})
        parts = [tr(port_name)]
        description = self.out_port_descriptions.get(port_name, "")
        if description:
            parts.append(tr(str(description)))
        configured_value = output.get("value", "").strip()
        if configured_value:
            parts.append(f"value={configured_value}")
        return "  ·  ".join(parts)

    def _router_port_names(self):
        if not self.dynamic_router:
            return list(self.out_ports_names)
        config = self.get_config()
        rules = config.get("路由规则", [])
        names = []
        for rule in rules if isinstance(rules, list) else []:
            if not isinstance(rule, dict):
                continue
            name = str(rule.get("port", "")).strip()
            if name and name not in names:
                names.append(name)
        if config.get("未匹配时") == "走默认出口":
            fallback = str(config.get("默认出口名称", "默认")).strip() or "默认"
            if fallback not in names:
                names.append(fallback)
        return names or ["未配置"]

    def _sync_dynamic_output_ports(self):
        if not self.dynamic_router or not hasattr(self, "out_ports"):
            return
        names = self._router_port_names()
        if names == [port.name for port in self.out_ports]:
            return
        self.set_output_ports(names)

    def set_output_ports(self, names):
        """Update dynamic router pins while keeping same-named connections."""
        names = [str(name).strip() for name in names if str(name).strip()]
        names = list(dict.fromkeys(names)) or ["未配置"]
        old_ports = list(self.out_ports)
        old_names = {port: port.name for port in old_ports}
        old_by_name = {port.name: port for port in old_ports}
        reserved = {old_by_name[name] for name in names if name in old_by_name}
        used = set()
        new_ports = []

        for index, name in enumerate(names):
            port = old_by_name.get(name)
            if port in used:
                port = None
            if port is None:
                port = next(
                    (
                        candidate
                        for candidate in old_ports
                        if candidate not in used and candidate not in reserved
                    ),
                    None,
                )
            if port is None:
                port = PortItem(self, name, is_output=True)
            old_name = port.name
            port.name = name
            port.setToolTip(tr(name))
            used.add(port)
            new_ports.append(port)
            if old_name != name and old_name in self.port_hover_labels:
                label = self.port_hover_labels.pop(old_name)
                self.port_hover_labels[name] = label

        removed = [port for port in old_ports if port not in used]
        scene = self.scene()
        if scene is not None and hasattr(scene, "connections"):
            for in_port, out_port, edge in list(scene.connections):
                if out_port in removed:
                    scene.delete_edge(edge)
        for port in removed:
            label = self.port_hover_labels.pop(port.name, None)
            if label is not None:
                if label.scene() is not None:
                    label.scene().removeItem(label)
            if port.scene() is not None:
                port.scene().removeItem(port)

        for port in new_ports:
            if port.name not in self.port_hover_labels:
                self.port_hover_labels[port.name] = NodeHoverLabel(self)
        previous_outputs = self.signal_config.get("outputs", {})
        self.out_ports = new_ports
        self.out_ports_names = names
        migrated = {
            "outputs": {
                port.name: previous_outputs.get(old_names.get(port, port.name), {"value": ""})
                for port in new_ports
            },
            "input": self.signal_config.get("input", self.default_input_contract),
        }
        self.signal_config = normalise_signal_config(
            migrated, names, self.default_input_contract
        )
        self._update_port_positions()
        self._refresh_port_hover_labels()
        self.signals.moved.emit(self.id)
        self.signals.ports_changed.emit(self.id)

    def _refresh_port_hover_labels(self):
        if not hasattr(self, "port_hover_labels"):
            return
        self.in_port.setToolTip(wiring_note(self.node_type))
        for port in self.out_ports:
            label = self.port_hover_labels[port.name]
            description = self.get_port_hover_text(port.name)
            port.setToolTip(description)
            label.set_text(description)
            label.setPos(port.pos())

    def _update_port_positions(self):
        for index, port in enumerate(self.in_ports.values()):
            offset = (index - (len(self.in_ports) - 1) / 2) * 24
            port.setPos(0, self.height / 2 + offset)
        count = max(1, len(self.out_ports))
        maximum_spacing = 22.0 if self.display_mode == "icon" else 24.0
        spacing = min(maximum_spacing, (self.height - 20) / max(1, count - 1))
        start_y = self.height / 2 - ((count - 1) * spacing) / 2
        for index, port in enumerate(self.out_ports):
            port.setPos(self.width, start_y + index * spacing)

    def set_display_mode(self, mode: str, custom_size=None):
        # compact was the original name of today's standard card.  Accept it
        # when reading older workflows, but never persist a third mode again.
        if mode == "compact":
            mode = "standard"
        if mode not in self.MODE_SIZES:
            mode = "standard"
        self.prepareGeometryChange()
        self.display_mode = mode
        self.is_collapsed = mode == "icon"
        self.width, self.height = self.MODE_SIZES[mode]
        self._expanded_height = self.height
        self._update_port_positions()
        self._refresh_port_hover_labels()
        self.update()
        if hasattr(self, "signals"):
            self.signals.moved.emit(self.id)

    def set_disabled(self, disabled: bool):
        self.is_disabled = disabled
        self.set_exec_status("Disabled" if disabled else "Idle")

    def set_exec_status(self, status: str):
        self.exec_status = status
        self.update()

    def set_display_text(self, text: str):
        if self.widget:
            self.widget.update_textarea(text)

    def boundingRect(self) -> QRectF:
        return QRectF(-10, -10, self.width + 20, self.height + 24)

    def contextMenuEvent(self, event):
        # Node naming lives in the inspector title.  Let the view provide the
        # remaining node actions instead of opening a second rename surface.
        event.ignore()

    def mouseDoubleClickEvent(self, event):
        next_mode = "standard" if self.display_mode == "icon" else "icon"
        self.set_display_mode(next_mode)
        event.accept()

    def hoverEnterEvent(self, event):
        self._is_hovered = True
        self.setToolTip(tr(self.name))
        self._refresh_port_hover_labels()
        for label in self.port_hover_labels.values():
            label.show()
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._is_hovered = False
        for label in self.port_hover_labels.values():
            label.hide()
        self.update()
        super().hoverLeaveEvent(event)

    def itemChange(self, change, value):
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionChange
            and self.scene()
        ):
            new_pos = value
            scene_rect = self.scene().sceneRect()
            new_x = max(
                scene_rect.left(),
                min(new_pos.x(), scene_rect.right() - self.width),
            )
            new_y = max(
                scene_rect.top(),
                min(new_pos.y(), scene_rect.bottom() - self.height),
            )
            return QPointF(new_x, new_y)

        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            if hasattr(self, "signals"):
                self.signals.moved.emit(self.id)
        return super().itemChange(change, value)

    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        body = QRectF(0, 0, self.width, self.height)
        radius = 10.0 if self.display_mode == "icon" else 8.0
        body_path = QPainterPath()
        body_path.addRoundedRect(body, radius, radius)

        dark = Theme.is_dark()
        accent = self.category_color
        if self.is_disabled:
            accent = QColor(Theme.STATUS_SKIPPED)

        icon_fg = QColor(accent)
        if not dark:
            lum = (icon_fg.red() * 299 + icon_fg.green() * 587 + icon_fg.blue() * 114) / 1000
            if lum > 155:
                icon_fg = icon_fg.darker(132)

        # Minimal crisp flat shadow
        shadow = QColor(0, 0, 0, 32 if dark else 14)
        shadow_path = QPainterPath()
        shadow_path.addRoundedRect(body.translated(0, 2.0), radius, radius)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(shadow))
        painter.drawPath(shadow_path)

        status_colors = {
            "Running": QColor(Theme.STATUS_RUNNING),
            "Success": QColor(Theme.STATUS_SUCCESS),
            "Failed": QColor(Theme.STATUS_FAILED),
            "Skipped": QColor(Theme.STATUS_SKIPPED),
            "Disabled": QColor(Theme.STATUS_SKIPPED),
        }
        status_color = status_colors.get(self.exec_status)

        fill = QColor(Theme.NODE_BG)
        if self.is_disabled:
            fill = fill.darker(118) if dark else fill.darker(105)
        painter.setBrush(QBrush(fill))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(body_path)

        # Crisp flat 3px left category accent bar in standard mode
        if self.display_mode != "icon":
            painter.save()
            painter.setClipPath(body_path)
            painter.fillRect(QRectF(0, 0, 3.5, self.height), status_color or accent)
            painter.restore()

        # Quiet 1px structural border -> sharp accent border on select/hover/status
        if status_color is not None:
            border = status_color
            border_width = 1.8
        elif self.isSelected():
            border = icon_fg
            border_width = 1.8
        elif self._is_hovered:
            border = QColor(icon_fg)
            border.setAlpha(185)
            border_width = 1.2
        else:
            border = Theme.hairline_color()
            border_width = 1.0

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(border, border_width))
        painter.drawPath(body_path)

        # Borderless flat icon tile
        icon_size = 42.0 if self.display_mode == "icon" else 38.0
        if self.display_mode == "icon":
            icon_rect = QRectF(
                (self.width - icon_size) / 2,
                (self.height - icon_size) / 2,
                icon_size,
                icon_size,
            )
        else:
            icon_rect = QRectF(15, (self.height - icon_size) / 2, icon_size, icon_size)

        icon_bg = QColor(accent)
        icon_bg.setAlpha(34 if dark else 26)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(icon_bg))
        painter.drawRoundedRect(icon_rect, 7, 7)

        painter.setPen(icon_fg)
        icon_font = painter.font()
        icon_font.setBold(True)
        icon_font.setPointSize(16 if self.display_mode == "icon" else 14)
        painter.setFont(icon_font)
        painter.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, tr(self.category_icon))

        if self.display_mode != "icon":
            text_left = icon_rect.right() + 11
            text_width = self.width - text_left - 14
            painter.setPen(Theme.DISABLED_TEXT if self.is_disabled else Theme.NODE_TEXT)
            title_font = painter.font()
            title_font.setBold(True)
            title_font.setPointSize(10)
            title_font.setStrikeOut(self.is_disabled)
            painter.setFont(title_font)
            title = QFontMetricsF(title_font).elidedText(
                tr(self.name), Qt.TextElideMode.ElideRight, int(text_width)
            )
            painter.drawText(
                QRectF(text_left, 19, text_width, 23),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                title,
            )

            painter.setPen(Theme.NODE_TEXT_DIM)
            meta_font = painter.font()
            meta_font.setBold(False)
            meta_font.setStrikeOut(False)
            meta_font.setPointSize(8)
            painter.setFont(meta_font)
            meta_text = QFontMetricsF(meta_font).elidedText(
                tr(self.category), Qt.TextElideMode.ElideRight, int(text_width)
            )
            painter.drawText(
                QRectF(text_left, 44, text_width, 18),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                meta_text,
            )

        if self.exec_status != "Idle":
            dot_color = status_colors.get(self.exec_status, accent)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(dot_color))
            painter.drawEllipse(QPointF(self.width - 11, 11), 3.8, 3.8)

# ===================================================
# GroupItem
# ===================================================
class GroupItem(QGraphicsItem):
    def __init__(self, id: str, name: str, color=None):
        super().__init__()
        self.id = id
        self.name = name
        self.width = 400
        self._expanded_height = 300
        self.height = self._expanded_height
        self.is_collapsed = False
        self.is_locked = False
        self.contained_nodes = []
        self._pending_member_ids = set()
        self.group_color = QColor(color or Theme.GROUP_DEFAULT)
        if not self.group_color.isValid():
            self.group_color = QColor(Theme.GROUP_DEFAULT)

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setZValue(-2)

        self.widget = QWidget()
        self.widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.layout = QHBoxLayout(self.widget)
        self.layout.setContentsMargins(10, 0, 10, 0)
        self.layout.setSpacing(6)
        self.layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)

        self.title_label = QLabel("▼ " + self.name)
        self.title_label.setMinimumWidth(0)
        self.title_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.layout.addWidget(self.title_label, 1)

        self.toggle_cb = QCheckBox("🟢 启用")
        self.toggle_cb.setToolTip(tr("启用或禁用逻辑组中的节点"))
        self.toggle_cb.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred
        )
        self.toggle_cb.setChecked(True)
        self.toggle_cb.stateChanged.connect(self._on_toggle)
        self.layout.addWidget(self.toggle_cb)

        self.lock_cb = QCheckBox("🔓 未锁")
        self.lock_cb.setToolTip(tr("锁定后拖动逻辑组不会吸入其他节点"))
        self.lock_cb.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred
        )
        self.lock_cb.setChecked(False)
        self.lock_cb.stateChanged.connect(self._on_lock_toggle)
        self.layout.addWidget(self.lock_cb)

        self.proxy = QGraphicsProxyWidget(self)
        self.proxy.setWidget(self.widget)
        self.proxy.setPos(0, 0)
        self.sync_header_geometry()

        self.is_resizing = False
        self._drag_start_pos = None
        self.apply_theme()

    def sync_header_geometry(self):
        """Keep the embedded header clipped to the visible group width."""
        header_width = max(1, int(self.width))
        self.widget.setFixedSize(header_width, 35)
        self.proxy.resize(header_width, 35)

    def apply_theme(self):
        if hasattr(self, "title_label"):
            self.title_label.setStyleSheet(
                f"color: {Theme.NODE_TEXT.name()}; font-weight: 700; font-size: 13px; border: none;"
            )
        if hasattr(self, "toggle_cb"):
            self.toggle_cb.setStyleSheet(
                f"color: {Theme.NODE_TEXT.name()}; font-weight: 600; font-size: 11px;"
            )
        if hasattr(self, "lock_cb"):
            self.lock_cb.setStyleSheet(
                f"color: {Theme.NODE_TEXT.name()}; font-weight: 600; font-size: 11px;"
            )

    def _nodes_inside_expanded_bounds(self):
        if not self.scene():
            return []
        expanded_rect = QRectF(
            self.scenePos().x(),
            self.scenePos().y(),
            self.width,
            self._expanded_height,
        )
        return [
            item
            for item in self.scene().items(expanded_rect)
            if isinstance(item, NodeItem)
            and expanded_rect.contains(item.sceneBoundingRect())
        ]

    def set_membership_locked(self, locked, members=None):
        """锁定后，逻辑组只携带固定成员，不再按当前位置动态吸附节点。"""
        self.is_locked = bool(locked)
        if self.is_locked:
            source = members if members is not None else self._nodes_inside_expanded_bounds()
            self.contained_nodes = list(dict.fromkeys(source))
        elif not self.is_collapsed:
            self.contained_nodes = []

        self.lock_cb.blockSignals(True)
        self.lock_cb.setChecked(self.is_locked)
        self.lock_cb.setText("🔒 已锁" if self.is_locked else "🔓 未锁")
        self.lock_cb.blockSignals(False)
        self.update()

    def set_group_color(self, color):
        parsed = QColor(color)
        if parsed.isValid():
            self.group_color = parsed
            self.update()

    def get_group_color(self):
        return self.group_color.name(QColor.NameFormat.HexRgb)

    def _on_lock_toggle(self, state):
        self.set_membership_locked(state == Qt.CheckState.Checked.value)

    def _on_toggle(self, state):
        is_enabled = state == Qt.CheckState.Checked.value
        self.toggle_cb.setText("🟢 启用" if is_enabled else "🔴 禁用")
        target_items = (
            self.contained_nodes
            if self.is_collapsed or self.is_locked
            else self._nodes_inside_expanded_bounds()
        )
        for item in target_items:
            if isinstance(item, NodeItem) and item.scene() is self.scene():
                item.set_disabled(not is_enabled)
        self.update()

    def contextMenuEvent(self, event):
        menu = QMenu()
        menu.setStyleSheet(Theme.menu_stylesheet())
        rename_action = menu.addAction("✏️ 重命名逻辑组")
        lock_action = menu.addAction(
            "🔓 解锁成员" if self.is_locked else "🔒 锁定当前成员"
        )
        color_action = menu.addAction("🎨 自定义逻辑组颜色")
        res = menu.exec(event.screenPos())
        if res == rename_action:
            new_name, ok = QInputDialog.getText(
                None, tr("重命名"), tr("请输入新组名:"), text=self.name
            )
            if ok and new_name.strip():
                self.name = new_name.strip()
                arrow = "▶ " if self.is_collapsed else "▼ "
                self.title_label.setText(arrow + self.name)
        elif res == lock_action:
            self.set_membership_locked(not self.is_locked)
        elif res == color_action:
            color = QColorDialog.getColor(
                self.group_color, None, "选择逻辑组颜色"
            )
            if color.isValid():
                self.set_group_color(color)
        event.accept()

    def mouseDoubleClickEvent(self, event):
        title_rect = QRectF(0, 0, self.width, 35)
        if title_rect.contains(event.pos()):
            self.prepareGeometryChange()
            self.is_collapsed = not self.is_collapsed

            if self.is_collapsed:
                if not self.is_locked:
                    self.contained_nodes = self._nodes_inside_expanded_bounds()
                for item in self.contained_nodes:
                    if item.scene() is self.scene():
                        item.hide()
                self._expanded_height = self.height
                self.height = 35
                self.title_label.setText("▶ " + self.name)
            else:
                self.height = self._expanded_height
                for item in self.contained_nodes:
                    if item.scene() is self.scene():
                        item.show()
                if not self.is_locked:
                    self.contained_nodes = []
                self.title_label.setText("▼ " + self.name)

            self.update()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, self.width, self.height)

    def mousePressEvent(self, event):
        if not self.is_collapsed:
            resize_rect = QRectF(self.width - 20, self.height - 20, 20, 20)
            if resize_rect.contains(event.pos()):
                self.is_resizing = True
                event.accept()
                return
        self._drag_start_pos = self.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.is_resizing and not self.is_collapsed:
            self.prepareGeometryChange()
            self.width = max(250, event.pos().x())
            self.height = max(100, event.pos().y())
            self._expanded_height = self.height
            self.sync_header_geometry()
            self.update()
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.is_resizing:
            self.is_resizing = False
            self._drag_start_pos = None
            event.accept()
        else:
            super().mouseReleaseEvent(event)
            self._drag_start_pos = None

    def itemChange(self, change, value):
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionChange
            and self.scene()
            and self._drag_start_pos
        ):
            delta = value - self.pos()
            target_items = (
                self.contained_nodes
                if self.is_collapsed or self.is_locked
                else self._nodes_inside_expanded_bounds()
            )
            for item in target_items:
                if isinstance(item, NodeItem) and item.scene() is self.scene():
                    item.setPos(item.pos() + delta)
                    item.signals.moved.emit(item.id)
        return super().itemChange(change, value)

    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.boundingRect()
        path = QPainterPath()
        path.addRoundedRect(rect, 8, 8)

        enabled = self.toggle_cb.isChecked()
        accent = QColor(self.group_color) if enabled else QColor(Theme.STATUS_SKIPPED)
        bg_color = QColor(accent)
        bg_color.setAlpha(24 if enabled else 14)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(bg_color))
        painter.drawPath(path)

        # Flat tinted header band
        painter.save()
        painter.setClipPath(path)
        header_bg = QColor(accent)
        header_bg.setAlpha(46 if enabled else 26)
        painter.fillRect(QRectF(0, 0, self.width, 35), header_bg)
        painter.restore()

        pen_color = QColor(accent)
        pen_color.setAlpha(210 if self.isSelected() else 120)
        pen_style = Qt.PenStyle.SolidLine if (self.isSelected() or self.is_locked) else Qt.PenStyle.DashLine
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(pen_color, 1.6 if self.isSelected() else 1.0, pen_style))
        painter.drawPath(path)

        if not self.is_collapsed:
            grip = QColor(Theme.NODE_TEXT_DIM)
            grip.setAlpha(140)
            painter.setPen(QPen(grip, 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for offset in (6, 10, 14):
                painter.drawLine(
                    QPointF(self.width - offset, self.height - 4),
                    QPointF(self.width - 4, self.height - offset),
                )
