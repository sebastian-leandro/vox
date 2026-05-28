"""Qt stylesheet constants for the application UI."""

# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------
HEADER_LABEL_STYLE = (
    "QLabel{color:rgba(142,142,147,255);font-size:9px;"
    "font-weight:700;letter-spacing:1px;background:transparent;border:none;}"
)

TEXT_EDIT_STYLE = (
    "QTextEdit{background:transparent;color:white;border:none;"
    "font-size:13px;selection-background-color:rgba(0,122,255,100);}"
    "QScrollBar:vertical{background:transparent;width:4px;}"
    "QScrollBar::handle:vertical{background:rgba(255,255,255,30);"
    "border-radius:2px;min-height:16px;}"
    "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}"
)

COPY_BTN_DEFAULT_STYLE = (
    "QPushButton{background:rgba(0,122,255,200);color:white;"
    "border:none;border-radius:6px;padding:2px 10px;"
    "font-size:11px;font-weight:600;}"
    "QPushButton:hover{background:rgba(0,122,255,255);}"
)

COPY_BTN_COPIED_STYLE = (
    "QPushButton{background:rgba(52,199,89,220);color:white;"
    "border:none;border-radius:6px;padding:2px 10px;"
    "font-size:11px;font-weight:600;}"
)

# ---------------------------------------------------------------------------
# Settings gear button (main window)
# ---------------------------------------------------------------------------
SETTINGS_GEAR_STYLE = (
    "QPushButton{background:rgba(255,255,255,15);color:rgba(200,200,205,220);"
    "border:none;border-radius:6px;font-size:14px;padding:0;}"
    "QPushButton:hover{background:rgba(255,255,255,30);}"
)

# ---------------------------------------------------------------------------
# Settings dialog
# ---------------------------------------------------------------------------
SETTINGS_DIALOG_STYLE = (
    "QDialog{background:rgb(28,28,30);border:1px solid rgba(58,58,60,180);"
    "border-radius:14px;}"
)

SETTINGS_TITLE_STYLE = (
    "QLabel{color:rgba(142,142,147,255);font-size:10px;"
    "font-weight:700;letter-spacing:1.5px;background:transparent;}"
)

SETTINGS_LABEL_STYLE = (
    "QLabel{color:rgba(220,220,225,240);font-size:12px;"
    "font-weight:600;background:transparent;}"
)

SETTINGS_COMBO_STYLE = (
    "QComboBox{background:rgba(44,44,46,255);color:white;"
    "border:1px solid rgba(68,68,70,200);border-radius:8px;"
    "padding:6px 10px;font-size:12px;}"
    "QComboBox:hover{border-color:rgba(0,122,255,180);}"
    "QComboBox::drop-down{subcontrol-origin:padding;subcontrol-position:top right;"
    "border:none;width:24px;}"
    # The arrow is a hand-built CSS triangle: width/height 0 + colored
    # bottom-pointing borders. Without width:0/height:0 the borders form a
    # trapezoid that renders as a tiny square. Centered with margins.
    "QComboBox::down-arrow{image:none;width:0;height:0;"
    "border-left:4px solid transparent;border-right:4px solid transparent;"
    "border-top:5px solid rgba(180,180,185,220);"
    "margin-right:10px;margin-top:2px;}"
    "QComboBox QAbstractItemView{background:rgb(44,44,46);color:white;"
    "border:1px solid rgba(68,68,70,200);border-radius:8px;"
    "selection-background-color:rgba(0,122,255,180);padding:4px;}"
)

SETTINGS_INPUT_STYLE = (
    "QLineEdit{background:rgba(44,44,46,255);color:white;"
    "border:1px solid rgba(68,68,70,200);border-radius:8px;"
    "padding:6px 10px;font-size:12px;}"
    "QLineEdit:focus{border-color:rgba(0,122,255,180);}"
)

SETTINGS_BTN_SAVE_STYLE = (
    "QPushButton{background:rgba(0,122,255,200);color:white;"
    "border:none;border-radius:8px;padding:8px 0;font-size:12px;"
    "font-weight:600;}"
    "QPushButton:hover{background:rgba(0,122,255,255);}"
)

SETTINGS_BTN_CANCEL_STYLE = (
    "QPushButton{background:rgba(58,58,60,200);color:rgba(200,200,205,220);"
    "border:none;border-radius:8px;padding:8px 0;font-size:12px;"
    "font-weight:600;}"
    "QPushButton:hover{background:rgba(68,68,70,255);}"
)

# ---------------------------------------------------------------------------
# Pill — small persistent status widget. Same iOS-dark palette as MainWindow
# but flatter (no header card, single line).
# ---------------------------------------------------------------------------
PILL_GEAR_STYLE = (
    "QPushButton{background:transparent;color:rgba(180,180,185,200);"
    "border:none;border-radius:5px;font-size:13px;padding:0;}"
    "QPushButton:hover{background:rgba(255,255,255,25);"
    "color:rgba(220,220,225,255);}"
)

PILL_LABEL_STYLE = (
    "QLabel{color:rgba(230,230,235,235);font-size:11px;"
    "font-weight:500;background:transparent;border:none;}"
)

# ---------------------------------------------------------------------------
# SettingsWindow (tabbed dialog, replaces the older SettingsDialog).
# The frame background is painted manually in SettingsWindow.paintEvent because
# QSS border-radius doesn't clip the underlying WM rectangle without
# WA_TranslucentBackground + paint. We keep only the inner styles here.
# ---------------------------------------------------------------------------

# QTabWidget: flat strip of pill-shaped buttons, no rounded panes.
SETTINGS_TABS_STYLE = (
    "QTabWidget::pane{border:none;top:-1px;background:transparent;}"
    "QTabBar::tab{background:transparent;color:rgba(180,180,185,220);"
    "padding:8px 16px;margin-right:4px;border:1px solid transparent;"
    "border-radius:8px;font-size:12px;font-weight:600;}"
    "QTabBar::tab:hover{background:rgba(255,255,255,12);"
    "color:rgba(230,230,235,255);}"
    "QTabBar::tab:selected{background:rgba(0,122,255,180);"
    "color:white;}"
)

# Close button (top-right ✕)
SETTINGS_CLOSE_BTN_STYLE = (
    "QPushButton{background:transparent;color:rgba(180,180,185,200);"
    "border:none;border-radius:6px;font-size:14px;padding:0;}"
    "QPushButton:hover{background:rgba(255,69,58,180);"
    "color:white;}"
)

# Sub-section card inside a tab (used by the VRAM panel)
SETTINGS_CARD_STYLE = (
    "QFrame{background:rgba(44,44,46,140);border:1px solid rgba(58,58,60,160);"
    "border-radius:10px;}"
)

# Plain progress bar — green chunk, dark track. Used by VRAM panel.
SETTINGS_PROGRESS_STYLE = (
    "QProgressBar{background:rgba(58,58,60,200);border:none;border-radius:5px;"
    "height:10px;text-align:center;color:transparent;}"
    "QProgressBar::chunk{background:rgba(52,199,89,220);border-radius:5px;}"
)

# Checkbox tuned for our dark theme (Qt's native draws white-on-white).
SETTINGS_CHECKBOX_STYLE = (
    "QCheckBox{color:rgba(220,220,225,240);font-size:12px;"
    "background:transparent;spacing:8px;}"
    "QCheckBox::indicator{width:16px;height:16px;border-radius:4px;"
    "border:1px solid rgba(120,120,128,200);background:rgba(44,44,46,255);}"
    "QCheckBox::indicator:hover{border-color:rgba(0,122,255,180);}"
    "QCheckBox::indicator:checked{background:rgba(0,122,255,220);"
    "border-color:rgba(0,122,255,255);}"
)
