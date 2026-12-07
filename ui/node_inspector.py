from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .i18n import (
    QCheckBox,
    QComboBox,
    QLabel,
    QLineEdit,
    QPushButton,
    tr,
)
from .material import FrostedPanel
from .node_help import wiring_note
from .theme import Theme
from .workbench import (
    ghost_button_qss,
    make_icon_button,
    outline_button_qss,
    refresh_button_icon,
)


class NodeInspector(FrostedPanel):
    """Flat right-side configuration inspector separated by 1px hairlines."""

    close_requested = pyqtSignal()

    MODE_LABELS = {
        "纯图标": "icon",
        "标准卡片": "standard",
    }
    MODE_NAMES = {value: key for key, value in MODE_LABELS.items()}
    VALUE_TYPE_LABELS = {
        "任意值": "any",
        "布尔值": "boolean",
        "数字": "number",
        "文本": "string",
        "对象": "object",
        "数组": "array",
        "空值": "null",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_node = None
        self._active_form = None
        self._loading_signal_controls = False
        self.setMinimumWidth(290)
        self.setMaximumWidth(460)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Flat Header section ----
        self.header = QFrame()
        self.header.setObjectName("inspectorHeader")
        header_layout = QVBoxLayout(self.header)
        header_layout.setContentsMargins(16, 12, 12, 12)
        header_layout.setSpacing(8)

        eyebrow_row = QHBoxLayout()
        eyebrow_row.setContentsMargins(0, 0, 0, 0)
        eyebrow_row.setSpacing(6)
        self.eyebrow = QLabel("节点配置")
        self.status_badge = QLabel("")
        self.status_badge.setObjectName("inspectorStatusBadge")
        self.status_badge.hide()
        self.btn_close = make_icon_button("close", "关闭面板", 24)
        self.btn_close.clicked.connect(self.close_requested)
        eyebrow_row.addWidget(self.eyebrow)
        eyebrow_row.addWidget(self.status_badge)
        eyebrow_row.addStretch()
        eyebrow_row.addWidget(self.btn_close)
        header_layout.addLayout(eyebrow_row)

        identity_row = QHBoxLayout()
        identity_row.setContentsMargins(0, 0, 0, 0)
        identity_row.setSpacing(10)
        self.icon_badge = QLabel("•")
        self.icon_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_badge.setFixedSize(36, 36)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(1)
        self.title = QLineEdit("未选择节点")
        self.title.setObjectName("nodeNameEditor")
        self.title.setFrame(False)
        self.title.setReadOnly(True)
        self.title.setToolTip(tr("单击即可修改画布上的节点名称"))
        self.title.editingFinished.connect(self._commit_node_name)

        self.category = QLabel("在画布中选择一个节点")
        title_col.addWidget(self.title)
        title_col.addWidget(self.category)
        identity_row.addWidget(self.icon_badge)
        identity_row.addLayout(title_col, 1)
        header_layout.addLayout(identity_row)
        root.addWidget(self.header)

        # ---- Flat Quick-action row ----
        self.controls = QFrame()
        self.controls.setObjectName("inspectorControls")
        controls_layout = QHBoxLayout(self.controls)
        controls_layout.setContentsMargins(16, 10, 16, 10)
        controls_layout.setSpacing(8)

        self.mode_combo = QComboBox()
        self.mode_combo.addItems(self.MODE_LABELS.keys())
        self.mode_combo.setToolTip("双击节点也可以快速切换图标/标准模式")
        self.mode_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mode_combo.currentTextChanged.connect(self._on_mode_changed)

        self.toggle_disabled = QPushButton("禁用节点")
        self.toggle_disabled.setProperty("aegis_icon", "block")
        self.toggle_disabled.setIconSize(QSize(13, 13))
        self.toggle_disabled.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_disabled.clicked.connect(self._toggle_disabled)

        self.mode_hint = QLabel("双击节点也可以快速切换图标/标准模式")
        self.mode_hint.hide()

        controls_layout.addWidget(self.mode_combo, 1)
        controls_layout.addWidget(self.toggle_disabled)
        root.addWidget(self.controls)

        # ---- Scrollable flat sections ----
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.form_host = QWidget()
        self.form_layout = QVBoxLayout(self.form_host)
        self.form_layout.setContentsMargins(0, 0, 0, 20)
        self.form_layout.setSpacing(0)

        # Parameters section (flush, hairline-separated, no outer box)
        self.params_card = QFrame()
        self.params_card.setObjectName("inspectorSection")
        params_layout = QVBoxLayout(self.params_card)
        params_layout.setContentsMargins(16, 14, 16, 14)
        params_layout.setSpacing(6)

        self.section_label = QLabel("参数")
        params_layout.addWidget(self.section_label)

        self.params_body = QVBoxLayout()
        self.params_body.setContentsMargins(0, 0, 0, 0)
        self.params_body.setSpacing(0)
        params_layout.addLayout(self.params_body)

        self.empty_label = QLabel("选择节点后，这里会显示它的全部配置。")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.params_body.addWidget(self.empty_label)
        self.form_layout.addWidget(self.params_card)

        # Signal & Wiring section (flush, no outer box)
        self.routing_panel = QFrame()
        self.routing_panel.setObjectName("signalRoutingPanel")
        routing_layout = QVBoxLayout(self.routing_panel)
        routing_layout.setContentsMargins(16, 14, 16, 14)
        routing_layout.setSpacing(8)

        self.routing_title = QLabel("输入来源")
        self.routing_help = QLabel()
        self.routing_help.setWordWrap(True)
        self.sources = QLabel()
        self.sources.setObjectName("sourcesBox")
        self.sources.setTextFormat(Qt.TextFormat.PlainText)
        self.sources.setWordWrap(True)
        self.route_hint = QLabel()
        self.route_hint.setObjectName("routeHintBanner")
        self.route_hint.setWordWrap(True)
        self.route_hint.setTextFormat(Qt.TextFormat.PlainText)

        routing_layout.addWidget(self.routing_title)
        routing_layout.addWidget(self.routing_help)
        routing_layout.addWidget(self.sources)
        routing_layout.addWidget(self.route_hint)

        self.advanced_toggle = QCheckBox("高级信号设置")
        self.advanced_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        routing_layout.addWidget(self.advanced_toggle)

        advanced = QWidget()
        advanced_layout = QVBoxLayout(advanced)
        advanced_layout.setContentsMargins(0, 4, 0, 0)
        advanced_layout.setSpacing(6)
        routing_layout.addWidget(advanced)
        self.advanced_toggle.toggled.connect(advanced.setVisible)
        advanced.hide()

        output_port_label = QLabel("正在配置的输出点")
        self.output_port_combo = QComboBox()
        self.output_port_combo.currentTextChanged.connect(self._on_output_port_changed)
        advanced_layout.addWidget(output_port_label)
        advanced_layout.addWidget(self.output_port_combo)

        self.output_value = QLineEdit()
        self.output_value.setPlaceholderText(tr("留空使用节点结果；可填 true、5、文本或对象"))
        self.output_value.textChanged.connect(self._on_signal_routing_changed)
        advanced_layout.addWidget(QLabel("value 覆盖值（可选）"))
        advanced_layout.addWidget(self.output_value)

        self.input_type = QComboBox()
        self.input_type.addItems(self.VALUE_TYPE_LABELS.keys())
        self.input_type.currentTextChanged.connect(self._on_signal_routing_changed)
        advanced_layout.addWidget(QLabel("接收 value 类型"))
        advanced_layout.addWidget(self.input_type)

        self.input_required = QCheckBox("必须收到非 null 的上游 value")
        self.input_required.stateChanged.connect(self._on_signal_routing_changed)
        advanced_layout.addWidget(self.input_required)

        self.form_layout.addWidget(self.routing_panel)
        self.form_layout.addStretch()

        self.scroll.setWidget(self.form_host)
        root.addWidget(self.scroll, 1)

        self.apply_theme()
        self.show_empty()

    def _detach_form(self):
        if self._active_form:
            try:
                self._active_form.config_changed.disconnect(self.refresh_wiring)
            except (TypeError, RuntimeError):
                pass
            self.params_body.removeWidget(self._active_form)
            self._active_form.hide()
            self._active_form.setParent(None)
            self._active_form = None

    def show_empty(self, message="选择节点后，这里会显示它的全部配置。"):
        self._detach_form()
        self.current_node = None
        self.title.blockSignals(True)
        self.title.setText(tr("未选择节点"))
        self.title.setReadOnly(True)
        self.title.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.title.blockSignals(False)
        self.category.setText("在画布中选择一个节点")
        self.icon_badge.setText("•")
        self.status_badge.hide()
        self.empty_label.setText(message)
        self.empty_label.show()
        self.controls.setEnabled(False)
        self.routing_panel.hide()
        self.section_label.setText("参数")

    def show_selection(self, count):
        self.show_empty(f"已选择 {count} 个图元。可进行复制、删除或建立逻辑组。")
        self.title.setText(f"已选择 {count} 项")
        self.category.setText("MULTI SELECTION")

    def show_node(self, node):
        if self.current_node is node:
            self.refresh_node_state()
            return

        self._detach_form()
        self.current_node = node
        self.empty_label.hide()
        self.controls.setEnabled(True)
        self.routing_panel.show()
        self.title.blockSignals(True)
        self._displayed_node_name = tr(node.name)
        self.title.setText(self._displayed_node_name)
        self.title.setReadOnly(False)
        self.title.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.title.blockSignals(False)
        self.category.setText(node.category)
        self.icon_badge.setText(node.category_icon)
        self.section_label.setText(f"参数 · {len(node.config_schema)}")

        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentText(
            self.MODE_NAMES.get(node.display_mode, "标准卡片")
        )
        self.mode_combo.blockSignals(False)
        try:
            node.signals.ports_changed.connect(
                self._on_node_ports_changed, Qt.ConnectionType.UniqueConnection
            )
        except (TypeError, RuntimeError):
            pass
        self._load_signal_routing(node)

        if node.widget:
            self._active_form = node.widget
            node.widget.layout.setContentsMargins(0, 2, 0, 2)
            node.widget.config_changed.connect(self.refresh_wiring)
            self.params_body.addWidget(node.widget)
            node.widget.show()
        else:
            self.empty_label.setText("这个节点没有可配置参数。")
            self.empty_label.show()
        self.refresh_node_state()

    def refresh_wiring(self):
        node = self.current_node
        if node is None:
            return
        self.routing_help.setText(wiring_note(node.node_type))
        scene = node.scene()
        sources = []
        hints = []
        forward_count = 0
        config = node.get_config()
        for inp, out, edge in getattr(scene, "connections", []):
            if inp.parentItem() is node:
                label = f"{tr(out.parentItem().name)} · {tr(out.name)}"
                if (
                    node.node_type in {"物理点击", "连续物理点击"}
                    and config.get("坐标模式") == "指定坐标"
                    and out.parentItem().node_type == "视觉寻图"
                ):
                    hints.append(
                        tr("寻图未命中时没有坐标。右键寻图节点添加分支，再把“找到目标”接到此处。")
                    )
                if inp.name != "IN":
                    label += f" → {inp.name}"
                if edge.is_feedback:
                    label += f"  ↩ {tr('回路')}"
                else:
                    forward_count += 1
                sources.append(label)
        if forward_count > 1:
            sources.append(tr("多条进线会等全部分支结束，至少一条触发才执行。"))
        self.sources.setText("\n".join(sources) if sources else tr("无进线"))
        if not sources and "输入连线" in (
            config.get(key) for key in ("写入来源", "展示来源", "判断来源", "提示词来源")
        ):
            hints.append(tr("当前模式需要进线。连接上游，或在参数中切换来源。"))
        for port, output in node.get_signal_config()["outputs"].items():
            if output["value"].strip():
                hints.append(f"{tr(port)} · {tr('使用固定输出值')}")
        self.route_hint.setText("\n".join(dict.fromkeys(hints)))
        self.route_hint.setVisible(bool(hints))

    def refresh_node_state(self):
        if not self.current_node:
            return
        node = self.current_node
        self.refresh_wiring()
        self.toggle_disabled.setText("启用节点" if node.is_disabled else "禁用节点")
        self.toggle_disabled.setProperty("aegis_icon", "check" if node.is_disabled else "block")
        refresh_button_icon(
            self.toggle_disabled,
            Theme.STATUS_SUCCESS if node.is_disabled else Theme.NODE_TEXT_DIM,
            13,
        )

        accent = node.category_color
        fg = QColor(accent)
        if not Theme.is_dark():
            lum = (fg.red() * 299 + fg.green() * 587 + fg.blue() * 114) / 1000
            if lum > 155:
                fg = fg.darker(135)
        fill = Theme.rgba(accent, 36 if Theme.is_dark() else 28)
        self.icon_badge.setStyleSheet(
            f"background: {fill}; color: {fg.name()};"
            f"border: none; border-radius: 6px; font-size: 15px; font-weight: 800;"
        )

        status_meta = {
            "Running": ("运行中", Theme.STATUS_RUNNING),
            "Success": ("成功", Theme.STATUS_SUCCESS),
            "Failed": ("执行失败", Theme.STATUS_FAILED),
            "Skipped": ("已跳过", Theme.STATUS_SKIPPED),
            "Disabled": ("已禁用", Theme.STATUS_SKIPPED),
        }
        status_key = "Disabled" if node.is_disabled else node.exec_status
        if status_key in status_meta:
            label, color = status_meta[status_key]
            self.status_badge.setText(label)
            self.status_badge.setStyleSheet(
                f"background: {Theme.rgba(color, 34)}; color: {color.name()};"
                f"border: none; border-radius: 4px;"
                f"padding: 1px 6px; font-size: 10px; font-weight: 700;"
            )
            self.status_badge.show()
        else:
            self.status_badge.hide()

    def _on_mode_changed(self, label):
        if self.current_node:
            self.current_node.set_display_mode(
                self.MODE_LABELS.get(self.mode_combo.currentText(), "standard")
            )

    def _commit_node_name(self):
        """Commit the editable inspector title back to the canvas node."""
        if not self.current_node:
            return
        new_name = self.title.text().strip()
        if new_name == getattr(self, "_displayed_node_name", None):
            return
        if not new_name:
            self.title.setText(tr(self.current_node.name))
            return
        if new_name == self.current_node.name:
            return
        self.current_node.name = new_name
        self.current_node.update()
        if self.current_node.scene():
            self.current_node.scene().update(self.current_node.sceneBoundingRect())

    def _toggle_disabled(self):
        if self.current_node:
            self.current_node.set_disabled(not self.current_node.is_disabled)
            self.refresh_node_state()

    def _load_signal_routing(self, node):
        config = node.get_signal_config()
        input_config = config.get("input", {})
        type_names = {value: label for label, value in self.VALUE_TYPE_LABELS.items()}

        self._loading_signal_controls = True
        try:
            previous_port = self.output_port_combo.currentText()
            self.output_port_combo.clear()
            self.output_port_combo.addItems(node.out_ports_names)
            if previous_port in node.out_ports_names:
                self.output_port_combo.setCurrentText(previous_port)
            self.input_type.setCurrentText(
                type_names.get(input_config.get("type", "any"), "任意值")
            )
            self.input_required.setChecked(bool(input_config.get("required", False)))
        finally:
            self._loading_signal_controls = False
        self._load_selected_output_config()

    def _load_selected_output_config(self):
        if not self.current_node:
            return
        port_name = self.output_port_combo.currentText()
        output = self.current_node.get_signal_config().get("outputs", {}).get(
            port_name, {}
        )

        self._loading_signal_controls = True
        try:
            self.output_value.setText(output.get("value", ""))
        finally:
            self._loading_signal_controls = False

    def _on_output_port_changed(self, *_):
        if not self._loading_signal_controls:
            self._load_selected_output_config()

    def _on_node_ports_changed(self, node_id):
        if self.current_node and self.current_node.id == node_id:
            self._load_signal_routing(self.current_node)

    def _on_signal_routing_changed(self, *_):
        if self._loading_signal_controls or not self.current_node:
            return
        port_name = self.output_port_combo.currentText()
        if not port_name:
            return
        config = self.current_node.get_signal_config()
        config["input"] = {
            "type": self.VALUE_TYPE_LABELS.get(self.input_type.currentText(), "any"),
            "required": self.input_required.isChecked(),
        }
        config.setdefault("outputs", {})[port_name] = {
            "value": self.output_value.text(),
        }
        self.current_node.set_signal_config(config)
        self.refresh_wiring()

    def apply_theme(self):
        dark = Theme.is_dark()
        line = Theme.hairline()
        border = Theme.input_border_subtle()
        accent = Theme.accent().name()
        warn_color = QColor(Theme.LOG_WARN)
        if not dark:
            lum = (warn_color.red() * 299 + warn_color.green() * 587 + warn_color.blue() * 114) / 1000
            if lum > 140:
                warn_color = warn_color.darker(148)
        warn_bg = Theme.rgba(warn_color, 26 if dark else 20)

        self.setStyleSheet(f"""
            QFrame {{ background: transparent; border: none; }}
            QLabel {{ color: {Theme.NODE_TEXT.name()}; background: transparent; }}
            QScrollArea, QScrollArea > QWidget > QWidget {{
                background: transparent;
                border: none;
            }}
            QComboBox, QLineEdit {{
                background: {Theme.subtle_fill(12)}; color: {Theme.INPUT_TEXT};
                border: 1px solid {border}; border-radius: 5px;
                padding: 5px 8px; min-height: 20px; font-size: 12px;
            }}
            QComboBox:hover, QLineEdit:hover {{
                border-color: {Theme.rgba(Theme.accent(), 145)};
            }}
            QComboBox:focus, QLineEdit:focus {{
                background: {Theme.INPUT_BG};
                border-color: {accent};
            }}
            QCheckBox {{
                color: {Theme.NODE_TEXT_DIM.name()};
                spacing: 7px;
                padding: 2px 0;
                font-size: 12px;
            }}
            QCheckBox:checked {{ color: {Theme.NODE_TEXT.name()}; }}
        """)
        self.header.setStyleSheet(
            f"QFrame#inspectorHeader {{ background: transparent; border: none; border-bottom: 1px solid {line}; }}"
        )
        self.controls.setStyleSheet(
            f"QFrame#inspectorControls {{ background: transparent; border: none; border-bottom: 1px solid {line}; }}"
        )
        self.params_card.setStyleSheet(
            f"QFrame#inspectorSection {{ background: transparent; border: none; border-bottom: 1px solid {line}; }}"
        )
        self.routing_panel.setStyleSheet(
            "QFrame#signalRoutingPanel { background: transparent; border: none; }"
        )
        self.toggle_disabled.setStyleSheet(
            outline_button_qss(radius=5, padding="5px 10px") + "QPushButton { font-size: 12px; min-height: 20px; }"
        )
        self.btn_close.setStyleSheet(ghost_button_qss(radius=4, padding="0"))
        refresh_button_icon(self.btn_close, Theme.NODE_TEXT_DIM, 12)
        self.routing_title.setStyleSheet(
            f"color: {Theme.NODE_TEXT_DIM.name()}; font-size: 11px; font-weight: 700;"
        )
        self.routing_help.setStyleSheet(
            f"color: {Theme.NODE_TEXT_DIM.name()}; font-size: 11px;"
        )
        self.sources.setStyleSheet(f"""
            QLabel#sourcesBox {{
                background: {Theme.subtle_fill(10)};
                color: {Theme.NODE_TEXT.name()};
                border: none;
                border-left: 2px solid {accent};
                border-radius: 2px;
                padding: 6px 9px;
                font-size: 12px;
            }}
        """)
        self.route_hint.setStyleSheet(f"""
            QLabel#routeHintBanner {{
                background: {warn_bg};
                color: {warn_color.name()};
                border: none;
                border-left: 2px solid {warn_color.name()};
                border-radius: 2px;
                padding: 6px 9px;
                font-size: 11px;
                font-weight: 600;
            }}
        """)
        self.eyebrow.setStyleSheet(
            f"color: {Theme.NODE_TEXT_DIM.name()}; font-size: 10px; font-weight: 700; letter-spacing: 0.8px;"
        )
        self.title.setStyleSheet(f"""
            QLineEdit#nodeNameEditor {{
                color: {Theme.NODE_TEXT.name()};
                background: transparent;
                font-size: 15px;
                font-weight: 700;
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 1px 4px;
                min-height: 22px;
            }}
            QLineEdit#nodeNameEditor:hover:!read-only {{
                background: {Theme.subtle_fill(14)};
            }}
            QLineEdit#nodeNameEditor:focus {{
                background: {Theme.INPUT_BG};
                border-color: {accent};
            }}
            QLineEdit#nodeNameEditor:read-only {{
                color: {Theme.NODE_TEXT_DIM.name()};
            }}
        """)
        self.category.setStyleSheet(
            f"color: {Theme.NODE_TEXT_DIM.name()}; font-size: 11px; padding-left: 4px;"
        )
        self.section_label.setStyleSheet(
            f"color: {Theme.NODE_TEXT_DIM.name()}; font-size: 11px; font-weight: 700;"
        )
        self.empty_label.setStyleSheet(
            f"color: {Theme.NODE_TEXT_DIM.name()}; font-size: 12px; padding: 18px 8px;"
        )
        if self.current_node:
            self.refresh_node_state()
        else:
            self.icon_badge.setStyleSheet(
                f"background: {Theme.subtle_fill(12)}; color: {Theme.NODE_TEXT_DIM.name()};"
                f"border: none; border-radius: 6px; font-size: 15px;"
            )
