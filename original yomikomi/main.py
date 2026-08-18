"""Application entry point."""

import ctypes
import os
import sys

from config import resource_path
from gui.main_window import YomiKomiTana
from qt_compat import QApplication, QIcon, QStyleFactory


def main() -> None:
    myappid = "yomikomi.tana.manga.v1.0"
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
    except Exception:
        pass

    app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create("Fusion"))
    app.setApplicationName("YomiKomi Tana 1.0.0")
    app.setApplicationVersion("1.0.0")

    icon_path = resource_path("icon.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = YomiKomiTana()
    window.show()
    sys.exit(app.exec())
