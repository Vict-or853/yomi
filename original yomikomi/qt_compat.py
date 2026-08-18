"""Qt binding compatibility layer.

The application prefers PyQt6 when it is installed, and falls back to PySide6.
Keeping Qt imports behind this module lets the UI be moved between bindings
without changing the rest of the codebase.
"""

try:  # PyQt requested by the UI refactor.
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QFileDialog, QMessageBox,
        QLabel, QListWidget, QListWidgetItem, QListView, QPushButton, QHBoxLayout,
        QVBoxLayout, QLineEdit, QProgressBar, QSizePolicy,
        QGridLayout, QGroupBox, QCheckBox, QComboBox, QDoubleSpinBox,
        QScrollArea, QStackedWidget, QAbstractItemView, QStyleFactory, QDialog,
        QFrame,
    )
    from PyQt6.QtGui import (
        QPixmap, QKeySequence, QAction, QFont, QMouseEvent,
        QIcon, QPainter, QPen, QBrush, QColor, QImage, QDesktopServices,
    )
    from PyQt6.QtCore import QSize, QThread, pyqtSignal as Signal, QSettings, QUrl, Qt

    QT_API = "PyQt6"
except ImportError:  # Existing runtime dependency in the original project.
    from PySide6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QFileDialog, QMessageBox,
        QLabel, QListWidget, QListWidgetItem, QListView, QPushButton, QHBoxLayout,
        QVBoxLayout, QLineEdit, QProgressBar, QSizePolicy,
        QGridLayout, QGroupBox, QCheckBox, QComboBox, QDoubleSpinBox,
        QScrollArea, QStackedWidget, QAbstractItemView, QStyleFactory, QDialog,
        QFrame,
    )
    from PySide6.QtGui import (
        QPixmap, QKeySequence, QAction, QFont, QMouseEvent,
        QIcon, QPainter, QPen, QBrush, QColor, QImage, QDesktopServices,
    )
    from PySide6.QtCore import QSize, QThread, Signal, QSettings, QUrl, Qt

    QT_API = "PySide6"
