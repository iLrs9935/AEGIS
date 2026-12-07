import json
import os
import sys

from PyQt6.QtGui import QColor

# ================= 智能识别项目根目录 =================
if getattr(sys, "frozen", False):
    # 如果是打包后的 exe 运行，配置文件放在 exe 同级目录
    BASE_DIR = os.path.dirname(sys.executable)
else:
    # 如果是源码运行，配置文件放在项目根目录 (ui文件夹的上一级)
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

CONFIG_FILE = os.path.join(BASE_DIR, "aegis_settings.json")
# ====================================================


class Theme:
    """AEGIS 全局动态主题引擎与记忆体"""

    EDGE_STYLES = {"curve", "orthogonal", "circuit"}

    PRESETS = {
        "Command Terminal": {
            "BG_COLOR": "#1A2031",
            "SCENE_BG": "#1C2435",
            "GRID_COLOR": "#485573",
            "NODE_BG": "#303C54",
            "NODE_TITLE_BG": "#334B78",
            "NODE_BORDER_DEFAULT": "#536687",
            "NODE_BORDER_SELECTED": "#C5D8FF",
            "NODE_TEXT": "#EDF3FF",
            "NODE_TEXT_DIM": "#A8B6CF",
            "PORT_BG_DEFAULT": "#6E81A3",
            "PORT_BG_CONNECTED": "#72E4C3",
            "PORT_BG_HOVER": "#8FB9FF",
            "EDGE_DEFAULT": "#8091AF",
            "EDGE_ACTIVE": "#72E4C3",
            "EDGE_SELECTED": "#FFFFFF",
            "EDGE_SELECTED_GLOW": (143, 185, 255, 105),
            "INPUT_BG": "#192438",
            "INPUT_TEXT": "#EDF3FF",
            "INPUT_BORDER": "#3B4B68",
            "TEXTAREA_BG": "#121C2D",
            "TEXTAREA_TEXT": "#D6E2F8",
            "UI_HIGHLIGHT": "#3D5E99",
            "UI_HIGHLIGHT_TEXT": "#FFFFFF",
            "CONSOLE_BG": "#131C2C",
            "SURFACE_ALT": "#293246",
            "FROST_TINT": "#A297E7",
            "RUN_BG": "#99DDF4",
            "STOP_BG": "#F2A6B0",
        },
        "夜之城": {
            "BG_COLOR": "#0D0E15",
            "SCENE_BG": "#131520",
            "GRID_COLOR": "#1F2233",
            "NODE_BG": "#1A1C29",
            "NODE_TITLE_BG": "#E92A67",
            "NODE_BORDER_DEFAULT": "#2D314A",
            "NODE_BORDER_SELECTED": "#00E5FF",
            "NODE_TEXT": "#E0E3F0",
            "NODE_TEXT_DIM": "#7A81A5",
            "PORT_BG_DEFAULT": "#3B426B",
            "PORT_BG_CONNECTED": "#00E5FF",
            "PORT_BG_HOVER": "#E92A67",
            "EDGE_DEFAULT": "#58608C",
            "EDGE_ACTIVE": "#E92A67",
            "EDGE_SELECTED": "#FFFFFF",
            "EDGE_SELECTED_GLOW": (0, 229, 255, 120),
            "INPUT_BG": "#12141D",
            "INPUT_TEXT": "#00E5FF",
            "INPUT_BORDER": "#2D314A",
            "TEXTAREA_BG": "#0A0B10",
            "TEXTAREA_TEXT": "#FFD600",
            "UI_HIGHLIGHT": "#E92A67",
            "UI_HIGHLIGHT_TEXT": "#FFFFFF",
        },
        "AEGIS Classic": {
            "BG_COLOR": "#F7F9FC",
            "SCENE_BG": "#EEF3F8",
            "GRID_COLOR": "#D3DEE9",
            "NODE_BG": "#FFFFFF",
            "NODE_TITLE_BG": "#E8F0FE",
            "NODE_TITLE_TEXT": "#17345C",
            "NODE_BORDER_DEFAULT": "#CBD6E2",
            "NODE_BORDER_SELECTED": "#2563EB",
            "NODE_TEXT": "#172033",
            "NODE_TEXT_DIM": "#64748B",
            "PORT_BG_DEFAULT": "#94A3B8",
            "PORT_BG_CONNECTED": "#2563EB",
            "PORT_BG_HOVER": "#0EA5E9",
            "EDGE_DEFAULT": "#8292A6",
            "EDGE_ACTIVE": "#2563EB",
            "EDGE_SELECTED": "#0F172A",
            "EDGE_SELECTED_GLOW": (37, 99, 235, 72),
            "INPUT_BG": "#F8FAFC",
            "INPUT_TEXT": "#172033",
            "INPUT_BORDER": "#C7D2DF",
            "TEXTAREA_BG": "#F3F7FB",
            "TEXTAREA_TEXT": "#334155",
            "UI_HIGHLIGHT": "#2563EB",
            "UI_HIGHLIGHT_TEXT": "#FFFFFF",
            "SURFACE_ALT": "#EDF2F7",
            "MENU_BG": "#FFFFFF",
            "MENU_TEXT": "#172033",
            "MENU_BORDER": "#CBD6E2",
            "MENU_SEPARATOR": "#E2E8F0",
            "TOOLTIP_BG": "#172033",
            "TOOLTIP_TEXT": "#F8FAFC",
            "CONSOLE_BG": "#FFFFFF",
            "CONSOLE_TEXT": "#334155",
            "LOG_INFO": "#075985",
            "LOG_WARN": "#92400E",
            "LOG_ERROR": "#B91C1C",
            "LOG_SUCCESS": "#166534",
            "DISABLED_TEXT": "#94A3B8",
            "RUN_BG": "#15803D",
            "STOP_BG": "#DC2626",
        },
        "波普撞色": {
            "BG_COLOR": "#F4F0EA",
            "SCENE_BG": "#FAFAFA",
            "GRID_COLOR": "#E5E5E5",
            "NODE_BG": "#FFFFFF",
            "NODE_TITLE_BG": "#7C3AED",
            "NODE_TITLE_TEXT": "#FFFFFF",
            "NODE_BORDER_DEFAULT": "#1E1E1E",
            "NODE_BORDER_SELECTED": "#EC4899",
            "NODE_TEXT": "#1A1A1A",
            "NODE_TEXT_DIM": "#6B7280",
            "PORT_BG_DEFAULT": "#1E1E1E",
            "PORT_BG_CONNECTED": "#10B981",
            "PORT_BG_HOVER": "#F59E0B",
            "EDGE_DEFAULT": "#1E1E1E",
            "EDGE_ACTIVE": "#EC4899",
            "EDGE_SELECTED": "#00E5FF",
            "EDGE_SELECTED_GLOW": (236, 72, 153, 60),
            "INPUT_BG": "#F3F4F6",
            "INPUT_TEXT": "#111827",
            "INPUT_BORDER": "#1E1E1E",
            "TEXTAREA_BG": "#F3F4F6",
            "TEXTAREA_TEXT": "#111827",
            "UI_HIGHLIGHT": "#7C3AED",
            "UI_HIGHLIGHT_TEXT": "#FFFFFF",
        },
        "Abyssal": {
            "BG_COLOR": "#030305",
            "SCENE_BG": "#08090C",
            "GRID_COLOR": "#111218",
            "NODE_BG": "#13151C",
            "NODE_TITLE_BG": "#2D004D",
            "NODE_TITLE_TEXT": "#E0C8FF",
            "NODE_BORDER_DEFAULT": "#1E2233",
            "NODE_BORDER_SELECTED": "#9D00FF",
            "NODE_TEXT": "#B0B5C0",
            "NODE_TEXT_DIM": "#4A5166",
            "PORT_BG_DEFAULT": "#2A2D3D",
            "PORT_BG_CONNECTED": "#FFB300",
            "PORT_BG_HOVER": "#FFE066",
            "EDGE_DEFAULT": "#2A2D3D",
            "EDGE_ACTIVE": "#FFB300",
            "EDGE_SELECTED": "#FFAA00",
            "EDGE_SELECTED_GLOW": (255, 179, 0, 80),
            "INPUT_BG": "#040406",
            "INPUT_TEXT": "#00E5FF",
            "INPUT_BORDER": "#1E2233",
            "TEXTAREA_BG": "#040406",
            "TEXTAREA_TEXT": "#FFB300",
            "UI_HIGHLIGHT": "#580A4E",
            "UI_HIGHLIGHT_TEXT": "#FFFFFF",
        },
    }

    GRID_SIZE = 25
    NODE_RADIUS = 6.0

    SEMANTIC_DEFAULTS = {
        "RUN_BG": "#16A34A",
        "STOP_BG": "#DC2626",
        "STATUS_RUNNING": "#F59E0B",
        "STATUS_SUCCESS": "#22C55E",
        "STATUS_FAILED": "#EF4444",
        "STATUS_SKIPPED": "#64748B",
        "LOG_INFO": "#38BDF8",
        "LOG_WARN": "#F59E0B",
        "LOG_ERROR": "#EF4444",
        "LOG_SUCCESS": "#22C55E",
        "TEXT_ON_DARK": "#FFFFFF",
        "TEXT_ON_LIGHT": "#111827",
        "GROUP_DEFAULT": "#4488FF",
    }

    CATEGORY_ACCENT_DEFAULTS = {
        "动作": "#F59E0B",
        "AI核心": "#A855F7",
        "逻辑": "#3B82F6",
        "记忆": "#8B5CF6",
        "网络与侦察": "#06B6D4",
        "通知": "#F97316",
        "系统": "#64748B",
        "文本": "#10B981",
        "时间": "#EAB308",
        "触发": "#22C55E",
        "视觉": "#EC4899",
        "OK-WW": "#14B8A6",
        "General": "#6366F1",
    }

    @classmethod
    def load_global_theme(cls) -> str:
        """从本地磁盘读取全局默认的护城河偏好"""
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    saved_theme = data.get("theme", "")
                    if saved_theme in cls.PRESETS:
                        return saved_theme
            except Exception:
                pass  # 就算读取失败也无所谓，直接静默降级

        # 默认回退到字典里的第一个主题 (Command Terminal)
        return list(cls.PRESETS.keys())[0]

    @classmethod
    def load_global_edge_style(cls) -> str:
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    style = json.load(f).get("edge_style", "curve")
                    if style in cls.EDGE_STYLES:
                        return style
            except Exception:
                pass
        return "curve"

    @classmethod
    def _save_preference(cls, key: str, value: str):
        data = {}
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
        except Exception:
            data = {}
        data[key] = value
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
        except Exception:
            pass

    @classmethod
    def save_global_theme(cls, theme_name: str):
        """将当前活跃的主题刻入全局记忆体"""
        cls._save_preference("theme", theme_name)

    @classmethod
    def save_global_edge_style(cls, edge_style: str):
        if edge_style in cls.EDGE_STYLES:
            cls._save_preference("edge_style", edge_style)

    @classmethod
    def switch_theme(cls, theme_name: str):
        """核心枢纽：动态切换主题字典，更新 QColor，并物理固化配置"""
        # 防呆设计：如果传来的主题名字不存在，强制回退默认
        if theme_name not in cls.PRESETS:
            theme_name = list(cls.PRESETS.keys())[0]

        palette = cls.PRESETS[theme_name]

        # 1. 将字典里的 Hex 字符串全部实例化为高性能的 QColor 对象
        cls.BG_COLOR = QColor(palette["BG_COLOR"])
        cls.SCENE_BG = QColor(palette["SCENE_BG"])
        cls.GRID_COLOR = QColor(palette["GRID_COLOR"])
        cls.NODE_BG = QColor(palette["NODE_BG"])
        cls.NODE_TITLE_BG = QColor(palette["NODE_TITLE_BG"])
        cls.NODE_TITLE_TEXT = QColor(palette.get("NODE_TITLE_TEXT", palette["NODE_TEXT"]))
        cls.NODE_BORDER_DEFAULT = QColor(palette["NODE_BORDER_DEFAULT"])
        cls.NODE_BORDER_SELECTED = QColor(palette["NODE_BORDER_SELECTED"])
        cls.NODE_TEXT = QColor(palette["NODE_TEXT"])
        cls.NODE_TEXT_DIM = QColor(palette["NODE_TEXT_DIM"])
        cls.PORT_BG_DEFAULT = QColor(palette["PORT_BG_DEFAULT"])
        cls.PORT_BG_CONNECTED = QColor(palette["PORT_BG_CONNECTED"])
        cls.PORT_BG_HOVER = QColor(palette["PORT_BG_HOVER"])
        cls.EDGE_DEFAULT = QColor(palette["EDGE_DEFAULT"])
        cls.EDGE_ACTIVE = QColor(palette["EDGE_ACTIVE"])
        cls.EDGE_SELECTED = QColor(palette["EDGE_SELECTED"])
        cls.SURFACE_ALT = QColor(palette.get("SURFACE_ALT", palette["INPUT_BG"]))
        cls.FROST_TINT = QColor(palette.get("FROST_TINT", palette["NODE_TITLE_BG"]))
        cls.MENU_BG = QColor(palette.get("MENU_BG", palette["NODE_BG"]))
        cls.MENU_TEXT = QColor(palette.get("MENU_TEXT", palette["NODE_TEXT"]))
        cls.MENU_BORDER = QColor(palette.get("MENU_BORDER", palette["INPUT_BORDER"]))
        cls.MENU_SEPARATOR = QColor(
            palette.get("MENU_SEPARATOR", palette["INPUT_BORDER"])
        )
        cls.TOOLTIP_BG = QColor(palette.get("TOOLTIP_BG", palette["NODE_BG"]))
        cls.TOOLTIP_TEXT = QColor(palette.get("TOOLTIP_TEXT", palette["NODE_TEXT"]))
        cls.CONSOLE_BG = QColor(palette.get("CONSOLE_BG", palette["BG_COLOR"]))
        cls.CONSOLE_TEXT = QColor(palette.get("CONSOLE_TEXT", palette["NODE_TEXT"]))
        cls.DISABLED_TEXT = QColor(
            palette.get("DISABLED_TEXT", palette["NODE_TEXT_DIM"])
        )

        for name, default in cls.SEMANTIC_DEFAULTS.items():
            setattr(cls, name, QColor(palette.get(name, default)))
        category_accents = palette.get(
            "CATEGORY_ACCENTS", cls.CATEGORY_ACCENT_DEFAULTS
        )
        cls.CATEGORY_ACCENTS = {
            name: QColor(category_accents.get(name, default))
            for name, default in cls.CATEGORY_ACCENT_DEFAULTS.items()
        }

        r, g, b, a = palette["EDGE_SELECTED_GLOW"]
        cls.EDGE_SELECTED_GLOW = QColor(r, g, b, a)

        # 2. 文本与基础颜色直接保留字符串形式，方便写入 QSS 样式表
        cls.INPUT_BG = palette["INPUT_BG"]
        cls.INPUT_TEXT = palette["INPUT_TEXT"]
        cls.INPUT_BORDER = palette["INPUT_BORDER"]
        cls.TEXTAREA_BG = palette["TEXTAREA_BG"]
        cls.TEXTAREA_TEXT = palette["TEXTAREA_TEXT"]
        cls.UI_HIGHLIGHT = palette["UI_HIGHLIGHT"]
        cls.UI_HIGHLIGHT_TEXT = palette["UI_HIGHLIGHT_TEXT"]

        # 3. 每次发生切换（无论是手动下拉框，还是蓝图加载触发），都同步更新全局记忆体
        cls.save_global_theme(theme_name)

    @classmethod
    def text_on_color(cls, color) -> QColor:
        """Choose a theme-owned foreground for an arbitrary accent color."""
        color = QColor(color)
        luminance = (
            color.red() * 299 + color.green() * 587 + color.blue() * 114
        ) / 1000
        return QColor(cls.TEXT_ON_LIGHT if luminance >= 160 else cls.TEXT_ON_DARK)

    @classmethod
    def glass_surface(cls, color) -> str:
        base = QColor(color)
        highlight = base.lighter(111)
        highlight.setAlpha(222)
        base.setAlpha(205)
        return (
            "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
            f"stop:0 rgba({highlight.red()}, {highlight.green()}, {highlight.blue()}, {highlight.alpha()}), "
            f"stop:1 rgba({base.red()}, {base.green()}, {base.blue()}, {base.alpha()}))"
        )

    @classmethod
    def menu_stylesheet(cls) -> str:
        """Shared flat context-menu styling; no caller owns literal text colors."""
        line = cls.hairline()
        return f"""
            QMenu {{
                background-color: {cls.MENU_BG.name()};
                color: {cls.MENU_TEXT.name()};
                border: 1px solid {line};
                border-radius: 6px;
                padding: 4px;
            }}
            QMenu::item {{
                padding: 6px 20px 6px 10px;
                min-width: 110px;
                background-color: transparent;
                border-radius: 4px;
            }}
            QMenu::item:selected {{
                background-color: {cls.UI_HIGHLIGHT};
                color: {cls.UI_HIGHLIGHT_TEXT};
            }}
            QMenu::item:disabled {{ color: {cls.DISABLED_TEXT.name()}; }}
            QMenu::separator {{
                height: 1px;
                background-color: {line};
                margin: 4px 6px;
            }}
            QMenu::indicator:checked {{
                background-color: {cls.accent().name()};
                border-radius: 3px;
            }}
        """


    # ------------------------------------------------------------------
    # Workbench design system
    # ------------------------------------------------------------------
    @staticmethod
    def rgba(color, alpha) -> str:
        color = QColor(color)
        return f"rgba({color.red()}, {color.green()}, {color.blue()}, {int(alpha)})"

    @classmethod
    def is_dark(cls) -> bool:
        return QColor(cls.BG_COLOR).lightness() < 128

    @classmethod
    def accent(cls) -> QColor:
        candidate = QColor(cls.PORT_BG_HOVER)
        if not cls.is_dark():
            lum = (candidate.red() * 299 + candidate.green() * 587 + candidate.blue() * 114) / 1000
            if lum > 150:
                return QColor(cls.UI_HIGHLIGHT)
        return candidate

    @classmethod
    def panel_surface(cls) -> QColor:
        """Flat surface color for chrome (toolbar, sidebar, inspector, log)."""
        return QColor(cls.BG_COLOR)

    @classmethod
    def hairline_color(cls) -> QColor:
        """Quiet 1px structural divider derived from theme contrast."""
        base = QColor(cls.NODE_TEXT)
        base.setAlpha(28 if cls.is_dark() else 30)
        return base

    @classmethod
    def hairline(cls) -> str:
        c = cls.hairline_color()
        return f"rgba({c.red()}, {c.green()}, {c.blue()}, {c.alpha()})"

    @classmethod
    def subtle_fill(cls, strength=14) -> str:
        c = QColor(cls.NODE_TEXT)
        return f"rgba({c.red()}, {c.green()}, {c.blue()}, {int(strength)})"

    @classmethod
    def input_border_subtle(cls) -> str:
        c = QColor(cls.NODE_TEXT)
        return f"rgba({c.red()}, {c.green()}, {c.blue()}, {34 if cls.is_dark() else 38})"

    @classmethod
    def app_stylesheet(cls) -> str:
        """Window-wide flat QSS: inputs, scrollbars, menus, dialogs and tooltips."""
        from .workbench import indicator_image  # local import avoids a cycle

        text = cls.NODE_TEXT.name()
        muted = cls.NODE_TEXT_DIM.name()
        accent = cls.accent().name()
        border = cls.input_border_subtle()
        line = cls.hairline()
        handle = cls.rgba(cls.NODE_TEXT_DIM, 72)
        handle_hover = cls.rgba(cls.NODE_TEXT_DIM, 140)
        chevron = indicator_image("chevron", cls.NODE_TEXT_DIM)
        check = indicator_image("check", cls.text_on_color(cls.accent()))
        return f"""
            QMainWindow, QDialog, QMessageBox, QInputDialog {{
                background: {cls.BG_COLOR.name()};
                color: {text};
            }}
            QLabel, QCheckBox, QRadioButton {{ color: {text}; }}
            QToolTip {{
                background: {cls.TOOLTIP_BG.name()};
                color: {cls.TOOLTIP_TEXT.name()};
                border: 1px solid {line};
                border-radius: 4px;
                padding: 5px 8px;
            }}
            QSplitter::handle {{ background: {line}; }}
            QSplitter::handle:hover {{ background: {accent}; }}

            QScrollBar:vertical {{
                background: transparent; width: 8px; margin: 0;
            }}
            QScrollBar:horizontal {{
                background: transparent; height: 8px; margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {handle}; border-radius: 3px; min-height: 28px; margin: 2px;
            }}
            QScrollBar::handle:horizontal {{
                background: {handle}; border-radius: 3px; min-width: 28px; margin: 2px;
            }}
            QScrollBar::handle:hover {{ background: {handle_hover}; }}
            QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
            QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

            QComboBox::drop-down {{
                subcontrol-origin: padding; subcontrol-position: center right;
                width: 24px; border: none; background: transparent;
            }}
            QComboBox::down-arrow {{ image: url("{chevron}"); width: 9px; height: 9px; }}
            QComboBox QAbstractItemView {{
                background: {cls.MENU_BG.name()};
                color: {cls.MENU_TEXT.name()};
                border: 1px solid {line};
                border-radius: 5px;
                padding: 3px;
                outline: none;
                selection-background-color: {cls.UI_HIGHLIGHT};
                selection-color: {cls.UI_HIGHLIGHT_TEXT};
            }}
            QCheckBox::indicator {{
                width: 15px; height: 15px; border-radius: 3px;
                border: 1px solid {border}; background: {cls.INPUT_BG};
            }}
            QCheckBox::indicator:hover {{ border-color: {accent}; }}
            QCheckBox::indicator:checked {{
                background: {accent}; border-color: {accent};
                image: url("{check}");
            }}
            QDialog QLineEdit, QInputDialog QLineEdit, QDialog QSpinBox, QInputDialog QSpinBox {{
                background: {cls.INPUT_BG}; color: {cls.INPUT_TEXT};
                border: 1px solid {border}; border-radius: 4px; padding: 5px 8px;
            }}
            QDialog QPushButton, QMessageBox QPushButton, QInputDialog QPushButton {{
                background: {cls.subtle_fill(18)}; color: {text};
                border: none; border-radius: 4px;
                padding: 6px 16px; min-width: 64px;
            }}
            QDialog QPushButton:hover, QMessageBox QPushButton:hover, QInputDialog QPushButton:hover {{
                background: {cls.subtle_fill(30)};
            }}
            QDialog QPushButton:default, QMessageBox QPushButton:default {{
                background: {cls.UI_HIGHLIGHT}; color: {cls.UI_HIGHLIGHT_TEXT};
            }}
            QMessageBox QLabel {{ color: {text}; }}
            QLabel[role="muted"] {{ color: {muted}; }}
        """


# ================= 引擎物理点火 =================
# 在 Python 加载这个模块时，自动触发一次读取，完成初始颜色的装载
Theme.switch_theme(Theme.load_global_theme())
