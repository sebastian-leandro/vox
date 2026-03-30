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
    "QComboBox::drop-down{border:none;width:24px;}"
    "QComboBox::down-arrow{image:none;border-left:4px solid transparent;"
    "border-right:4px solid transparent;border-top:5px solid rgba(180,180,185,200);"
    "margin-right:8px;}"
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
