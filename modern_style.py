"""Fluent-inspired light styling for the Qt desktop app."""
STYLE = '''
QWidget { font-family: "Microsoft YaHei UI", "Segoe UI"; font-size:15px; color:#243730; }
QMainWindow, QWidget#shell, QStackedWidget { background:#f6f8f7; }
QFrame#sidebar { background:#edf3f0; border-right:1px solid #e0e8e3; }
QFrame#card { background:white; border:1px solid #e3eae6; border-radius:16px; }
QLabel { background:transparent; border:none; }
QLabel[role="title"] { font-size:28px; font-weight:600; color:#193b2c; }
QLabel[role="subtitle"] { color:#5b6e62; font-size:14px; }
QLabel[role="metric"] { font-size:32px; font-weight:600; }
QLabel[role="section"] { font-size:17px; font-weight:600; }
QLabel[role="badge"] { background:#e0f1e7; color:#177257; border-radius:12px; padding:6px 12px; font-size:12px; }
QPushButton { background:white; border:1px solid #dce5df; border-radius:8px; padding:10px 16px; min-height:20px; }
QPushButton:hover { background:#edf5f0; border-color:#c8dbcf; }
QPushButton:pressed { background:#dfede4; }
QPushButton:disabled { color:#9ca8a1; background:#f2f5f3; }
QPushButton[primary="true"] { background:#18775d; color:white; border:1px solid #18775d; font-weight:600; }
QPushButton[primary="true"]:hover { background:#11634c; }
QPushButton[nav="true"] { text-align:left; background:transparent; border:none; border-radius:9px; padding:13px 16px; font-size:15px; }
QPushButton[nav="true"]:checked { background:#d7eadd; color:#126047; font-weight:600; }
QPushButton[nav="true"]:hover { background:#e1ece5; }
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDateEdit, QTimeEdit { background:white; border:1px solid #d7e1db; border-radius:7px; padding:9px 11px; selection-background-color:#c7e5d5; selection-color:#153c2b; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus, QTimeEdit:focus { border:1px solid #1b8969; }
QComboBox::drop-down { border:none; width:26px; }
QComboBox QAbstractItemView { background:white; selection-background-color:#e1f0e7; color:#243730; outline:0; border:1px solid #dae4dd; }
QCheckBox { spacing:10px; }
QCheckBox::indicator { width:18px; height:18px; border:1px solid #aebfb4; border-radius:5px; background:white; }
QCheckBox::indicator:checked { background:#18775d; border-color:#18775d; image:none; }
QTableWidget { background:white; alternate-background-color:#fafcfb; border:none; gridline-color:transparent; selection-background-color:#e0f0e6; selection-color:#193c2c; outline:none; }
QTableWidget::item { padding:8px; border-bottom:1px solid #eef2ef; }
QHeaderView::section { background:#f6f9f7; border:none; border-bottom:1px solid #e5ece7; padding:12px 8px; color:#5b6e62; font-size:13px; }
QScrollBar:vertical { background:transparent; width:9px; margin:2px; }
QScrollBar::handle:vertical { background:#ccd8d0; border-radius:3px; min-height:30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QDialog, QMessageBox { background:#f6f8f7; }
QMenu { background:white; border:1px solid #e1e7e3; border-radius:8px; padding:6px; }
QMenu::item { padding:9px 24px; border-radius:5px; }
QMenu::item:selected { background:#e4f1e9; }
QToolTip { color:#20392c; background:#f4faf6; border:1px solid #d4e3d8; padding:7px; }
'''
