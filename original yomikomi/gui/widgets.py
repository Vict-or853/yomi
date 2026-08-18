"""Reusable Qt widgets for the main window."""

from qt_compat import QLabel, QGroupBox, QMouseEvent, QSizePolicy, QVBoxLayout, Qt, QLineEdit, Signal

class ClickableLineEdit(QLineEdit):
    clicked = Signal()
    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.MouseButton.LeftButton: self.clicked.emit()
        super().mousePressEvent(e)

class VirtualEReader(QGroupBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTitle("") 
        self.setStyleSheet("""
            QGroupBox {
                background-color: #151515;
                border-radius: 14px;
                border: 1px solid #050505;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 42)
        
        self.screen_widget = QLabel("Sin Imagen")
        self.screen_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.screen_widget.setStyleSheet("""
            background-color: #c4c4c4;
            color: #555;
            border-radius: 2px;
            border: 1px solid #050505;
        """)
        self.screen_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        self.brand_label = QLabel("YomiKomi", self)
        self.brand_label.setStyleSheet("color: #3f444a; font-family: Arial; font-weight: bold; font-size: 13px; background: transparent; border: none;")
        self.brand_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        layout.addWidget(self.screen_widget)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.brand_label.setGeometry(0, self.height() - 36, self.width(), 24)

    def set_pixmap(self, pixmap):
        if pixmap and not pixmap.isNull():
            scaled = pixmap.scaled(self.screen_widget.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.screen_widget.setPixmap(scaled)
            self.screen_widget.setText("")
        else:
            self.screen_widget.clear()
            self.screen_widget.setText("Sin Imagen")
