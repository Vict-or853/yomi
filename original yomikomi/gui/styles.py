"""Qt stylesheet for the YomiKomi Tana interface."""

APP_STYLESHEET = """
    QMainWindow { background: #202327; }
    QWidget {
        color: #e7e9ee;
        font-family: 'Segoe UI', Arial;
        font-size: 12px;
    }
    QLabel#AppTitle {
        color: #eef6ff;
        background: #282e36;
        border-left: 4px solid #59b6e8;
        border-radius: 6px;
        padding: 8px 10px;
        margin: 2px 0 4px 0;
        font-weight: 700;
    }
    QScrollArea#SideScroll {
        background: #202327;
        border: none;
    }
    QWidget#SideScrollViewport { background: #202327; }
    QWidget#SidePanel { background: #202327; }
    QGroupBox {
        background: #282c31;
        font-weight: bold;
        border: 1px solid #414955;
        border-radius: 7px;
        margin-top: 18px;
        padding: 16px 10px 10px 10px;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 10px;
        top: 4px;
        padding: 2px 9px;
        color: #d8efff;
        background: #253141;
        border: 1px solid #456579;
        border-radius: 6px;
    }
    QLabel { background: transparent; }
    QLineEdit, QDoubleSpinBox {
        background: #353941;
        border: 1px solid #555d68;
        padding: 5px;
        border-radius: 4px;
        color: white;
        selection-background-color: #2f81f7;
    }
    QLineEdit:hover, QDoubleSpinBox:hover { border: 1px solid #58a6ff; }
    QLineEdit#no_hover:hover { border: 1px solid #555d68; }
    QLineEdit:focus, QDoubleSpinBox:focus {
        border: 1px solid #58a6ff;
        background: #3b4049;
    }
    QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
        background: #353941;
        border: none;
        width: 16px;
        border-left: 1px solid #555d68;
    }
    QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover { background: #464d57; }
    QListWidget {
        background: #353941;
        border: 1px solid #555d68;
        border-radius: 4px;
        padding: 3px;
    }
    QListWidget::item {
        border-radius: 4px;
        padding: 4px;
    }
    QListWidget::item:selected { background: #2f81f7; color: white; }
    QProgressBar {
        background: #1f242b;
        color: #dce7f5;
        border: 1px solid #556171;
        text-align: center;
        border-radius: 6px;
        min-height: 16px;
        max-height: 16px;
    }
    QProgressBar::chunk {
        background: #35b66b;
        border-radius: 5px;
        margin: 2px;
    }
    QCheckBox { spacing: 6px; }
    QCheckBox::indicator {
        width: 15px;
        height: 15px;
        border: 1px solid #606975;
        border-radius: 3px;
        background: #353941;
    }
    QCheckBox::indicator:hover { border: 1px solid #58a6ff; }
    QCheckBox::indicator:checked { background: #2f81f7; border-color: #58a6ff; }
    QComboBox {
        background-color: #353941;
        color: #e7e9ee;
        border: 1px solid #555d68;
        border-radius: 5px;
        padding: 5px 30px 5px 8px;
    }
    QComboBox:hover { border: 1px solid #58a6ff; }
    QComboBox::drop-down {
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 28px;
        background: #303640;
        border-left: 1px solid #4b5563;
        border-top-right-radius: 5px;
        border-bottom-right-radius: 5px;
    }
    QComboBox::down-arrow {
        image: url(__CHEVRON_DOWN__);
        width: 14px;
        height: 14px;
    }
    QComboBox#LangCombo {
        padding-left: 8px;
        padding-right: 20px;
    }
    QComboBox#LangCombo::drop-down {
        width: 22px;
    }
    QComboBox QAbstractItemView,
    QListView#ComboPopup {
        background-color: #2b3038;
        color: #e7e9ee;
        border: 1px solid #566171;
        border-radius: 0px;
        padding: 3px;
        selection-background-color: #2f81f7;
        selection-color: white;
        outline: 0px;
    }
    QListView#ComboPopup::item {
        min-height: 24px;
        padding: 5px 8px;
        border: none;
    }
    QListView#ComboPopup::item:hover,
    QListView#ComboPopup::item:selected {
        background: #2f81f7;
        color: white;
    }
    QPushButton {
        background: #2f81f7;
        color: white;
        border-radius: 5px;
        padding: 7px 10px;
        border: none;
        min-height: 25px;
        font-weight: 600;
    }
    QPushButton:hover { background: #1f6feb; }
    QPushButton:pressed {
        background: #1a5fb4;
        padding-top: 8px;
        padding-bottom: 6px;
    }
    QPushButton:checked {
        background: #1f6feb;
        border: 1px solid #79c0ff;
    }
    QMessageBox, QFileDialog { background-color: #242629; }
    QMessageBox QLabel, QFileDialog QLabel {
        color: #e7e9ee;
        background-color: transparent;
    }
    QToolTip {
        color: #ffffff;
        background-color: #1f2328;
        border: 1px solid #58a6ff;
        padding: 6px;
        border-radius: 4px;
        font-family: 'Segoe UI', Arial;
    }
    QScrollBar:vertical {
        background: transparent;
        width: 10px;
        margin: 4px 0 4px 0;
    }
    QScrollBar::handle:vertical {
        background: #4d5663;
        border-radius: 5px;
        min-height: 32px;
    }
    QScrollBar::handle:vertical:hover { background: #657184; }
    QScrollBar::add-line:vertical,
    QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical,
    QScrollBar::sub-page:vertical {
        border: none;
        background: transparent;
        height: 0px;
    }
"""
