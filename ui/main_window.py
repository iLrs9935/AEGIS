from .i18n import (
    QLabel,
    QMenu,
    QPushButton,
    language,
    set_language,
    tr,
)
# ui/main_window.py
import glob
import json
import os
import shutil
import sys
from datetime import datetime

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QActionGroup, QColor, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QToolButton,
    QVBoxLayout,
)

from core.engine import DAGEngine
from core.event_bus import bus
from core.security import PermissionDenied
from core.workflow import migrate_click_modes, validate_document, vision_router_config
from nodes import NODE_REGISTRY

from .graph_items import EdgeItem, GroupItem, NodeItem
from .graph_view import AEGISScene, AEGISView
from .material import FrostedPanel
from .node_inspector import NodeInspector
from .theme import Theme
from .workbench import (
    CanvasOverlay,
    CanvasQuickBar,
    EmptyCanvasHint,
    L,
    LogPanel,
    QuickNodePopup,
    SidePanel,
    StatusStrip,
    ghost_button_qss,
    glyph_icon,
    make_icon_button,
    outline_button_qss,
    refresh_button_icon,
)

try:
    from functions.func_actions import stop_event
except ImportError:
    stop_event = None


class MainWindow(QMainWindow):
    EDGE_STYLE_LABELS = {
        "曲线": "curve",
        "直角线": "orthogonal",
        "电路板连接": "circuit",
    }

    def __init__(self, init_file=None, autorun=False):
        super().__init__()
        self.setWindowTitle(tr("AEGIS 3.0.2 - 战术指挥终端"))
        self.resize(1460, 920)

        self.engine = DAGEngine()
        self.current_workflow_path = None
        self.workflow_source = "local"
        self.workflow_meta = {}
        self.workflow_notices = []
        self.current_theme_name = Theme.load_global_theme()
        self.edge_style = Theme.load_global_edge_style()
        self._inspector_width = 340
        self._sidebar_width = 248
        self._log_height = 190
        self._pending_workflow_switch = None
        self._run_state = "idle"  # idle | running | success | failed | stopped

        # ================= 修复：智能判断运行环境 =================
        if getattr(sys, "frozen", False):
            # 如果是打包后的 exe 运行，根目录就是 exe 所在的目录
            base_dir = os.path.dirname(sys.executable)
        else:
            # 如果是 python 脚本运行，根目录就是当前文件所在目录的上一级
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

        self.workflow_dir = os.path.join(base_dir, "workflows")
        os.makedirs(self.workflow_dir, exist_ok=True)
        if getattr(sys, "frozen", False):
            # PyInstaller 6 把 datas 放在 _MEIPASS/_internal。首次运行只
            # 补齐缺失模板，绝不覆盖用户已经修改过的同名工作流。
            bundled_workflow_dir = os.path.join(
                getattr(sys, "_MEIPASS", base_dir), "workflows"
            )
        else:
            bundled_workflow_dir = os.path.join(base_dir, "examples", "workflows")
        if os.path.isdir(bundled_workflow_dir):
            for bundled_path in glob.glob(os.path.join(bundled_workflow_dir, "*.json")):
                target_path = os.path.join(self.workflow_dir, os.path.basename(bundled_path))
                if not os.path.exists(target_path):
                    shutil.copy2(bundled_path, target_path)
        # ==========================================================

        self.init_ui()
        bus.log_emitted.connect(self.append_log)
        bus.blueprint_jump_requested.connect(self.handle_blueprint_jump)
        bus.run_blueprint_jump_requested.connect(self._on_run_blueprint_jump)
        bus.dag_completed.connect(self._on_dag_completed)
        bus.run_dag_completed.connect(self._on_run_dag_completed)
        bus.run_node_status_changed.connect(self._on_run_node_status_changed)

        # 处理启动传参（如果传入的是相对路径，需要将其转换为绝对路径）
        if init_file:
            if not os.path.isabs(init_file):
                init_file = os.path.join(base_dir, init_file)

            if os.path.exists(init_file):
                QTimer.singleShot(
                    500, lambda: self._handle_auto_start(init_file, autorun)
                )

    def init_ui(self):
        main_widget = FrostedPanel(backdrop=True)
        self.main_widget = main_widget
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ================= 顶部扁平工具栏 =================
        toolbar = QFrame()
        toolbar.setObjectName("topToolbar")
        self.toolbar = toolbar
        toolbar.setFixedHeight(44)
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(10, 0, 10, 0)
        tb_layout.setSpacing(6)

        self.btn_toggle_side = make_icon_button("sidebar", "切换侧边栏 (Ctrl+B)", 30)
        self.btn_toggle_side.setCheckable(True)
        self.btn_toggle_side.setChecked(True)
        self.btn_toggle_side.clicked.connect(self.toggle_sidebar)

        self.wordmark = QLabel("AEGIS")
        self.version_pill = QLabel("3.0")
        self.version_pill.setObjectName("versionPill")

        self.toolbar_sep_left = QLabel("/")
        self.toolbar_sep_left.setObjectName("toolbarSlash")

        self.workflow_name_label = QLabel("空白图纸")
        self.dirty_dot = QLabel("●")
        self.dirty_dot.setToolTip("有未保存的更改")
        self.dirty_dot.hide()

        self.toolbar_sep_actions = QFrame()
        self.toolbar_sep_actions.setObjectName("toolbarSep")
        self.toolbar_sep_actions.setFixedSize(1, 16)

        self.btn_save = make_icon_button("save", "保存工作流 (Ctrl+S)", 28)
        self.btn_undo = make_icon_button("undo", "撤销 (Ctrl+Z)", 28)
        self.btn_redo = make_icon_button("redo", "重做 (Ctrl+Y)", 28)
        self.btn_save.clicked.connect(lambda: self.save_graph_to_json())

        # Direct flat Run / Stop controls (no outer capsule box)
        btn_run = QPushButton("运行")
        self.btn_run = btn_run
        btn_run.setProperty("aegis_icon", "run")
        btn_run.setIconSize(QSize(12, 12))
        btn_run.setToolTip("运行工作流 (F5)")
        btn_run.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_run.clicked.connect(self.compile_and_run_dag)

        btn_stop = QPushButton("停止")
        self.btn_stop = btn_stop
        btn_stop.setProperty("aegis_icon", "stop")
        btn_stop.setIconSize(QSize(11, 11))
        btn_stop.setToolTip("停止工作流 (Shift+F5)")
        btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_stop.clicked.connect(self.stop_dag)

        # Settings menu
        self.settings_button = QToolButton()
        self.settings_button.setText(tr("设置"))
        self.settings_button.setToolTip(tr("画布设置"))
        self.settings_button.setProperty("aegis_icon", "settings")
        self.settings_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.settings_button.setIconSize(QSize(14, 14))
        self.settings_button.setFixedHeight(30)
        self.settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        self.settings_menu = QMenu(self.settings_button)
        theme_menu = self.settings_menu.addMenu("🎨 换皮肤")
        self.theme_action_group = QActionGroup(self)
        self.theme_action_group.setExclusive(True)
        self.theme_actions = {}
        for theme_name in Theme.PRESETS:
            action = theme_menu.addAction(theme_name)
            action.setCheckable(True)
            action.triggered.connect(
                lambda checked=False, name=theme_name: self.on_theme_changed(name)
            )
            self.theme_action_group.addAction(action)
            self.theme_actions[theme_name] = action

        edge_menu = self.settings_menu.addMenu("〽 换连接线")
        self.edge_action_group = QActionGroup(self)
        self.edge_action_group.setExclusive(True)
        self.edge_actions = {}
        for label, style in self.EDGE_STYLE_LABELS.items():
            action = edge_menu.addAction(label)
            action.setCheckable(True)
            action.triggered.connect(
                lambda checked=False, value=style: self.on_edge_style_changed(value)
            )
            self.edge_action_group.addAction(action)
            self.edge_actions[style] = action

        self.background_menu = self.settings_menu.addMenu("🖼️ 画布背景")
        self.load_background_action = self.background_menu.addAction("📂 载入背景图...")
        self.load_background_action.triggered.connect(
            lambda: self.view._load_background_image()
        )
        self.opacity_background_action = self.background_menu.addAction(
            "🎛️ 调整透明度..."
        )
        self.opacity_background_action.triggered.connect(
            lambda: self.view._adjust_background_opacity()
        )
        self.clear_background_action = self.background_menu.addAction("🗑️ 移除背景")
        self.clear_background_action.triggered.connect(
            lambda: self.view._clear_background_image()
        )
        self.settings_button.setMenu(self.settings_menu)
        self._refresh_settings_checks()

        # Language switcher
        self.language_button = QToolButton()
        self.language_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.language_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.language_button.setProperty("aegis_icon", "globe")
        self.language_button.setIconSize(QSize(14, 14))
        self.language_button.setText("EN" if language() == "en" else "中文")
        self.language_button.setFixedHeight(30)
        self.language_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.language_button.setToolTip("Language / 语言")
        self.language_menu = QMenu(self.language_button)
        for code, label in (("en", "English"), ("zh", "简体中文")):
            action = self.language_menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(language() == code)
            action.triggered.connect(
                lambda checked=False, value=code: self.set_ui_language(value)
            )
        self.language_button.setMenu(self.language_menu)

        tb_layout.addWidget(self.btn_toggle_side)
        tb_layout.addWidget(self.wordmark)
        tb_layout.addWidget(self.version_pill)
        tb_layout.addWidget(self.toolbar_sep_left)
        tb_layout.addWidget(self.workflow_name_label)
        tb_layout.addWidget(self.dirty_dot)
        tb_layout.addWidget(self.toolbar_sep_actions)
        tb_layout.addWidget(self.btn_save)
        tb_layout.addWidget(self.btn_undo)
        tb_layout.addWidget(self.btn_redo)
        tb_layout.addStretch(1)
        tb_layout.addWidget(btn_run)
        tb_layout.addWidget(btn_stop)
        tb_layout.addStretch(1)
        tb_layout.addWidget(self.language_button)
        tb_layout.addWidget(self.settings_button)
        layout.addWidget(toolbar)

        # ================= 核心工作区 (1px 极细分割线) =================
        self.main_h_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_h_splitter.setHandleWidth(1)

        # Left workbench panel (Workflows + Node Library)
        self.sidebar_widget = SidePanel(NODE_REGISTRY)
        self.sidebar_header = self.sidebar_widget.tab_workflows
        self.workflow_list = self.sidebar_widget.workflow_list
        self.workflow_list.itemDoubleClicked.connect(self._on_workflow_double_clicked)
        self.workflow_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.workflow_list.customContextMenuRequested.connect(
            self.show_workflow_context_menu
        )
        self.sidebar_widget.new_requested.connect(
            lambda: self._request_workflow_switch(None, autorun=False)
        )
        self.sidebar_widget.import_requested.connect(self.import_workflow_dialog)
        self.sidebar_widget.library.node_requested.connect(self._spawn_node_from_palette)
        self.main_h_splitter.addWidget(self.sidebar_widget)

        # Center stack (Canvas + Collapsible Log Panel)
        self.right_v_splitter = QSplitter(Qt.Orientation.Vertical)
        self.right_v_splitter.setHandleWidth(1)
        self.scene = AEGISScene(edge_style=self.edge_style)
        self.view = AEGISView(self.scene)
        self.btn_undo.clicked.connect(self.view.undo)
        self.btn_redo.clicked.connect(self.view.redo)
        self.view.history_changed.connect(self._on_history_changed)
        self.view.graph_modified.connect(self._update_workspace_indicators)

        self.canvas_quick_bar = CanvasQuickBar(self.view)
        self.canvas_quick_bar.add_node_requested.connect(self.open_quick_node_palette)
        self.canvas_quick_bar.group_requested.connect(self.view.create_group_from_selection)

        self.canvas_overlay = CanvasOverlay(self.view)

        self.empty_canvas_hint = EmptyCanvasHint(self.view)
        self.empty_canvas_hint.add_node_requested.connect(self.open_quick_node_palette)
        self.empty_canvas_hint.import_requested.connect(self.import_workflow_dialog)

        self.right_v_splitter.addWidget(self.view)

        self.log_panel = LogPanel()
        self.console = self.log_panel.console
        self.log_header = self.log_panel.header
        self.log_panel.hide_requested.connect(self.toggle_log_panel)
        self.right_v_splitter.addWidget(self.log_panel)

        self.right_v_splitter.setSizes([680, 190])
        self.main_h_splitter.addWidget(self.right_v_splitter)

        # Right inspector panel
        self.inspector = NodeInspector()
        self.inspector.close_requested.connect(self._dismiss_inspector)
        self.main_h_splitter.addWidget(self.inspector)
        self.main_h_splitter.setStretchFactor(0, 0)
        self.main_h_splitter.setStretchFactor(1, 1)
        self.main_h_splitter.setStretchFactor(2, 0)
        self.inspector.hide()
        self.main_h_splitter.setSizes([self._sidebar_width, 1200, 0])

        self.scene.selectionChanged.connect(self._on_scene_selection_changed)
        self.scene.wiring_changed.connect(self.inspector.refresh_wiring)
        self.scene.wiring_changed.connect(self._update_workspace_indicators)
        layout.addWidget(self.main_h_splitter, 1)

        # Bottom slim status strip
        self.status_strip = StatusStrip()
        self.status_strip.log_toggled.connect(self.toggle_log_panel)
        layout.addWidget(self.status_strip)

        # Spotlight-style quick node palette floating over workspace
        self.quick_palette = QuickNodePopup(NODE_REGISTRY, main_widget)
        self.quick_palette.node_chosen.connect(self._spawn_node_from_palette)

        # Pulse timer for running indicator dot
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(180)
        self._pulse_timer.timeout.connect(self.status_strip.dot.tick)

        self.refresh_workflow_list()
        self._setup_shortcuts()
        self._on_history_changed(self.view.can_undo(), self.view.can_redo())
        self.apply_theme_styles()
        self._update_run_state("idle")
        self._update_workspace_indicators()

    def set_ui_language(self, chosen, persist=True):
        """Switch presentation in place, preserving the graph and undo history."""
        set_language(chosen, persist=persist)
        self.setWindowTitle(tr("AEGIS 3.0.2 - 战术指挥终端"))
        self.settings_button.setText(tr("设置"))
        self.settings_button.setToolTip(tr("画布设置"))
        self.language_button.setText("EN" if chosen == "en" else "中文")
        for action, code in zip(self.language_menu.actions(), ("en", "zh")):
            action.setChecked(chosen == code)
        self.sidebar_widget.retranslate()
        self.log_panel.retranslate()
        node = self.inspector.current_node
        if node:
            self.inspector._displayed_node_name = tr(node.name)
            self.inspector.title.setText(self.inspector._displayed_node_name)
            self.inspector.refresh_node_state()
        else:
            self.inspector.title.setText(tr("未选择节点"))
        for item in self.scene.items():
            if isinstance(item, NodeItem):
                item._refresh_port_hover_labels()
        self.scene.refresh_feedback()
        self.scene.update()
        self.view.viewport().update()
        self._update_run_state(self._run_state)
        self._update_workspace_indicators()

    def apply_theme_styles(self):
        text = Theme.NODE_TEXT.name()
        muted = Theme.NODE_TEXT_DIM.name()
        line = Theme.hairline()

        self.setStyleSheet(Theme.app_stylesheet())

        self.toolbar.setStyleSheet(f"""
            QFrame#topToolbar {{
                background: {Theme.panel_surface().name()};
                border: none;
                border-bottom: 1px solid {line};
            }}
        """)

        self.wordmark.setStyleSheet(
            f"color: {text}; font-size: 14px; font-weight: 800; letter-spacing: 2.5px; padding-left: 2px;"
        )
        self.version_pill.setStyleSheet(
            f"color: {muted}; font-size: 11px; font-weight: 600;"
        )
        self.toolbar_sep_left.setStyleSheet(
            f"color: {muted}; font-size: 13px; padding: 0 2px;"
        )
        self.toolbar_sep_actions.setStyleSheet(f"background: {line}; border: none;")

        self.workflow_name_label.setStyleSheet(
            f"color: {text}; font-size: 12px; font-weight: 600;"
        )
        self.dirty_dot.setStyleSheet(
            f"color: {Theme.LOG_WARN.name()}; font-size: 9px; font-weight: 800;"
        )

        icon_qss = ghost_button_qss(radius=5, padding="0")
        for button in (self.btn_toggle_side, self.btn_save, self.btn_undo, self.btn_redo):
            button.setStyleSheet(icon_qss)
            refresh_button_icon(button, Theme.NODE_TEXT, 14)

        for button in (self.language_button, self.settings_button):
            button.setStyleSheet(
                ghost_button_qss(radius=5, padding="0 8px")
                + "QToolButton { font-size: 12px; }"
            )
            refresh_button_icon(button, Theme.NODE_TEXT_DIM, 14)

        self._style_transport_buttons()

        for menu in (self.settings_menu, self.language_menu):
            menu.setStyleSheet(Theme.menu_stylesheet())

        self.sidebar_widget.apply_theme()
        self.log_panel.apply_theme()
        self.canvas_quick_bar.apply_theme()
        self.canvas_overlay.apply_theme()
        self.empty_canvas_hint.apply_theme()
        self.quick_palette.apply_theme()
        self.status_strip.apply_theme()

        self.view.setStyleSheet(f"""
            QGraphicsView {{
                background: {Theme.SCENE_BG.name()}; border: none;
                border-radius: 0px; padding: 0px; outline: none;
            }}
        """)
        self.scene.setBackgroundBrush(Theme.SCENE_BG)
        self.inspector.apply_theme()
        self._update_run_state(self._run_state)

    def _style_transport_buttons(self):
        running = self._run_state == "running"
        run_color = QColor(Theme.RUN_BG)
        stop_color = QColor(Theme.STOP_BG)
        run_fg = Theme.text_on_color(run_color).name()
        stop_fg = Theme.text_on_color(stop_color).name()

        run_bg = Theme.rgba(run_color, 130) if running else run_color.name()
        self.btn_run.setStyleSheet(f"""
            QPushButton {{
                background: {run_bg}; color: {run_fg};
                border: none; border-radius: 5px;
                padding: 0 14px; min-width: 60px; min-height: 28px;
                font-size: 12px; font-weight: 700;
            }}
            QPushButton:hover {{ background: {run_color.lighter(108).name()}; }}
            QPushButton:pressed {{ background: {run_color.darker(108).name()}; }}
        """)
        refresh_button_icon(self.btn_run, run_fg, 12)

        if running:
            stop_bg = stop_color.name()
            stop_text = stop_fg
            stop_icon_color = stop_fg
        else:
            stop_bg = Theme.subtle_fill(12)
            stop_text = Theme.NODE_TEXT.name()
            stop_icon_color = stop_color.name()

        self.btn_stop.setStyleSheet(f"""
            QPushButton {{
                background: {stop_bg}; color: {stop_text};
                border: none; border-radius: 5px;
                padding: 0 12px; min-width: 56px; min-height: 28px;
                font-size: 12px; font-weight: 600;
            }}
            QPushButton:hover {{
                background: {Theme.rgba(stop_color, 44 if not running else 235)};
            }}
            QPushButton:pressed {{ background: {stop_color.name()}; color: {stop_fg}; }}
        """)
        refresh_button_icon(self.btn_stop, stop_icon_color, 11)

    def _update_run_state(self, state):
        self._run_state = state
        mapping = {
            "idle": ("就绪", Theme.STATUS_SUCCESS, False),
            "running": ("运行中", Theme.STATUS_RUNNING, True),
            "success": ("执行完成", Theme.STATUS_SUCCESS, False),
            "failed": ("执行失败", Theme.STATUS_FAILED, False),
            "stopped": ("已停止", Theme.STATUS_SKIPPED, False),
        }
        label, color, pulsing = mapping.get(state, mapping["idle"])
        self.status_strip.state.setText(label)
        self.status_strip.dot.set_state(color, pulsing)
        if pulsing:
            if not self._pulse_timer.isActive():
                self._pulse_timer.start()
        else:
            self._pulse_timer.stop()
        self._style_transport_buttons()

    def _update_workspace_indicators(self):
        node_count = 0
        group_count = 0
        for item in self.scene.items():
            if isinstance(item, NodeItem):
                node_count += 1
            elif isinstance(item, GroupItem):
                group_count += 1
        edge_count = len(self.scene.connections)

        self.empty_canvas_hint.setVisible(node_count == 0 and group_count == 0)
        if self.empty_canvas_hint.isVisible():
            self.empty_canvas_hint.reposition()

        if language() == "en":
            n_lbl = "node" if node_count == 1 else "nodes"
            e_lbl = "edge" if edge_count == 1 else "edges"
            self.status_strip.counts.setText(f"{node_count} {n_lbl} · {edge_count} {e_lbl}")
        else:
            self.status_strip.counts.setText(f"{node_count} 节点 · {edge_count} 连线")

        if self.current_workflow_path:
            name = os.path.basename(self.current_workflow_path)
            self.workflow_name_label.setText(name)
            self.status_strip.path.setText(name)
            self.status_strip.path.setToolTip(self.current_workflow_path)
            self.sidebar_widget.set_active_workflow(name)
        else:
            self.workflow_name_label.setText("空白图纸")
            self.status_strip.path.setText(tr("空白图纸"))
            self.status_strip.path.setToolTip("")
            self.sidebar_widget.set_active_workflow(None)

        self.dirty_dot.setVisible(self.view.is_modified())

    def _on_history_changed(self, can_undo, can_redo):
        self.btn_undo.setEnabled(bool(can_undo))
        self.btn_redo.setEnabled(bool(can_redo))
        refresh_button_icon(
            self.btn_undo, Theme.NODE_TEXT if can_undo else Theme.DISABLED_TEXT, 15
        )
        refresh_button_icon(
            self.btn_redo, Theme.NODE_TEXT if can_redo else Theme.DISABLED_TEXT, 15
        )

    def on_theme_changed(self, theme_name):
        """设置菜单切换皮肤时，热更新整个编辑器。"""
        Theme.switch_theme(theme_name)
        self.current_theme_name = theme_name
        self._refresh_settings_checks()
        self.apply_theme_styles()

        for item in self.scene.items():
            if isinstance(item, NodeItem) and item.widget:
                item.widget.apply_theme()
            elif isinstance(item, GroupItem):
                item.apply_theme()

        self.view.viewport().update()

        bus.log_emitted.emit(
            "INFO", "System", f"🎨 视网膜神经接入：已切换至【{theme_name}】终端皮肤"
        )

    def on_edge_style_changed(self, edge_style):
        if edge_style not in Theme.EDGE_STYLES:
            edge_style = "curve"
        self.edge_style = edge_style
        self.scene.edge_style = edge_style
        Theme.save_global_edge_style(edge_style)
        for item in self.scene.items():
            if isinstance(item, EdgeItem):
                item.set_style(edge_style)
        self._refresh_settings_checks()
        self.view.viewport().update()
        label = next(
            (
                name
                for name, value in self.EDGE_STYLE_LABELS.items()
                if value == edge_style
            ),
            "曲线",
        )
        bus.log_emitted.emit("INFO", "UI", f"〽 连接线已切换为：{label}")

    def _refresh_settings_checks(self):
        for name, action in getattr(self, "theme_actions", {}).items():
            action.setChecked(name == self.current_theme_name)
        for style, action in getattr(self, "edge_actions", {}).items():
            action.setChecked(style == self.edge_style)

    def _setup_shortcuts(self):
        """统一配置系统的全局快捷键"""
        self.shortcuts = []

        def register(sequence, callback):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(callback)
            self.shortcuts.append(shortcut)

        register("Ctrl+S", self.save_graph_to_json)
        register("Ctrl+N", lambda: self._request_workflow_switch(None, autorun=False))
        register("Ctrl+O", self.import_workflow_dialog)
        register("Ctrl+K", self.open_quick_node_palette)
        register("F5", self.compile_and_run_dag)
        register("Shift+F5", self.stop_dag)
        register("Ctrl+B", self.toggle_sidebar)
        register("Ctrl+J", self.toggle_log_panel)
        register("Ctrl+0", self.view.fit_to_content)
        register("Ctrl+1", lambda: self.view.set_zoom(1.0))
        register("Ctrl+=", self.view.zoom_in)
        register("Ctrl++", self.view.zoom_in)
        register("Ctrl+-", self.view.zoom_out)

    # ================= 动作逻辑 =================
    def open_quick_node_palette(self):
        self.quick_palette.open_popup()

    def _spawn_node_from_palette(self, node_name):
        self.view.add_node_at_center(node_name)
        self._update_workspace_indicators()

    def toggle_sidebar(self):
        if not self.sidebar_widget.isHidden():
            sizes = self.main_h_splitter.sizes()
            if sizes[0] > 0:
                self._sidebar_width = sizes[0]
            self.sidebar_widget.hide()
            self.btn_toggle_side.setChecked(False)
        else:
            self.sidebar_widget.show()
            sizes = self.main_h_splitter.sizes()
            inspector_width = 0 if self.inspector.isHidden() else self._inspector_width
            self.main_h_splitter.setSizes(
                [
                    self._sidebar_width,
                    max(300, sum(sizes) - self._sidebar_width - inspector_width),
                    inspector_width,
                ]
            )
            self.btn_toggle_side.setChecked(True)

    def toggle_log_panel(self):
        if not self.log_panel.isHidden():
            sizes = self.right_v_splitter.sizes()
            if len(sizes) > 1 and sizes[1] > 40:
                self._log_height = sizes[1]
            self.log_panel.hide()
            self.status_strip.btn_log.setChecked(False)
        else:
            self.log_panel.show()
            total = max(sum(self.right_v_splitter.sizes()), self.right_v_splitter.height())
            self.right_v_splitter.setSizes(
                [max(240, total - self._log_height), self._log_height]
            )
            self.status_strip.btn_log.setChecked(True)

    def _dismiss_inspector(self):
        self.scene.clearSelection()
        self._set_inspector_visible(False)

    def _set_inspector_visible(self, visible):
        sizes = self.main_h_splitter.sizes()
        left_width = 0 if self.sidebar_widget.isHidden() else max(200, sizes[0])
        total_width = max(sum(sizes), self.main_h_splitter.width())
        if visible:
            if not self.inspector.isHidden():
                return
            self.inspector.show()
            center_width = max(
                300, total_width - left_width - self._inspector_width
            )
            self.main_h_splitter.setSizes(
                [left_width, center_width, self._inspector_width]
            )
        else:
            if self.inspector.isHidden():
                return
            if sizes[2] > 0:
                self._inspector_width = sizes[2]
            self.inspector.hide()
            self.main_h_splitter.setSizes(
                [left_width, max(300, total_width - left_width), 0]
            )

    def _on_scene_selection_changed(self):
        selected = self.scene.selectedItems()
        selected_nodes = [item for item in selected if isinstance(item, NodeItem)]
        self.canvas_quick_bar.set_group_visible(len(selected_nodes) >= 2)
        if len(selected) == 1 and isinstance(selected[0], NodeItem):
            self._set_inspector_visible(True)
            self.inspector.show_node(selected[0])
        else:
            self.inspector.show_empty()
            self._set_inspector_visible(False)

    def _on_run_node_status_changed(self, run_id, node_id, _status, _result):
        if run_id != self.engine.run_id:
            return
        if self.inspector.current_node and self.inspector.current_node.id == node_id:
            self.inspector.refresh_node_state()

    def refresh_workflow_list(self):
        self.workflow_list.clear()
        files = glob.glob(os.path.join(self.workflow_dir, "*.json"))
        for f in sorted(files):
            self.workflow_list.addItem(os.path.basename(f))
        self.sidebar_widget.refresh_workflow_item_styles()
        self.sidebar_widget.filter_workflows()

    def _on_workflow_double_clicked(self, item):
        self._request_workflow_switch(
            os.path.join(self.workflow_dir, item.text()), autorun=False
        )

    def import_workflow_dialog(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, tr("导入外部图纸"), tr(""), "JSON (*.json)"
        )
        if file_path:
            target = os.path.join(self.workflow_dir, os.path.basename(file_path))
            if os.path.abspath(file_path) != os.path.abspath(target):
                shutil.copy(file_path, target)
            self.refresh_workflow_list()
            self._request_workflow_switch(target, autorun=False)
            bus.log_emitted.emit(
                "SUCCESS",
                "System",
                f"📥 已导入并加载: {os.path.basename(file_path)}",
            )

    # ================= 强大的右键上下文菜单 =================
    def show_workflow_context_menu(self, pos):
        item = self.workflow_list.itemAt(pos)
        menu = QMenu(self)
        menu.setStyleSheet(Theme.menu_stylesheet())

        action_new = menu.addAction("📄 新建空白图纸")
        action_save = menu.addAction("💾 保存当前图纸")
        menu.addSeparator()
        action_import = menu.addAction("📥 导入外部图纸")

        if item:
            action_export = menu.addAction("📤 导出该图纸")
            menu.addSeparator()
            action_delete = menu.addAction("🗑️ 删除该图纸")
        else:
            action_export, action_delete = None, None

        action = menu.exec(self.workflow_list.mapToGlobal(pos))

        if action == action_new:
            self._request_workflow_switch(None, autorun=False)
        elif action == action_save:
            if item:
                self.save_graph_to_json(os.path.join(self.workflow_dir, item.text()))
            else:
                self.save_graph_to_json()
        elif action == action_import:
            self.import_workflow_dialog()
        elif action == action_export and action_export:
            source = os.path.join(self.workflow_dir, item.text())
            target, _ = QFileDialog.getSaveFileName(
                self, tr("导出至..."), tr(item.text()), "JSON (*.json)"
            )
            if target:
                shutil.copy(source, target)
                bus.log_emitted.emit("SUCCESS", "System", f"📤 图纸已导出至: {target}")
        elif action == action_delete and action_delete:
            reply = QMessageBox.question(
                self,
                tr("危险操作"),
                tr(f"确定要永久删除 {item.text()} 吗？"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                deleted_path = os.path.abspath(
                    os.path.join(self.workflow_dir, item.text())
                )
                os.remove(deleted_path)
                if self.current_workflow_path == deleted_path:
                    self.current_workflow_path = None
                self.refresh_workflow_list()
                self._update_workspace_indicators()
                bus.log_emitted.emit("WARN", "System", f"🗑️ 已删除图纸: {item.text()}")

    # ================= 序列化 =================
    def save_graph_to_json(self, target_path=None):
        if target_path is None:
            target_path = self.current_workflow_path
        if not target_path:
            target_path, _ = QFileDialog.getSaveFileName(
                self, tr("保存为"), tr(self.workflow_dir), "JSON (*.json)"
            )
        if not target_path:
            return

        # 加入 meta 基因序列，记录当前终端皮肤
        data = {
            "meta": {
                **self.workflow_meta,
                "source": self.workflow_source,
                "click_mode_version": 1,
                "theme": self.current_theme_name,
                "edge_style": self.edge_style,
            },
            "nodes": [],
            "groups": [],
            "edges": [],
        }
        for item in self.scene.items():
            if isinstance(item, NodeItem):
                data["nodes"].append(
                    {
                        "id": item.id,
                        "type": getattr(item, "node_type", item.name),
                        "name": item.name,
                        "category": getattr(item, "category", "General"),
                        "display_mode": getattr(item, "display_mode", "standard"),
                        "x": item.pos().x(),
                        "y": item.pos().y(),
                        "w": item.width,
                        "h": item.height,
                        "_expanded_height": item._expanded_height,
                        "config": item.get_config(),
                        "signal_config": item.get_signal_config(),
                        "is_disabled": item.is_disabled,
                        "is_collapsed": getattr(item, "is_collapsed", False),
                    }
                )
            elif isinstance(item, GroupItem):
                data["groups"].append(
                    {
                        "id": item.id,
                        "name": item.name,
                        "x": item.pos().x(),
                        "y": item.pos().y(),
                        "w": item.width,
                        "h": item._expanded_height,
                        "is_disabled": not item.toggle_cb.isChecked(),
                        "is_collapsed": getattr(item, "is_collapsed", False),
                        "is_locked": getattr(item, "is_locked", False),
                        "color": item.get_group_color(),
                        "member_ids": [
                            node.id
                            for node in getattr(item, "contained_nodes", [])
                            if isinstance(node, NodeItem)
                            and node.scene() is self.scene
                        ],
                    }
                )

        data["edges"] = [self.scene.serialize_edge(conn) for conn in self.scene.connections]

        try:
            with open(target_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
            self.current_workflow_path = os.path.abspath(target_path)
            self.view.mark_saved()
            bus.log_emitted.emit(
                "SUCCESS", "System", f"💾 图纸已保存: {os.path.basename(target_path)}"
            )
            self.refresh_workflow_list()
            self._update_workspace_indicators()
        except Exception as e:
            bus.log_emitted.emit("ERROR", "System", f"保存失败: {e}")

    def load_graph_from_json(self, file_path):
        if self.engine.is_running:
            bus.log_emitted.emit("ERROR", "Security", "Cannot replace a running workflow")
            return False
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            validate_document(data, NODE_REGISTRY)
        except Exception as e:
            bus.log_emitted.emit("ERROR", "System", f"读取失败: {e}")
            return False

        data, self.workflow_notices = migrate_click_modes(data)
        for notice in self.workflow_notices:
            bus.log_emitted.emit("WARN", "Migration", notice)
        self.workflow_meta = dict(data.get("meta", {}))
        # A file cannot grant itself local trust or deserialize permissions.
        self.workflow_source = "ai" if self.workflow_meta.get("source") == "ai" else "external"
        data = self._migrate_legacy_value_workflow(data)

        self.scene.clear()
        self.scene.connections = []
        node_map = {}

        # ================= 蓝图视觉基底还原 =================
        meta = data.get("meta", {})
        saved_theme = meta.get("theme")
        saved_edge_style = meta.get("edge_style")

        if saved_theme and saved_theme in Theme.PRESETS:
            self.on_theme_changed(saved_theme)
        if saved_edge_style in Theme.EDGE_STYLES:
            self.on_edge_style_changed(saved_edge_style)
        # =========================================================

        for g_data in data.get("groups", []):
            self.view._create_group_from_data(g_data)

        for n_data in data.get("nodes", []):
            node = self.view._create_node_from_data(n_data)
            if node:
                node_map[n_data["id"]] = node

        # 逻辑组必须等节点全部恢复后再落实折叠，否则无法记住并隐藏组内节点。
        for item in self.scene.items():
            if isinstance(item, GroupItem):
                self.view._finalize_group_state(item, node_map)

        for edge in data.get("edges", []):
            self.view._create_edge_from_data(edge, node_map)
        self.scene.refresh_feedback()

        bus.log_emitted.emit(
            "SUCCESS", "System", f"📂 工作流加载就绪: {os.path.basename(file_path)}"
        )
        self.current_workflow_path = os.path.abspath(file_path)
        self.view.reset_history()
        self._update_workspace_indicators()
        return True

    @staticmethod
    def _migrate_legacy_value_workflow(data):
        """Insert an explicit router for old two-port vision branches.

        Migration is in-memory. Saving the workflow persists the new,
        single-value representation.
        """
        nodes = list(data.get("nodes", []))
        edges = list(data.get("edges", []))
        known_ids = {str(node.get("id")) for node in nodes}
        migrated_nodes = []
        migrated_edges = list(edges)

        for vision in nodes:
            node_type = vision.get("type", vision.get("name"))
            if node_type != "视觉寻图":
                continue
            vision_id = str(vision.get("id"))
            legacy_edges = [
                edge
                for edge in migrated_edges
                if edge.get("src_id") == vision_id
                and edge.get("src_port") in {"找到目标", "未找到"}
            ]
            if not legacy_edges:
                continue

            router_id = f"legacy-value-router-{vision_id}"
            suffix = 1
            while router_id in known_ids:
                router_id = f"legacy-value-router-{vision_id}-{suffix}"
                suffix += 1
            known_ids.add(router_id)
            router_node = {
                "id": router_id,
                "type": "信号分流器",
                "name": "寻图结果分流",
                "category": "逻辑",
                "display_mode": "standard",
                "x": float(vision.get("x", 0)) + 250,
                "y": float(vision.get("y", 0)),
                "config": vision_router_config(),
                "signal_config": {
                    "outputs": {
                        "找到目标": {"value": ""},
                        "未找到": {"value": ""},
                    },
                    "input": {"type": "object", "required": True},
                },
                "is_disabled": False,
                "is_collapsed": False,
            }
            migrated_nodes.append(router_node)
            for edge in legacy_edges:
                edge["src_id"] = router_id
            migrated_edges.append(
                {
                    "src_id": vision_id,
                    "src_port": "OUT",
                    "tgt_id": router_id,
                    "tgt_port": "IN",
                }
            )

        if migrated_nodes:
            data = dict(data)
            data["nodes"] = nodes + migrated_nodes
            data["edges"] = migrated_edges
        return data

    # ================= 引擎调度 =================
    def _handle_auto_start(self, file_path, autorun):
        self._request_workflow_switch(
            file_path, autorun=autorun, start_delay_ms=3000
        )

    def _request_workflow_switch(
        self, file_path, autorun=False, start_delay_ms=0
    ):
        """切换画布；若旧 DAG 尚未结束，先等待其完成取消。"""
        if file_path and not os.path.isabs(file_path):
            file_path = os.path.join(self.workflow_dir, os.path.basename(file_path))
        if file_path:
            file_path = os.path.abspath(file_path)

        request = (file_path, bool(autorun), max(0, int(start_delay_ms)))
        if self.engine.is_running:
            self._pending_workflow_switch = request
            if stop_event:
                stop_event.set()
            target_name = os.path.basename(file_path) if file_path else "空白图纸"
            bus.log_emitted.emit(
                "WARN",
                "System",
                f"⏳ 正在停止旧工作流，停稳后切换至: {target_name}",
            )
            return False

        self._pending_workflow_switch = None
        return self._apply_workflow_switch(*request)

    def _apply_workflow_switch(self, file_path, autorun, start_delay_ms):
        if file_path:
            if not self.load_graph_from_json(file_path):
                return False
        else:
            self.scene.clear()
            self.scene.connections = []
            self.current_workflow_path = None
            self.workflow_source = "local"
            self.workflow_meta = {}
            self.workflow_notices = []
            self.view.reset_history()
            self.log_panel.clear()
            self._update_workspace_indicators()
            bus.log_emitted.emit("INFO", "System", "✨ 图纸已清空，开启全新部署。")

        if autorun:
            QTimer.singleShot(start_delay_ms, self.compile_and_run_dag)
        return True

    def _on_dag_completed(self, reason, success):
        if self.engine._managed:
            return  # Public completion events are display/legacy notifications.
        self._update_run_state(
            "stopped" if reason == "cancelled" else ("success" if success else "failed")
        )
        self._finish_workflow_switch()

    def _on_run_dag_completed(self, run_id, reason, success):
        if run_id == self.engine.run_id:
            self._update_run_state(
                "stopped" if reason == "cancelled" else ("success" if success else "failed")
            )
            self._finish_workflow_switch()

    def _finish_workflow_switch(self):
        request = self._pending_workflow_switch
        if request is None:
            return
        self._pending_workflow_switch = None
        self._apply_workflow_switch(*request)

    # ================= 蓝图跃迁核心逻辑 =================
    def _on_run_blueprint_jump(self, run_id, file_path):
        if (
            run_id == self.engine.run_id
            and self.engine.is_running
            and not (stop_event and stop_event.is_set())
        ):
            self.handle_blueprint_jump(file_path)

    def handle_blueprint_jump(self, file_path):
        bus.log_emitted.emit("WARN", "System", "🌀 跃迁引擎介入，当前世界线强制收束...")
        self._request_workflow_switch(file_path, autorun=True)

    def compile_and_run_dag(self):
        # Never clear the shared stop flag or replace the live graph while an
        # older worker is still running. This was the cause of overlapping DAGs
        # and duplicate game launches.
        if self.engine.is_running:
            bus.log_emitted.emit(
                "WARN",
                "Engine",
                "⛔ 当前工作流尚未结束：重复点击运行已拦截。如需重跑，请先停止并等待“工作流已完全停止”。",
            )
            return

        if stop_event:
            stop_event.clear()
        bus.log_emitted.emit("INFO", "Engine", "=" * 40)

        nodes_data = {}
        for item in self.scene.items():
            if isinstance(item, NodeItem):
                item.set_exec_status("Idle")
                nodes_data[item.id] = {
                    "name": getattr(item, "node_type", item.name),
                    "config": item.get_config(),
                    "signal_config": item.get_signal_config(),
                    "is_disabled": item.is_disabled,
                }

        edges_data = self.scene.execution_edges()

        try:
            self.engine.load_from_ui(nodes_data, edges_data, source=self.workflow_source)
            review = self.engine.review_execution()
        except ValueError as exc:
            bus.log_emitted.emit("ERROR", "Engine", str(exc))
            self._update_run_state("failed")
            return False
        if review.unknown:
            bus.log_emitted.emit("ERROR", "Security", review.describe())
            self._update_run_state("failed")
            return False
        bus.log_emitted.emit(
            "INFO",
            "Engine",
            f"开始工作流: {self.current_workflow_path}; 节点={len(nodes_data)}, 连线={len(edges_data)}",
        )
        self._update_run_state("running")
        started = self.engine.start_execution()
        if not started and not self.engine.is_running:
            self._update_run_state("failed")
        return started

    def stop_dag(self):
        if stop_event and self.engine.is_running:
            stop_event.set()
            bus.log_emitted.emit("ERROR", "System", "🛑 人工介入：紧急刹车！")
        else:
            bus.log_emitted.emit("INFO", "System", "当前没有正在执行的工作流。")

    def closeEvent(self, event):
        if self.engine.is_running and stop_event:
            stop_event.set()
        self._pulse_timer.stop()
        try:
            bus.run_node_status_changed.disconnect(self._on_run_node_status_changed)
        except (TypeError, RuntimeError):
            pass
        self.scene.clearSelection()
        super().closeEvent(event)

    def append_log(self, level, module, message):
        from html import escape

        colors = {
            "INFO": Theme.LOG_INFO.name(),
            "WARN": Theme.LOG_WARN.name(),
            "ERROR": Theme.LOG_ERROR.name(),
            "SUCCESS": Theme.LOG_SUCCESS.name(),
        }
        color = colors.get(level, Theme.CONSOLE_TEXT.name())
        ts = datetime.now().strftime("%H:%M:%S")
        html_msg = (
            f'<span style="color: {color};"><b>[{ts}] [{escape(tr(module))}]</b> {escape(tr(message))}</span>'
        )

        self.log_panel.note_level(level)
        self.console.append(html_msg)
        self.console.verticalScrollBar().setValue(
            self.console.verticalScrollBar().maximum()
        )
