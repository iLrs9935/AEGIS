"""Flat workbench chrome: icons, side panel, node library, canvas overlays, quick palette, status strip.

Everything here is presentation only.  Workflow files, node identifiers and
engine behaviour are owned by ``MainWindow`` and the core package.
"""

import os
import tempfile
from functools import lru_cache

from PyQt6.QtCore import QEvent, QMimeData, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QStackedWidget,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .i18n import QLabel, QLineEdit, QPushButton, language, tr
from .material import FrostedPanel
from .theme import Theme

NODE_MIME = "application/x-aegis-node"


def L(zh, en):
    """Inline bilingual text for dynamic status strings."""
    return en if language() == "en" else zh


# ----------------------------------------------------------------------
# Icons
# ----------------------------------------------------------------------
GLYPHS = {
    "menu": ("\uE700", "≡"),
    "sidebar": ("\uE89F", "◧"),
    "run": ("\uE768", "▶"),
    "stop": ("\uE71A", "■"),
    "save": ("\uE74E", "⬇"),
    "undo": ("\uE7A7", "↶"),
    "redo": ("\uE7A6", "↷"),
    "add": ("\uE710", "+"),
    "import": ("\uE8B5", "⇣"),
    "search": ("\uE721", "⌕"),
    "settings": ("\uE713", "⚙"),
    "zoom_in": ("\uE710", "+"),
    "zoom_out": ("\uE738", "−"),
    "fit": ("\uE9A6", "⤢"),
    "delete": ("\uE74D", "✕"),
    "clear": ("\uE894", "⌫"),
    "close": ("\uE711", "✕"),
    "chevron_down": ("\uE70D", "⌄"),
    "doc": ("\uE8A5", "▤"),
    "folder": ("\uE8B7", "▤"),
    "library": ("\uE8F1", "◫"),
    "log": ("\uE756", "›_"),
    "globe": ("\uE774", "◍"),
    "keyboard": ("\uE765", "⌨"),
    "block": ("\uE733", "⦸"),
    "check": ("\uE73E", "✓"),
    "group": ("\uF168", "⊞"),
    "spark": ("\uE734", "✦"),
}


@lru_cache(maxsize=1)
def icon_family():
    families = set(QFontDatabase.families())
    for name in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if name in families:
            return name
    fonts = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts")
    for file_name in ("SegoeIcons.ttf", "segmdl2.ttf"):
        path = os.path.join(fonts, file_name)
        if os.path.isfile(path):
            font_id = QFontDatabase.addApplicationFont(path)
            loaded = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
            if loaded:
                return loaded[0]
    return None


def glyph_icon(name, color, size=16):
    """Render a crisp single-glyph icon in the given theme color."""
    glyph, fallback = GLYPHS.get(name, ("", name))
    family = icon_family()
    scale = 3
    image = QImage(size * scale, size * scale, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    if family:
        font = QFont(family)
        font.setPixelSize(int(size * scale * 0.78))
        text = glyph
    else:
        font = QFont("Segoe UI Symbol")
        font.setPixelSize(int(size * scale * 0.80))
        font.setBold(True)
        text = fallback
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(QRectF(0, 0, size * scale, size * scale), Qt.AlignmentFlag.AlignCenter, text)
    painter.end()
    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)


def category_icon(category, size=18):
    """Borderless flat category mark."""
    from .graph_items import CATEGORY_ICONS

    accent = QColor(Theme.CATEGORY_ACCENTS.get(category, Theme.CATEGORY_ACCENTS["General"]))
    fg = QColor(accent)
    if not Theme.is_dark():
        lum = (fg.red() * 299 + fg.green() * 587 + fg.blue() * 114) / 1000
        if lum > 155:
            fg = fg.darker(135)
    scale = 3
    image = QImage(size * scale, size * scale, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    rect = QRectF(1.0, 1.0, size * scale - 2, size * scale - 2)
    fill = QColor(accent)
    fill.setAlpha(38 if Theme.is_dark() else 30)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(fill)
    painter.drawRoundedRect(rect, size * scale * 0.22, size * scale * 0.22)
    font = QFont("Segoe UI Symbol")
    font.setBold(True)
    font.setPixelSize(int(size * scale * 0.54))
    painter.setFont(font)
    painter.setPen(fg)
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, CATEGORY_ICONS.get(category, "•"))
    painter.end()
    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)


def indicator_image(kind, color):
    """Write a tiny indicator PNG for QSS ``image: url(...)`` and return its path."""
    color = QColor(color)
    directory = os.path.join(tempfile.gettempdir(), "aegis-ui")
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, f"{kind}-{color.name()[1:]}.png")
    if not os.path.exists(path):
        image = QImage(48, 48, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(color, 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        line = QPainterPath()
        if kind == "check":
            line.moveTo(11, 25)
            line.lineTo(20, 34)
            line.lineTo(37, 15)
        else:  # chevron
            line.moveTo(12, 18)
            line.lineTo(24, 30)
            line.lineTo(36, 18)
        painter.drawPath(line)
        painter.end()
        image.save(path)
    return path.replace("\\", "/")


# ----------------------------------------------------------------------
# Shared flat button / input styles (zero heavy outlines)
# ----------------------------------------------------------------------
def ghost_button_qss(radius=5, padding="0 8px"):
    text = Theme.NODE_TEXT.name()
    return f"""
        QPushButton, QToolButton {{
            background: transparent; color: {text};
            border: none; border-radius: {radius}px;
            padding: {padding}; font-weight: 600;
        }}
        QPushButton:hover, QToolButton:hover {{ background: {Theme.subtle_fill(16)}; }}
        QPushButton:pressed, QToolButton:pressed {{ background: {Theme.subtle_fill(28)}; }}
        QPushButton:checked, QToolButton:checked {{
            background: {Theme.rgba(Theme.accent(), 36)};
            color: {Theme.accent().name()};
        }}
        QPushButton:disabled, QToolButton:disabled {{ color: {Theme.DISABLED_TEXT.name()}; }}
        QPushButton::menu-indicator, QToolButton::menu-indicator {{ image: none; width: 0; }}
    """


def outline_button_qss(radius=5, padding="0 10px"):
    """Subtle flat filled action button without box borders."""
    text = Theme.NODE_TEXT.name()
    return f"""
        QPushButton, QToolButton {{
            background: {Theme.subtle_fill(14)}; color: {text};
            border: none; border-radius: {radius}px;
            padding: {padding}; font-weight: 600;
        }}
        QPushButton:hover, QToolButton:hover {{ background: {Theme.subtle_fill(24)}; }}
        QPushButton:pressed, QToolButton:pressed {{ background: {Theme.subtle_fill(34)}; }}
        QPushButton:disabled, QToolButton:disabled {{ color: {Theme.DISABLED_TEXT.name()}; }}
        QPushButton::menu-indicator, QToolButton::menu-indicator {{ image: none; width: 0; }}
    """


def search_field_qss():
    return f"""
        QLineEdit {{
            background: {Theme.subtle_fill(13)};
            color: {Theme.INPUT_TEXT};
            border: 1px solid transparent;
            border-radius: 5px;
            padding: 5px 8px;
            font-size: 12px;
            selection-background-color: {Theme.UI_HIGHLIGHT};
        }}
        QLineEdit:focus {{
            background: {Theme.INPUT_BG};
            border-color: {Theme.accent().name()};
        }}
    """


def make_icon_button(icon_name, tooltip, size=30):
    button = QPushButton("")
    button.setToolTip(tooltip)
    button.setFixedSize(size, size)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setProperty("aegis_icon", icon_name)
    button.setIconSize(QSize(15, 15))
    return button


def refresh_button_icon(button, color=None, size=15):
    name = button.property("aegis_icon")
    if name:
        button.setIcon(glyph_icon(name, color or Theme.NODE_TEXT, size))


# ----------------------------------------------------------------------
# Node library
# ----------------------------------------------------------------------
class _NodeTree(QTreeWidget):
    def mimeTypes(self):
        return [NODE_MIME]

    def mimeData(self, items):
        data = QMimeData()
        names = [item.data(0, Qt.ItemDataRole.UserRole) for item in items]
        names = [name for name in names if name]
        if names:
            data.setData(NODE_MIME, names[0].encode("utf-8"))
        return data


class NodeLibrary(QWidget):
    """Searchable, categorized flat palette.  Double-click or drag onto the canvas."""

    node_requested = pyqtSignal(str)

    def __init__(self, registry, parent=None):
        super().__init__(parent)
        self.registry = registry
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 8)
        layout.setSpacing(8)

        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索节点…")
        self.search.setClearButtonEnabled(True)
        self._search_action = self.search.addAction(
            glyph_icon("search", Theme.NODE_TEXT_DIM, 14),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.search.textChanged.connect(self.apply_filter)
        self.search.returnPressed.connect(self._activate_first_match)
        layout.addWidget(self.search)

        self.tree = _NodeTree()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(10)
        self.tree.setRootIsDecorated(False)
        self.tree.setAnimated(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setIconSize(QSize(18, 18))
        self.tree.setDragEnabled(True)
        self.tree.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.tree.itemActivated.connect(self._on_item_activated)
        self.tree.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.tree, 1)

        self.hint = QLabel("双击或拖拽到画布即可添加")
        self.hint.setWordWrap(True)
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.hint)
        self.rebuild()

    def rebuild(self):
        from .node_help import wiring_note

        collapsed = {
            self.tree.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole + 1)
            for i in range(self.tree.topLevelItemCount())
            if not self.tree.topLevelItem(i).isExpanded()
        }
        self.tree.clear()
        categories = {}
        for name, meta in self.registry.items():
            categories.setdefault(meta.get("category", "General"), []).append(name)
        bold = QFont(self.font())
        bold.setBold(True)
        for category, names in categories.items():
            parent = QTreeWidgetItem([f"{tr(category)}  ·  {len(names)}"])
            parent.setData(0, Qt.ItemDataRole.UserRole + 1, category)
            parent.setFlags(Qt.ItemFlag.ItemIsEnabled)
            parent.setIcon(0, category_icon(category))
            parent.setFont(0, bold)
            parent.setForeground(0, Theme.NODE_TEXT_DIM)
            self.tree.addTopLevelItem(parent)
            for name in names:
                child = QTreeWidgetItem([tr(name)])
                child.setData(0, Qt.ItemDataRole.UserRole, name)
                child.setFlags(
                    Qt.ItemFlag.ItemIsEnabled
                    | Qt.ItemFlag.ItemIsSelectable
                    | Qt.ItemFlag.ItemIsDragEnabled
                )
                note = wiring_note(name)
                child.setToolTip(0, f"{tr(name)}\n{note}" if note else tr(name))
                parent.addChild(child)
            parent.setExpanded(category not in collapsed)
        self.apply_filter(self.search.text())

    def apply_filter(self, text):
        from .translations import ENGLISH

        needle = (text or "").strip().lower()
        for index in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(index)
            category = parent.data(0, Qt.ItemDataRole.UserRole + 1)
            category_hit = bool(needle) and (
                needle in category.lower()
                or needle in tr(category).lower()
                or needle in ENGLISH.get(category, "").lower()
            )
            visible = 0
            for child_index in range(parent.childCount()):
                child = parent.child(child_index)
                name = child.data(0, Qt.ItemDataRole.UserRole)
                hit = (
                    not needle
                    or category_hit
                    or needle in name.lower()
                    or needle in tr(name).lower()
                    or needle in ENGLISH.get(name, "").lower()
                )
                child.setHidden(not hit)
                visible += hit
            parent.setHidden(visible == 0)
            if needle and visible:
                parent.setExpanded(True)

    def _activate_first_match(self):
        for index in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(index)
            if parent.isHidden():
                continue
            for child_index in range(parent.childCount()):
                child = parent.child(child_index)
                if not child.isHidden():
                    self.node_requested.emit(child.data(0, Qt.ItemDataRole.UserRole))
                    return

    def _on_item_clicked(self, item, _column):
        if item.parent() is None:
            item.setExpanded(not item.isExpanded())

    def _on_item_activated(self, item, _column):
        name = item.data(0, Qt.ItemDataRole.UserRole)
        if name:
            self.node_requested.emit(name)

    def retranslate(self):
        self.rebuild()

    def apply_theme(self):
        self.search.setStyleSheet(search_field_qss())
        self._search_action.setIcon(glyph_icon("search", Theme.NODE_TEXT_DIM, 14))
        text = Theme.NODE_TEXT.name()
        self.tree.setStyleSheet(f"""
            QTreeWidget {{
                background: transparent; border: none; outline: none;
                color: {text}; font-size: 13px;
            }}
            QTreeWidget::item {{
                padding: 5px 4px; border-radius: 4px; margin: 1px 0;
            }}
            QTreeWidget::item:hover {{ background: {Theme.subtle_fill(14)}; }}
            QTreeWidget::item:selected {{
                background: {Theme.rgba(Theme.accent(), 42)}; color: {text};
            }}
            QTreeWidget::branch {{ background: transparent; image: none; border: none; }}
        """)
        self.hint.setStyleSheet(
            f"color: {Theme.NODE_TEXT_DIM.name()}; font-size: 11px; padding: 2px;"
        )
        self.rebuild()


# ----------------------------------------------------------------------
# Flat Side panel (underline tabs: workflows | node library)
# ----------------------------------------------------------------------
class SidePanel(FrostedPanel):
    new_requested = pyqtSignal()
    import_requested = pyqtSignal()
    save_requested = pyqtSignal()

    WORKFLOWS, NODES = 0, 1

    def __init__(self, registry, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(216)
        self._active_filename = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Flat underline tab strip (no surrounding box!)
        self.tabs = QFrame()
        self.tabs.setObjectName("sideTabs")
        self.tabs.setFixedHeight(38)
        tabs_layout = QHBoxLayout(self.tabs)
        tabs_layout.setContentsMargins(8, 0, 8, 0)
        tabs_layout.setSpacing(4)
        self.tab_workflows = QPushButton("工作流")
        self.tab_nodes = QPushButton("节点库")
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        for index, button in enumerate((self.tab_workflows, self.tab_nodes)):
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedHeight(37)
            button.setIconSize(QSize(14, 14))
            self.tab_group.addButton(button, index)
            tabs_layout.addWidget(button, 1)
        self.tab_workflows.setProperty("aegis_icon", "folder")
        self.tab_nodes.setProperty("aegis_icon", "library")
        self.tab_workflows.setChecked(True)
        self.tab_group.idClicked.connect(self.set_page)
        layout.addWidget(self.tabs)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)

        # --- Workflows page
        workflows = QWidget()
        wf_layout = QVBoxLayout(workflows)
        wf_layout.setContentsMargins(0, 0, 0, 0)
        wf_layout.setSpacing(0)

        wf_body = QVBoxLayout()
        wf_body.setContentsMargins(10, 10, 10, 8)
        wf_body.setSpacing(8)

        self.workflow_search = QLineEdit()
        self.workflow_search.setPlaceholderText("搜索工作流…")
        self.workflow_search.setClearButtonEnabled(True)
        self._wf_search_action = self.workflow_search.addAction(
            glyph_icon("search", Theme.NODE_TEXT_DIM, 14),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.workflow_search.textChanged.connect(self.filter_workflows)
        wf_body.addWidget(self.workflow_search)

        self.workflow_list = QListWidget()
        self.workflow_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.workflow_list.setIconSize(QSize(15, 15))
        self.workflow_list.setCursor(Qt.CursorShape.PointingHandCursor)
        wf_body.addWidget(self.workflow_list, 1)

        self.workflow_empty = QLabel("还没有工作流，点击下方“新建”开始")
        self.workflow_empty.setWordWrap(True)
        self.workflow_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.workflow_empty.hide()
        wf_body.addWidget(self.workflow_empty)

        self.workflow_hint = QLabel("双击打开 · 右键管理")
        self.workflow_hint.setWordWrap(True)
        self.workflow_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        wf_body.addWidget(self.workflow_hint)
        wf_layout.addLayout(wf_body, 1)

        # Flat footer strip with 1px top hairline
        self.footer = QFrame()
        self.footer.setObjectName("sideFooter")
        actions = QHBoxLayout(self.footer)
        actions.setContentsMargins(8, 6, 8, 6)
        actions.setSpacing(4)
        self.btn_new = QPushButton("新建")
        self.btn_new.setToolTip("新建空白工作流 (Ctrl+N)")
        self.btn_import = QPushButton("导入")
        self.btn_import.setToolTip("导入外部工作流 (Ctrl+O)")
        for button, icon in ((self.btn_new, "add"), (self.btn_import, "import")):
            button.setProperty("aegis_icon", icon)
            button.setFixedHeight(30)
            button.setIconSize(QSize(14, 14))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            actions.addWidget(button, 1)
        self.btn_new.clicked.connect(self.new_requested)
        self.btn_import.clicked.connect(self.import_requested)
        wf_layout.addWidget(self.footer)
        self.stack.addWidget(workflows)

        # --- Node library page
        self.library = NodeLibrary(registry)
        self.stack.addWidget(self.library)

    def set_page(self, index):
        self.stack.setCurrentIndex(index)
        self.tab_group.button(index).setChecked(True)
        self._refresh_tab_icons()
        if index == self.NODES:
            self.library.search.setFocus()
            self.library.search.selectAll()

    def set_active_workflow(self, filename):
        self._active_filename = filename
        self.refresh_workflow_item_styles()

    def refresh_workflow_item_styles(self):
        accent = Theme.accent()
        normal_icon = glyph_icon("doc", Theme.NODE_TEXT_DIM, 15)
        active_icon = glyph_icon("doc", accent, 15)
        for row in range(self.workflow_list.count()):
            item = self.workflow_list.item(row)
            is_active = bool(self._active_filename) and item.text() == self._active_filename
            font = item.font()
            font.setBold(is_active)
            item.setFont(font)
            item.setIcon(active_icon if is_active else normal_icon)
            item.setForeground(accent if is_active else Theme.NODE_TEXT)

    def filter_workflows(self, text=None):
        needle = (self.workflow_search.text() if text is None else text).strip().lower()
        for row in range(self.workflow_list.count()):
            item = self.workflow_list.item(row)
            item.setHidden(bool(needle) and needle not in item.text().lower())
        self.workflow_empty.setVisible(self.workflow_list.count() == 0)

    def _refresh_tab_icons(self):
        accent = Theme.accent()
        for button in (self.tab_workflows, self.tab_nodes):
            refresh_button_icon(button, accent if button.isChecked() else Theme.NODE_TEXT_DIM, 14)

    def retranslate(self):
        self.library.retranslate()

    def apply_theme(self):
        text = Theme.NODE_TEXT.name()
        muted = Theme.NODE_TEXT_DIM.name()
        accent = Theme.accent()
        line = Theme.hairline()
        self.tabs.setStyleSheet(f"""
            QFrame#sideTabs {{
                background: transparent;
                border: none;
                border-bottom: 1px solid {line};
            }}
            QPushButton {{
                background: transparent; color: {muted};
                border: none; border-bottom: 2px solid transparent;
                border-radius: 0px; font-weight: 600; font-size: 12px; padding: 0 6px;
            }}
            QPushButton:hover {{ color: {text}; }}
            QPushButton:checked {{
                color: {text};
                border-bottom: 2px solid {accent.name()};
            }}
        """)
        self._refresh_tab_icons()
        self.workflow_search.setStyleSheet(search_field_qss())
        self._wf_search_action.setIcon(glyph_icon("search", Theme.NODE_TEXT_DIM, 14))
        self.workflow_list.setStyleSheet(f"""
            QListWidget {{
                background: transparent; color: {text}; border: none;
                font-size: 13px; outline: none;
            }}
            QListWidget::item {{
                padding: 6px 8px; margin: 1px 0;
                border: none; border-radius: 4px;
            }}
            QListWidget::item:hover {{ background: {Theme.subtle_fill(14)}; }}
            QListWidget::item:selected {{
                background: {Theme.rgba(accent, 38)}; color: {text};
            }}
        """)
        self.workflow_empty.setStyleSheet(f"color: {muted}; font-size: 12px; padding: 18px 8px;")
        self.workflow_hint.setStyleSheet(f"color: {muted}; font-size: 11px; padding: 2px;")
        self.footer.setStyleSheet(
            f"QFrame#sideFooter {{ background: transparent; border: none; border-top: 1px solid {line}; }}"
        )
        for button in (self.btn_new, self.btn_import):
            button.setStyleSheet(ghost_button_qss(radius=4, padding="0 6px") + "QPushButton { font-size: 12px; }")
            refresh_button_icon(button, Theme.NODE_TEXT, 14)
        self.refresh_workflow_item_styles()
        self.library.apply_theme()


# ----------------------------------------------------------------------
# Minimal flat canvas top-left action strip
# ----------------------------------------------------------------------
class CanvasQuickBar(QFrame):
    add_node_requested = pyqtSignal()
    group_requested = pyqtSignal()

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.setObjectName("canvasQuickBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)

        self.btn_add = QPushButton("添加节点")
        self.btn_add.setToolTip("快速搜索并添加节点 (Ctrl+K)")
        self.btn_add.setProperty("aegis_icon", "add")
        self.btn_add.setFixedHeight(28)
        self.btn_add.setIconSize(QSize(13, 13))
        self.btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add.clicked.connect(self.add_node_requested)

        self.btn_group = QPushButton("建立逻辑组")
        self.btn_group.setToolTip("将选中节点打包为锁定组 (Ctrl+G)")
        self.btn_group.setProperty("aegis_icon", "group")
        self.btn_group.setFixedHeight(28)
        self.btn_group.setIconSize(QSize(13, 13))
        self.btn_group.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_group.clicked.connect(self.group_requested)
        self.btn_group.hide()

        layout.addWidget(self.btn_add)
        layout.addWidget(self.btn_group)
        view.installEventFilter(self)
        self.reposition()

    def set_group_visible(self, visible):
        self.btn_group.setVisible(bool(visible))
        self.reposition()

    def eventFilter(self, obj, event):
        if obj is self.view and event.type() == QEvent.Type.Resize:
            self.reposition()
        return False

    def reposition(self):
        self.adjustSize()
        self.move(12, 12)
        self.raise_()

    def apply_theme(self):
        bg = QColor(Theme.panel_surface())
        self.setStyleSheet(f"""
            QFrame#canvasQuickBar {{
                background: {Theme.rgba(bg, 224)};
                border: 1px solid {Theme.hairline()}; border-radius: 6px;
            }}
        """)
        qss = ghost_button_qss(radius=4, padding="0 9px") + "QPushButton { font-size: 12px; }"
        for button in (self.btn_add, self.btn_group):
            button.setStyleSheet(qss)
            refresh_button_icon(button, Theme.accent() if button is self.btn_add else Theme.NODE_TEXT, 13)
        self.reposition()


# ----------------------------------------------------------------------
# Minimal flat canvas zoom bar (bottom-right)
# ----------------------------------------------------------------------
class CanvasOverlay(QFrame):
    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.setObjectName("canvasOverlay")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(1)
        self.btn_zoom_out = make_icon_button("zoom_out", "缩小 (Ctrl+-)", 26)
        self.zoom_label = QPushButton("100%")
        self.zoom_label.setToolTip("重置为 100% (Ctrl+1)")
        self.zoom_label.setFixedSize(50, 26)
        self.zoom_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zoom_in = make_icon_button("zoom_in", "放大 (Ctrl+=)", 26)
        self.btn_fit = make_icon_button("fit", "适应画布 (Ctrl+0)", 26)
        separator = QFrame()
        separator.setObjectName("overlaySeparator")
        separator.setFixedSize(1, 14)
        self.separator = separator
        for widget in (self.btn_zoom_out, self.zoom_label, self.btn_zoom_in, separator, self.btn_fit):
            layout.addWidget(widget)
        self.btn_zoom_out.clicked.connect(view.zoom_out)
        self.btn_zoom_in.clicked.connect(view.zoom_in)
        self.btn_fit.clicked.connect(view.fit_to_content)
        self.zoom_label.clicked.connect(lambda: view.set_zoom(1.0))
        view.zoom_changed.connect(self.set_zoom)
        view.installEventFilter(self)
        self.adjustSize()
        self.reposition()

    def set_zoom(self, zoom):
        self.zoom_label.setText(f"{round(zoom * 100)}%")

    def eventFilter(self, obj, event):
        if obj is self.view and event.type() == QEvent.Type.Resize:
            self.reposition()
        return False

    def reposition(self):
        self.adjustSize()
        margin = 12
        self.move(
            max(margin, self.view.width() - self.width() - margin),
            max(margin, self.view.height() - self.height() - margin),
        )
        self.raise_()

    def apply_theme(self):
        bg = QColor(Theme.panel_surface())
        self.setStyleSheet(f"""
            QFrame#canvasOverlay {{
                background: {Theme.rgba(bg, 224)};
                border: 1px solid {Theme.hairline()}; border-radius: 6px;
            }}
            QFrame#overlaySeparator {{ background: {Theme.hairline()}; border: none; }}
        """)
        qss = ghost_button_qss(radius=4, padding="0")
        for button in (self.btn_zoom_out, self.btn_zoom_in, self.btn_fit, self.zoom_label):
            button.setStyleSheet(qss + "QPushButton { font-size: 11px; }")
            refresh_button_icon(button, Theme.NODE_TEXT_DIM, 13)
        self.reposition()


# ----------------------------------------------------------------------
# Open, borderless empty canvas prompt
# ----------------------------------------------------------------------
class EmptyCanvasHint(QFrame):
    add_node_requested = pyqtSignal()
    import_requested = pyqtSignal()

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.setObjectName("emptyCanvasHint")
        self.setFixedWidth(340)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        self.badge = QLabel("✦")
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setFixedSize(36, 36)
        badge_row = QHBoxLayout()
        badge_row.addStretch()
        badge_row.addWidget(self.badge)
        badge_row.addStretch()
        layout.addLayout(badge_row)

        self.title = QLabel("开始构建你的工作流")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title)

        self.subtitle = QLabel("从左侧节点库拖入节点、右键画布，或按 Ctrl+K 快速添加")
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.subtitle.setWordWrap(True)
        layout.addWidget(self.subtitle)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.btn_add = QPushButton("添加第一个节点")
        self.btn_add.setProperty("aegis_icon", "add")
        self.btn_add.setFixedHeight(32)
        self.btn_add.setIconSize(QSize(13, 13))
        self.btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_import = QPushButton("导入工作流")
        self.btn_import.setProperty("aegis_icon", "import")
        self.btn_import.setFixedHeight(32)
        self.btn_import.setIconSize(QSize(13, 13))
        self.btn_import.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add.clicked.connect(self.add_node_requested)
        self.btn_import.clicked.connect(self.import_requested)
        buttons.addStretch()
        buttons.addWidget(self.btn_add)
        buttons.addWidget(self.btn_import)
        buttons.addStretch()
        layout.addLayout(buttons)

        view.installEventFilter(self)
        self.reposition()

    def eventFilter(self, obj, event):
        if obj is self.view and event.type() == QEvent.Type.Resize:
            self.reposition()
        return False

    def reposition(self):
        self.adjustSize()
        self.move(
            max(16, (self.view.width() - self.width()) // 2),
            max(16, (self.view.height() - self.height()) // 2),
        )

    def apply_theme(self):
        accent = Theme.accent()
        self.setStyleSheet("QFrame#emptyCanvasHint { background: transparent; border: none; }")
        self.badge.setStyleSheet(
            f"background: {Theme.rgba(accent, 28)}; color: {accent.name()};"
            f"border: none; border-radius: 8px; font-size: 16px; font-weight: 800;"
        )
        self.title.setStyleSheet(
            f"color: {Theme.NODE_TEXT.name()}; font-size: 15px; font-weight: 700; background: transparent;"
        )
        self.subtitle.setStyleSheet(
            f"color: {Theme.NODE_TEXT_DIM.name()}; font-size: 12px; background: transparent;"
        )
        primary_fg = Theme.text_on_color(accent).name()
        self.btn_add.setStyleSheet(f"""
            QPushButton {{
                background: {accent.name()}; color: {primary_fg};
                border: none; border-radius: 5px;
                padding: 0 14px; font-size: 12px; font-weight: 600;
            }}
            QPushButton:hover {{ background: {accent.lighter(108).name()}; }}
        """)
        refresh_button_icon(self.btn_add, primary_fg, 13)
        self.btn_import.setStyleSheet(outline_button_qss(radius=5, padding="0 12px") + "QPushButton { font-size: 12px; }")
        refresh_button_icon(self.btn_import, Theme.NODE_TEXT, 13)
        self.reposition()


# ----------------------------------------------------------------------
# Flat Command Palette (Ctrl+K)
# ----------------------------------------------------------------------
class QuickNodePopup(QFrame):
    node_chosen = pyqtSignal(str)

    def __init__(self, registry, parent):
        super().__init__(parent)
        self.registry = registry
        self.setObjectName("quickNodePopup")
        self.setFixedWidth(440)
        self.hide()

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 95))
        self.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.search = QLineEdit()
        self.search.setObjectName("quickPaletteSearch")
        self.search.setPlaceholderText("输入节点名或分类，回车立即添加…")
        self.search.setClearButtonEnabled(True)
        self._search_action = self.search.addAction(
            glyph_icon("search", Theme.NODE_TEXT_DIM, 15),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.search.textChanged.connect(self._populate)
        self.search.returnPressed.connect(self._commit_current)
        self.search.installEventFilter(self)
        layout.addWidget(self.search)

        self.results = QListWidget()
        self.results.setIconSize(QSize(18, 18))
        self.results.setCursor(Qt.CursorShape.PointingHandCursor)
        self.results.itemClicked.connect(self._on_item_clicked)
        self.results.itemActivated.connect(self._on_item_clicked)
        layout.addWidget(self.results, 1)

        self.footer = QLabel("↑↓ 选择 · Enter 添加 · Esc 关闭")
        self.footer.setObjectName("quickPaletteFooter")
        self.footer.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.footer)

        parent.installEventFilter(self)

    def open_popup(self):
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self._populate("")
        self.reposition()
        self.show()
        self.raise_()
        self.search.setFocus()
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def hideEvent(self, event):
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        super().hideEvent(event)

    def reposition(self):
        parent = self.parentWidget()
        if not parent:
            return
        rows = min(8, max(1, self.results.count()))
        target_height = min(380, max(144, rows * 34 + 78))
        self.resize(self.width(), target_height)
        self.move(
            max(16, (parent.width() - self.width()) // 2),
            min(72, max(16, parent.height() // 9)),
        )

    def _populate(self, query=""):
        from .node_help import wiring_note
        from .translations import ENGLISH

        needle = (query or "").strip().lower()
        self.results.clear()
        for name, meta in self.registry.items():
            category = meta.get("category", "General")
            label = tr(name)
            cat_label = tr(category)
            if needle and not (
                needle in name.lower()
                or needle in label.lower()
                or needle in ENGLISH.get(name, "").lower()
                or needle in category.lower()
                or needle in cat_label.lower()
                or needle in ENGLISH.get(category, "").lower()
            ):
                continue
            item = QListWidgetItem(f"{label}   ·   {cat_label}")
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setIcon(category_icon(category))
            note = wiring_note(name)
            if note:
                item.setToolTip(note)
            self.results.addItem(item)
        if self.results.count():
            self.results.setCurrentRow(0)
        self.reposition()

    def _commit_current(self):
        item = self.results.currentItem()
        if item:
            self._on_item_clicked(item)

    def _on_item_clicked(self, item):
        name = item.data(Qt.ItemDataRole.UserRole)
        self.hide()
        if name:
            self.node_chosen.emit(name)

    def eventFilter(self, obj, event):
        if obj is self.parentWidget() and event.type() == QEvent.Type.Resize and self.isVisible():
            self.reposition()
        elif event.type() == QEvent.Type.MouseButtonPress and self.isVisible():
            global_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            local_pos = self.mapFromGlobal(global_pos)
            if not self.rect().contains(local_pos):
                self.hide()
        elif obj is self.search and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Escape:
                self.hide()
                return True
            if key in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.results.count():
                row = self.results.currentRow()
                step = 1 if key == Qt.Key.Key_Down else -1
                self.results.setCurrentRow((row + step) % self.results.count())
                return True
        return False

    def apply_theme(self):
        bg = Theme.MENU_BG.name()
        accent = Theme.accent()
        text = Theme.NODE_TEXT.name()
        line = Theme.hairline()
        self.setStyleSheet(f"""
            QFrame#quickNodePopup {{
                background: {bg};
                border: 1px solid {line}; border-radius: 8px;
            }}
        """)
        self.search.setStyleSheet(f"""
            QLineEdit#quickPaletteSearch {{
                background: transparent; color: {text};
                border: none; border-bottom: 1px solid {line};
                border-radius: 0px; padding: 11px 12px; font-size: 13px;
            }}
        """)
        self._search_action.setIcon(glyph_icon("search", Theme.NODE_TEXT_DIM, 15))
        self.results.setStyleSheet(f"""
            QListWidget {{
                background: transparent; color: {text}; border: none; outline: none;
                font-size: 13px; padding: 4px;
            }}
            QListWidget::item {{
                padding: 6px 8px; border-radius: 4px; margin: 1px 0;
            }}
            QListWidget::item:hover {{ background: {Theme.subtle_fill(14)}; }}
            QListWidget::item:selected {{
                background: {Theme.rgba(accent, 42)}; color: {text};
            }}
        """)
        self.footer.setStyleSheet(f"""
            QLabel#quickPaletteFooter {{
                color: {Theme.NODE_TEXT_DIM.name()}; font-size: 11px;
                border-top: 1px solid {line}; padding: 6px 12px;
            }}
        """)


# ----------------------------------------------------------------------
# Seamless flat Log drawer
# ----------------------------------------------------------------------
class LogPanel(FrostedPanel):
    hide_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.header_bar = QFrame()
        self.header_bar.setObjectName("logHeaderBar")
        self.header_bar.setFixedHeight(32)
        header = QHBoxLayout(self.header_bar)
        header.setContentsMargins(12, 0, 6, 0)
        header.setSpacing(6)
        self.icon = QLabel()
        self.icon.setFixedSize(15, 15)
        self.header = QLabel("运行日志")
        self.counter = QLabel("")
        self.btn_clear = make_icon_button("clear", "清空日志", 24)
        self.btn_hide = make_icon_button("chevron_down", "收起日志 (Ctrl+J)", 24)
        header.addWidget(self.icon)
        header.addWidget(self.header)
        header.addWidget(self.counter)
        header.addStretch()
        header.addWidget(self.btn_clear)
        header.addWidget(self.btn_hide)
        layout.addWidget(self.header_bar)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        layout.addWidget(self.console, 1)

        self.btn_clear.clicked.connect(self.clear)
        self.btn_hide.clicked.connect(self.hide_requested)
        self.error_count = 0

    def clear(self):
        self.console.clear()
        self.error_count = 0
        self.counter.setText("")

    def note_level(self, level):
        if level == "ERROR":
            self.error_count += 1
            self._update_counter()

    def _update_counter(self):
        if self.error_count:
            suffix = L("个错误", "errors" if self.error_count != 1 else "error")
            self.counter.setText(f"· {self.error_count} {suffix}")
        else:
            self.counter.setText("")

    def retranslate(self):
        self._update_counter()

    def apply_theme(self):
        line = Theme.hairline()
        self.header_bar.setStyleSheet(
            f"QFrame#logHeaderBar {{ background: transparent; border: none; border-bottom: 1px solid {line}; }}"
        )
        self.icon.setPixmap(glyph_icon("log", Theme.NODE_TEXT_DIM, 14).pixmap(14, 14))
        self.header.setStyleSheet(f"color: {Theme.NODE_TEXT_DIM.name()}; font-weight: 700; font-size: 11px;")
        self.counter.setStyleSheet(f"color: {Theme.LOG_ERROR.name()}; font-size: 11px; font-weight: 600;")
        qss = ghost_button_qss(radius=4, padding="0")
        for button in (self.btn_clear, self.btn_hide):
            button.setStyleSheet(qss)
            refresh_button_icon(button, Theme.NODE_TEXT_DIM, 13)
        self.console.setStyleSheet(f"""
            QTextEdit {{
                background: {Theme.CONSOLE_BG.name()}; color: {Theme.CONSOLE_TEXT.name()};
                font-family: "Cascadia Mono", Consolas, monospace; font-size: 12px;
                padding: 8px 12px; border: none; border-radius: 0px;
                selection-background-color: {Theme.UI_HIGHLIGHT};
            }}
        """)


# ----------------------------------------------------------------------
# Flat bottom status bar
# ----------------------------------------------------------------------
class StatusDot(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(10, 10)
        self.color = QColor("#888888")
        self.pulse = False
        self._phase = 0

    def set_state(self, color, pulse):
        self.color = QColor(color)
        self.pulse = pulse
        self.update()

    def tick(self):
        if self.pulse:
            self._phase = (self._phase + 1) % 8
            self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.pulse:
            halo = QColor(self.color)
            halo.setAlpha(45 + 20 * abs(4 - self._phase))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(QRectF(0, 0, 10, 10))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.color)
        painter.drawEllipse(QPointF(5, 5), 3.0, 3.0)


class StatusStrip(QFrame):
    log_toggled = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statusStrip")
        self.setFixedHeight(26)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(10)
        self.dot = StatusDot()
        self.state = QLabel("就绪")
        self.counts = QLabel("")
        self.path = QLabel("")
        self.path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.hints = QLabel("F5 运行 · Shift+F5 停止 · Ctrl+S 保存 · Ctrl+K 节点库")
        self.btn_log = QPushButton("日志")
        self.btn_log.setToolTip("显示 / 隐藏运行日志 (Ctrl+J)")
        self.btn_log.setProperty("aegis_icon", "log")
        self.btn_log.setCheckable(True)
        self.btn_log.setChecked(True)
        self.btn_log.setFixedHeight(20)
        self.btn_log.setIconSize(QSize(12, 12))
        self.btn_log.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_log.clicked.connect(self.log_toggled)
        layout.addWidget(self.dot)
        layout.addWidget(self.state)
        layout.addWidget(self._sep())
        layout.addWidget(self.counts)
        layout.addWidget(self._sep())
        layout.addWidget(self.path, 1)
        layout.addWidget(self.hints)
        layout.addWidget(self.btn_log)

    def _sep(self):
        sep = QFrame()
        sep.setObjectName("statusSep")
        sep.setFixedSize(1, 11)
        return sep

    def apply_theme(self):
        muted = Theme.NODE_TEXT_DIM.name()
        line = Theme.hairline()
        self.setStyleSheet(f"""
            QFrame#statusStrip {{
                background: {Theme.panel_surface().name()};
                border: none; border-top: 1px solid {line};
            }}
            QLabel {{ color: {muted}; font-size: 11px; }}
            QFrame#statusSep {{ background: {line}; border: none; }}
        """)
        self.state.setStyleSheet(f"color: {Theme.NODE_TEXT.name()}; font-size: 11px; font-weight: 600;")
        self.btn_log.setStyleSheet(ghost_button_qss(radius=4, padding="0 6px") + "QPushButton { font-size: 11px; }")
        refresh_button_icon(self.btn_log, Theme.NODE_TEXT_DIM, 12)
