"""
assets/styles/theme.py

Linux Vantage — Deep Navy + Teal/Cyan palette.
Warning/danger states use rose-red. Everything else uses cool teals,
blues, and purples on a deep navy base.
"""

COLORS = {
    # Backgrounds
    "background":     "#070A12",   # Deep navy-black
    "surface":        "#0D1120",   # Card surface
    "surface_hover":  "#131828",   # Hover state
    "border":         "#1A2035",   # Subtle navy border

    # Accents — teal/cyan as primary, rose only for warnings
    "accent":         "#00C8B4",   # Teal-cyan (primary)
    "accent_light":   "#33D9C8",   # Lighter teal hover
    "accent_dim":     "#00665E",   # Dimmed teal bg

    # Metric colors — calm palette
    "cpu_color":      "#4D9EFF",   # Electric blue
    "gpu_color":      "#A78BFA",   # Soft violet
    "ram_color":      "#00C8B4",   # Teal (matches accent)
    "disk_color":     "#60A5FA",   # Sky blue

    # Temperature — blue→amber→rose
    "temp_low":       "#4D9EFF",   # Blue — safe
    "temp_mid":       "#F59E0B",   # Amber — warm
    "temp_high":      "#F43F5E",   # Rose-red — danger

    # Text
    "text_primary":   "#E8EDF8",   # Near-white blue tint
    "text_secondary": "#4A5680",   # Muted navy

    # Status
    "success":        "#00C8B4",   # Teal
    "warning":        "#F59E0B",   # Amber
    "danger":         "#F43F5E",   # Rose-red

    # Warning ring colors (dynamic — used in circular_ring)
    "warn_low":       "#4D9EFF",   # 0–70% → blue (normal)
    "warn_mid":       "#F59E0B",   # 70–90% → amber (caution)
    "warn_high":      "#F43F5E",   # 90%+  → rose-red (critical)
}

ACCENT_PRESETS = {
    "Teal":   "#00C8B4",
    "Blue":   "#4D9EFF",
    "Violet": "#A78BFA",
    "Rose":   "#F43F5E",
    "Amber":  "#F59E0B",
    "Cyan":   "#22D3EE",
}


def set_accent_color(hex_color: str) -> None:
    COLORS["accent"] = hex_color
    COLORS["accent_light"] = hex_color
    COLORS["ram_color"] = hex_color


def temp_color(value: float) -> str:
    if value is None:
        return COLORS["text_secondary"]
    if value < 60:
        return COLORS["temp_low"]
    if value <= 80:
        return COLORS["temp_mid"]
    return COLORS["temp_high"]


def usage_color(percent: float) -> str:
    """Dynamic color based on usage level — normal=blue, caution=amber, critical=rose."""
    if percent is None:
        return COLORS["warn_low"]
    if percent < 70:
        return COLORS["warn_low"]
    if percent < 90:
        return COLORS["warn_mid"]
    return COLORS["warn_high"]


FONTS = {
    "display":  ("Inter", 28, "Bold"),
    "heading":  ("Inter", 14, "SemiBold"),
    "body":     ("Inter", 11, "Regular"),
    "label":    ("Inter", 10, "Regular"),
    "mono":     ("JetBrains Mono", 11, "Regular"),
}

FONT_SCALE = {
    "Small": 0.9,
    "Medium": 1.0,
    "Large": 1.15,
}


def get_qfont(font_key: str, scale: str = "Medium"):
    from PyQt6.QtGui import QFont
    family, size, weight = FONTS.get(font_key, FONTS["body"])
    scaled_size = max(8, round(size * FONT_SCALE.get(scale, 1.0)))
    font = QFont(family, scaled_size)
    weight_map = {
        "Bold": QFont.Weight.Bold,
        "SemiBold": QFont.Weight.DemiBold,
        "Regular": QFont.Weight.Normal,
    }
    font.setWeight(weight_map.get(weight, QFont.Weight.Normal))
    return font


def build_global_qss() -> str:
    c = COLORS
    return f"""
    QWidget {{
        background-color: {c['background']};
        color: {c['text_primary']};
        font-family: "Inter";
        font-size: 11pt;
    }}

    QMainWindow {{
        background-color: {c['background']};
    }}

    /* ── Sidebar ── */
    QFrame#sidebar {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 #070A12,
            stop:1 #090D18
        );
        border-right: 1px solid {c['border']};
    }}

    QPushButton#navButton {{
        background-color: transparent;
        color: {c['text_secondary']};
        border: none;
        border-left: 3px solid transparent;
        text-align: left;
        padding: 11px 16px;
        font-size: 11pt;
        border-radius: 0px;
    }}

    QPushButton#navButton:hover {{
        background-color: rgba(0, 200, 180, 0.06);
        color: {c['text_primary']};
        border-left: 3px solid {c['accent_dim']};
    }}

    QPushButton#navButton:checked {{
        background-color: rgba(0, 200, 180, 0.10);
        color: {c['accent']};
        border-left: 3px solid {c['accent']};
        font-weight: 600;
    }}

    /* ── Cards ── */
    QFrame#card {{
        background-color: {c['surface']};
        border: 1px solid {c['border']};
        border-radius: 14px;
    }}

    QFrame#card:hover {{
        background-color: {c['surface_hover']};
        border: 1px solid rgba(0, 200, 180, 0.20);
    }}

    QLabel#cardTitle {{
        color: {c['text_primary']};
        font-size: 11pt;
        font-weight: 600;
    }}

    QLabel#cardSubtitle {{
        color: {c['text_secondary']};
        font-size: 9pt;
    }}

    /* ── Buttons ── */
    QPushButton {{
        background-color: {c['surface']};
        color: {c['text_primary']};
        border: 1px solid {c['border']};
        border-radius: 8px;
        padding: 7px 16px;
    }}

    QPushButton:hover {{
        background-color: {c['surface_hover']};
        border: 1px solid {c['accent']};
        color: {c['accent']};
    }}

    QPushButton:pressed {{
        background-color: {c['accent_dim']};
        border: 1px solid {c['accent']};
        color: {c['accent']};
    }}

    QPushButton:disabled {{
        color: {c['text_secondary']};
        border: 1px solid {c['border']};
    }}

    QPushButton#accentButton {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 {c['accent']}, stop:1 {c['accent_light']}
        );
        color: #070A12;
        border: none;
        font-weight: 700;
        border-radius: 8px;
    }}

    QPushButton#accentButton:hover {{
        background: {c['accent_light']};
    }}

    QPushButton#modeToggle {{
        background-color: {c['surface']};
        border: 1px solid {c['border']};
        border-radius: 8px;
        padding: 7px 14px;
        color: {c['text_secondary']};
        font-weight: 600;
        font-size: 10pt;
    }}

    QPushButton#modeToggle:hover {{
        border: 1px solid {c['accent']};
        color: {c['accent']};
        background-color: rgba(0, 200, 180, 0.06);
    }}

    QPushButton#modeToggle:checked {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 {c['accent_dim']}, stop:1 rgba(0,200,180,0.25)
        );
        color: {c['accent']};
        border: 1px solid {c['accent']};
        font-weight: 700;
    }}

    /* ── Inputs ── */
    QLineEdit, QComboBox, QSpinBox {{
        background-color: {c['surface']};
        border: 1px solid {c['border']};
        border-radius: 7px;
        padding: 6px 10px;
        color: {c['text_primary']};
    }}

    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{
        border: 1px solid {c['accent']};
    }}

    QComboBox::drop-down {{ border: none; padding-right: 8px; }}

    QComboBox QAbstractItemView {{
        background-color: {c['surface']};
        border: 1px solid {c['border']};
        selection-background-color: {c['accent_dim']};
        selection-color: {c['accent']};
        border-radius: 6px;
    }}

    /* ── Sliders ── */
    QSlider::groove:horizontal {{
        height: 5px;
        background: {c['border']};
        border-radius: 3px;
    }}

    QSlider::handle:horizontal {{
        background: {c['accent']};
        width: 14px;
        height: 14px;
        margin: -5px 0;
        border-radius: 7px;
        border: 2px solid {c['background']};
    }}

    QSlider::handle:horizontal:hover {{
        background: {c['accent_light']};
    }}

    QSlider::sub-page:horizontal {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 {c['accent_dim']}, stop:1 {c['accent']}
        );
        border-radius: 3px;
    }}

    /* ── Checkbox ── */
    QCheckBox {{ spacing: 8px; color: {c['text_primary']}; }}

    QCheckBox::indicator {{
        width: 17px; height: 17px;
        border-radius: 5px;
        border: 1px solid {c['border']};
        background: {c['surface']};
    }}

    QCheckBox::indicator:hover {{ border: 1px solid {c['accent']}; }}

    QCheckBox::indicator:checked {{
        background: {c['accent']};
        border: 1px solid {c['accent']};
    }}

    /* ── Tables ── */
    QTableWidget {{
        background-color: transparent;
        border: none;
        gridline-color: {c['border']};
        color: {c['text_primary']};
    }}

    QHeaderView::section {{
        background-color: {c['surface']};
        color: {c['text_secondary']};
        border: none;
        border-bottom: 1px solid {c['border']};
        padding: 7px 6px;
        font-weight: 600;
        font-size: 9pt;
        letter-spacing: 0.5px;
    }}

    QTableWidget::item {{
        padding: 5px 4px;
        border-bottom: 1px solid {c['border']};
    }}

    QTableWidget::item:selected {{
        background-color: rgba(0, 200, 180, 0.10);
        color: {c['text_primary']};
    }}

    /* ── Scrollbars ── */
    QScrollArea {{ border: none; background: transparent; }}

    QScrollBar:vertical {{
        background: transparent; width: 5px; margin: 4px 1px;
    }}
    QScrollBar::handle:vertical {{
        background: {c['border']}; border-radius: 3px; min-height: 20px;
    }}
    QScrollBar::handle:vertical:hover {{ background: {c['accent']}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}

    QScrollBar:horizontal {{
        background: transparent; height: 5px; margin: 1px 4px;
    }}
    QScrollBar::handle:horizontal {{
        background: {c['border']}; border-radius: 3px; min-width: 20px;
    }}
    QScrollBar::handle:horizontal:hover {{ background: {c['accent']}; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}

    /* ── Progress bars ── */
    QProgressBar {{
        background-color: {c['border']};
        border: none; border-radius: 4px;
        text-align: center; color: transparent;
        height: 7px; max-height: 7px;
    }}
    QProgressBar::chunk {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 {c['accent_dim']}, stop:1 {c['accent']}
        );
        border-radius: 4px;
    }}

    /* ── Tooltips ── */
    QToolTip {{
        background-color: {c['surface_hover']};
        color: {c['text_primary']};
        border: 1px solid {c['border']};
        border-radius: 6px;
        padding: 6px 8px;
        font-size: 10pt;
    }}

    QDialog {{ background-color: {c['background']}; }}

    QTextEdit {{
        background-color: {c['surface']};
        border: 1px solid {c['border']};
        border-radius: 8px;
        color: {c['text_primary']};
        font-family: "JetBrains Mono", monospace;
        font-size: 10pt;
        padding: 4px;
    }}

    QLabel {{ background: transparent; }}
    """


GLOBAL_QSS = build_global_qss()
