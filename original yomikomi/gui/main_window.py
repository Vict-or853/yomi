"""Main YomiKomi Tana window."""

import json
import os
import re
import shutil
import sys
import tempfile

from config import AppConfig, AppConstants, I18N, resource_path
from core.archive_worker import (
    ArchiveManager,
    ChapterParser,
    configure_unrar_tool,
    find_images_in_path,
    rarfile,
)
from core.threads import AddCoversThread, CreateEpubThread, OrganizeThread
from gui.styles import APP_STYLESHEET
from gui.widgets import ClickableLineEdit, VirtualEReader
from qt_compat import (
    QAction, QApplication, QAbstractItemView, QCheckBox, QColor, QComboBox,
    QDesktopServices, QDoubleSpinBox, QFileDialog, QFont, QGridLayout,
    QFrame, QGroupBox, QHBoxLayout, QIcon, QKeySequence, QLabel, QLineEdit,
    QListView,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPixmap,
    QProgressBar, QPushButton, QScrollArea, QSize, QSizePolicy, QStackedWidget, Qt,
    QUrl, QVBoxLayout, QWidget,
)

class YomiKomiTana(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YomiKomi Tana 1.0.0")
        self.setMinimumSize(1050, 650) 
        self.resize(1085, 890)         
    
        screen = QApplication.primaryScreen().availableGeometry()
        x = (screen.width() - self.width()) // 2
        y = (screen.height() - self.height()) // 2
        self.move(x, y)

        self.setAcceptDrops(True)
        self.config = AppConfig()
        saved_lang = str(self.config.settings.value("app_lang", "es"))
        I18N.CURRENT_LANG = saved_lang
        self.src_path = self.config.get_last_path("src", "")
        self.dst_path = self.config.get_last_path("dst", "")
        self.volumes = self.config.load_volumes()
        self.chapters = []
        self.current_images = []
        self.current_index = 0
        self.current_org_thread = None
        self.current_covers_thread = None
        self.current_epub_thread = None
        
        self._create_ui()
        self._create_actions()
        self._apply_style()
        self._load_user_prefs()
        self.clean_stale_temps()
        self.check_dependencies()
        self._refresh_volumes_list()
        self.validate_path(self.src_edit)
        self.validate_path(self.dst_edit)
        self.validate_path(self.covers_edit)

    def _create_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)
        
        screen_width = QApplication.primaryScreen().availableGeometry().width()
        if screen_width >= 1920:
            left_width = 290
            right_width = 280
        else:
            left_width = 260
            right_width = 260
        
        self.left_panel = QWidget()
        self.left_panel.setObjectName("SidePanel")
        self.left_panel.setFixedWidth(left_width)
        l_layout = QVBoxLayout(self.left_panel)
        l_layout.setContentsMargins(0, 0, 0, 0)
        l_layout.setSpacing(10)
        
        # --- TÍTULO Y SELECTOR DE IDIOMA ---
        header_layout = QHBoxLayout()
        title = QLabel("YomiKomi Tana")
        title.setObjectName("AppTitle")
        title.setFont(QFont("Segoe UI", 14, QFont.Weight.DemiBold))
        title.setMinimumWidth(0)
        title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        header_layout.addWidget(title, 1)
        
        self.lang_combo = QComboBox()
        self.lang_combo.setObjectName("LangCombo")
        self.lang_combo.addItems(["ES", "EN"])
        self._polish_combo(self.lang_combo)
        self.lang_combo.setFixedWidth(80)
        if I18N.CURRENT_LANG == "en": self.lang_combo.setCurrentIndex(1)
        self.lang_combo.currentIndexChanged.connect(self.change_language)
        header_layout.addWidget(self.lang_combo)
        l_layout.addLayout(header_layout)
        # -----------------------------------

        g_path = QGroupBox(I18N.tr("grp_paths"))
        lp = QVBoxLayout(g_path)
        btn_import_archive = QPushButton(I18N.tr("btn_open_archive"))
        btn_import_archive.setStyleSheet("""
            QPushButton { background-color: #e83e8c; color: white; font-weight: bold; padding: 6px 10px; border-radius: 4px; }
            QPushButton:hover { background-color: #d63384; }
            QPushButton:pressed { background-color: #b81d66; }
        """)
        btn_import_archive.clicked.connect(self.load_archive_as_project)
        lp.addWidget(btn_import_archive)
        
        lp.addWidget(QLabel(I18N.tr("lbl_src_folder")))
        self.src_edit = ClickableLineEdit()
        self.src_edit.setObjectName("no_hover")
        self.src_edit.setText(self.src_path)
        self.src_edit.clicked.connect(self.browse_source)
        self.src_edit.textChanged.connect(lambda: self.validate_path(self.src_edit))
        lp.addWidget(self.src_edit)
        
        lp.addWidget(QLabel(I18N.tr("lbl_dst_folder")))
        self.dst_edit = ClickableLineEdit()
        self.dst_edit.setObjectName("no_hover")
        self.dst_edit.setText(self.dst_path)
        self.dst_edit.clicked.connect(self.browse_destination)
        self.dst_edit.textChanged.connect(lambda: self.validate_path(self.dst_edit))
        lp.addWidget(self.dst_edit)
        l_layout.addWidget(g_path)
       
        g_vol = QGroupBox(I18N.tr("grp_volumes"))
        lv = QVBoxLayout(g_vol)
        lv.addWidget(QLabel(I18N.tr("lbl_manga_title")))
        self.manga_title_entry = QLineEdit()
        self.manga_title_entry.setPlaceholderText(I18N.tr("ph_manga_title"))
        lv.addWidget(self.manga_title_entry)
        gl = QGridLayout()
        gl.addWidget(QLabel(I18N.tr("lbl_vol_num")), 0, 0)
        self.vol_number_entry = QLineEdit()
        self.vol_number_entry.setMaximumWidth(60)
        self.vol_number_entry.setText("1")
        gl.addWidget(self.vol_number_entry, 1, 0)
        gl.addWidget(QLabel(I18N.tr("lbl_start")), 0, 1)
        self.vol_start_entry = QLineEdit()
        self.vol_start_entry.setMaximumWidth(80)
        self.vol_start_entry.textChanged.connect(self.auto_complete_end)
        gl.addWidget(self.vol_start_entry, 1, 1)
        gl.addWidget(QLabel(I18N.tr("lbl_end")), 0, 2)
        self.vol_end_entry = QLineEdit()
        self.vol_end_entry.setMaximumWidth(80)
        gl.addWidget(self.vol_end_entry, 1, 2)
        lv.addLayout(gl)
        bh = QHBoxLayout()
        b_add = QPushButton(I18N.tr("btn_add_update"))
        b_add.clicked.connect(self.add_update_volume)
        bh.addWidget(b_add)
        b_del = QPushButton(I18N.tr("btn_delete"))
        b_del.setStyleSheet("""
            QPushButton { background-color: #dc3545; color: white; font-weight: bold; border-radius: 4px; padding: 6px; }
            QPushButton:hover { background-color: #c82333; }
            QPushButton:pressed { background-color: #bd2130; }
        """)
        b_del.clicked.connect(self.delete_volume)
        bh.addWidget(b_del)
        lv.addLayout(bh)
        lv.addWidget(QLabel(I18N.tr("lbl_configured_vols")))
        self.volumes_list = QListWidget()
        self.volumes_list.setMinimumHeight(120)
        self.volumes_list.itemClicked.connect(self.on_volume_selected)
        lv.addWidget(self.volumes_list)
        b_org = QPushButton(I18N.tr("btn_organize"))
        b_org.setStyleSheet("""
            QPushButton { background-color: #28a745; color: white; font-weight: bold; border-radius: 4px; padding: 6px; }
            QPushButton:hover { background-color: #218838; }
            QPushButton:pressed { background-color: #1e7e34; }
        """)
        b_org.clicked.connect(self.organize_now)
        lv.addWidget(b_org)
        self.status_label = QLabel(I18N.tr("lbl_ready"))
        lv.addWidget(self.status_label)
        l_layout.addWidget(g_vol)

        g_cov = QGroupBox(I18N.tr("grp_covers"))
        lc = QVBoxLayout(g_cov)
        lc.addWidget(QLabel(I18N.tr("lbl_covers_folder")))
        self.covers_edit = ClickableLineEdit()
        self.covers_edit.setObjectName("no_hover")
        self.covers_edit.clicked.connect(self.browse_covers_folder)
        self.covers_edit.textChanged.connect(lambda: self.validate_path(self.covers_edit))
        lc.addWidget(self.covers_edit)
        self.cover_position_checkbox = QCheckBox(I18N.tr("chk_first_img_cover"))
        self.cover_position_checkbox.setChecked(True)
        lc.addWidget(self.cover_position_checkbox)
        b_cov = QPushButton(I18N.tr("btn_add_covers"))
        b_cov.setStyleSheet("""
            QPushButton { background-color: #17a2b8; color: white; font-weight: bold; border-radius: 4px; padding: 6px; }
            QPushButton:hover { background-color: #138496; }
            QPushButton:pressed { background-color: #117a8b; }
        """)
        b_cov.clicked.connect(self.add_covers_to_volumes)
        lc.addWidget(b_cov)
        self.covers_progress = QProgressBar()
        lc.addWidget(self.covers_progress)
        self.covers_status_label = QLabel(I18N.tr("lbl_ready"))
        lc.addWidget(self.covers_status_label)
        l_layout.addWidget(g_cov)
        l_layout.addStretch(1)
        self.left_scroll = self._build_side_scroll(self.left_panel, left_width)
        main_layout.addWidget(self.left_scroll)

        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(10)
        g_prev = QGroupBox(I18N.tr("grp_preview"))
        cpl = QVBoxLayout(g_prev)
        
        header_prev = QHBoxLayout()
        self.btn_single_view = QPushButton(I18N.tr("btn_single_view"))
        self.btn_single_view.setCheckable(True)
        self.btn_single_view.setChecked(True)
        self.btn_single_view.clicked.connect(lambda: self.switch_view(0))
        self.btn_grid_view = QPushButton(I18N.tr("btn_grid_view"))
        self.btn_grid_view.setCheckable(True)
        self.btn_grid_view.clicked.connect(lambda: self.switch_view(1))
        header_prev.addWidget(self.btn_single_view)
        header_prev.addWidget(self.btn_grid_view)
        header_prev.addStretch()
        cpl.addLayout(header_prev)

        self.stacked_preview = QStackedWidget()

        page_single = QWidget()
        ps_layout = QVBoxLayout(page_single)
        ps_layout.setContentsMargins(8, 8, 8, 8)
        ps_layout.setSpacing(8)
        
        self.ereader_view = VirtualEReader() 
        self.ereader_view.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        h_container = QHBoxLayout()
        h_container.addStretch()
        h_container.addWidget(self.ereader_view, 0, Qt.AlignmentFlag.AlignCenter)
        h_container.addStretch()
        ps_layout.addLayout(h_container, 1) 
        
        self.image_label = QLabel(I18N.tr("lbl_select_chapter"))
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        ps_layout.addWidget(self.image_label)
        nav = QHBoxLayout()
        self.btn_prev = QPushButton("◀")
        self.btn_prev.clicked.connect(self.prev_image)
        nav.addWidget(self.btn_prev)
        self.image_counter = QLabel("0/0")
        self.image_counter.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nav.addWidget(self.image_counter)
        self.btn_next = QPushButton("▶")
        self.btn_next.clicked.connect(self.next_image)
        nav.addWidget(self.btn_next)
        ps_layout.addLayout(nav)
        b_del_s = QPushButton(I18N.tr("btn_del_current_img"))
        b_del_s.setStyleSheet("""
            QPushButton { background-color: #dc3545; color: white; font-weight: bold; border-radius: 4px; padding: 6px; }
            QPushButton:hover { background-color: #c82333; }
            QPushButton:pressed { background-color: #bd2130; }
        """)
        b_del_s.clicked.connect(self.delete_image)
        ps_layout.addWidget(b_del_s)
        
        page_grid = QWidget()
        pg_layout = QVBoxLayout(page_grid)
        self.grid_list = QListWidget()
        self.grid_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.grid_list.setIconSize(QSize(100, 140))
        self.grid_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.grid_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.grid_list.setSpacing(10)
        pg_layout.addWidget(self.grid_list)
        b_del_g = QPushButton(I18N.tr("btn_del_selected"))
        b_del_g.setStyleSheet("""
            QPushButton { background-color: #dc3545; color: white; font-weight: bold; border-radius: 4px; padding: 6px; }
            QPushButton:hover { background-color: #c82333; }
            QPushButton:pressed { background-color: #bd2130; }
        """)
        b_del_g.clicked.connect(self.delete_grid_items)
        pg_layout.addWidget(b_del_g)

        self.stacked_preview.addWidget(page_single)
        self.stacked_preview.addWidget(page_grid)
        cpl.addWidget(self.stacked_preview)
        cl.addWidget(g_prev)
        main_layout.addWidget(center, 1)

        self.right_panel = QWidget()
        self.right_panel.setObjectName("SidePanel")
        self.right_panel.setFixedWidth(right_width)
        rl = QVBoxLayout(self.right_panel)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(10)
        
        g_ch = QGroupBox(I18N.tr("grp_chapters"))
        rcl = QVBoxLayout(g_ch)
        self.detect_info = QLabel(I18N.tr("lbl_0_chapters"))
        rcl.addWidget(self.detect_info)
        self.chapters_list = QListWidget()
        self.chapters_list.currentItemChanged.connect(lambda current, previous: self.on_chapter_selected(current))
        rcl.addWidget(self.chapters_list)
        btn_clean_layout = QHBoxLayout()
        
        b_clr = QPushButton(I18N.tr("btn_clean"))
        b_clr.clicked.connect(self.clear_current_work)
        b_clr.setStyleSheet("""
            QPushButton { background-color: #ffc107; color: black; font-weight: bold; border-radius: 4px; padding: 6px; }
            QPushButton:hover { background-color: #e0a800; }
            QPushButton:pressed { background-color: #c69500; }
        """)
        btn_clean_layout.addWidget(b_clr)
        b_fin = QPushButton(I18N.tr("btn_finalize"))
        b_fin.clicked.connect(self.finalize_epub_workflow)
        b_fin.setStyleSheet("""
            QPushButton { background-color: #dc3545; color: white; font-weight: bold; border-radius: 4px; padding: 6px; }
            QPushButton:hover { background-color: #c82333; }
            QPushButton:pressed { background-color: #bd2130; }
        """)
        btn_clean_layout.addWidget(b_fin)
        rcl.addLayout(btn_clean_layout)
        rl.addWidget(g_ch)

        g_epub = QGroupBox(I18N.tr("grp_output"))
        rel = QVBoxLayout(g_epub)
        
        rel.addWidget(QLabel(I18N.tr("lbl_format")))
        self.format_combo = QComboBox()
        self.format_combo.addItems(["EPUB (Universal)", "MOBI (Kindle Legacy)", "CBZ (Comic/Manga)"])
        self._polish_combo(self.format_combo)
        self.format_combo.setToolTip(I18N.tr("tt_format")) 
        rel.addWidget(self.format_combo)
        
        rel.addWidget(QLabel(I18N.tr("lbl_device_profile")))
        self.device_combo = QComboBox()
        self.device_combo.addItems(list(AppConstants.DEVICE_PROFILES.keys()))
        self._polish_combo(self.device_combo)
        self.device_combo.setToolTip(I18N.tr("tt_profile")) 
        rel.addWidget(self.device_combo)
        
        rel.addWidget(QLabel(I18N.tr("lbl_author")))
        self.author_edit = QLineEdit()
        self.author_edit.setPlaceholderText(I18N.tr("ph_author"))
        self.author_edit.setToolTip(I18N.tr("tt_author")) 
        rel.addWidget(self.author_edit)
        
        self.chk_series_group = QCheckBox(I18N.tr("chk_series"))
        self.chk_series_group.setChecked(True)
        self.chk_series_group.setToolTip(I18N.tr("tt_series")) 
        rel.addWidget(self.chk_series_group)

        self.chk_split = QCheckBox(I18N.tr("chk_split"))
        self.chk_split.setToolTip(I18N.tr("tt_split")) 
        rel.addWidget(self.chk_split)
        
        self.chk_crop = QCheckBox(I18N.tr("chk_crop"))
        self.chk_crop.setChecked(True)
        self.chk_crop.setToolTip(I18N.tr("tt_crop")) 
        rel.addWidget(self.chk_crop)
        
        self.chk_upscale = QCheckBox(I18N.tr("chk_upscale"))
        self.chk_upscale.setChecked(True)
        self.chk_upscale.setToolTip(I18N.tr("tt_upscale")) 
        rel.addWidget(self.chk_upscale)
        
        self.chk_black = QCheckBox(I18N.tr("chk_black"))
        self.chk_black.setToolTip(I18N.tr("tt_black")) 
        rel.addWidget(self.chk_black)
        
        self.chk_color = QCheckBox(I18N.tr("chk_color"))
        self.chk_color.setToolTip(I18N.tr("tt_color")) 
        rel.addWidget(self.chk_color)
        
        gh = QHBoxLayout()
        lbl_gamma = QLabel(I18N.tr("lbl_gamma"))
        lbl_gamma.setToolTip(I18N.tr("tt_gamma")) 
        gh.addWidget(lbl_gamma)
        
        self.spin_gamma = QDoubleSpinBox()
        self.spin_gamma.setRange(0.1, 5.0)
        self.spin_gamma.setSingleStep(0.1)
        self.spin_gamma.setValue(1.20)
        self.spin_gamma.setToolTip(I18N.tr("tt_gamma")) 
        gh.addWidget(self.spin_gamma)
        rel.addLayout(gh)
        
        self.chk_rtl = QCheckBox(I18N.tr("chk_rtl"))
        self.chk_rtl.setChecked(True)
        self.chk_rtl.setToolTip(I18N.tr("tt_rtl")) 
        rel.addWidget(self.chk_rtl)
        b_epub = QPushButton(I18N.tr("btn_convert"))
        b_epub.setStyleSheet("""
            QPushButton { background-color: #6f42c1; color: white; font-weight: bold; border-radius: 4px; padding: 6px; }
            QPushButton:hover { background-color: #5a359e; }
            QPushButton:pressed { background-color: #522f90; }
        """)
        b_epub.clicked.connect(self.convert_to_epub)
        rel.addWidget(b_epub)
        self.epub_progress = QProgressBar()
        rel.addWidget(self.epub_progress)
        self.epub_status_label = QLabel(I18N.tr("lbl_ready"))
        rel.addWidget(self.epub_status_label)
        rl.addWidget(g_epub)
        rl.addStretch()
        b_kofi = QPushButton()
        b_kofi.setCursor(Qt.CursorShape.PointingHandCursor) # Pone la "manita" para dar clic
        
        kofi_img_path = resource_path("kofi.png") # Tu imagen de Ko-fi
        
        if os.path.exists(kofi_img_path):
            b_kofi.setIcon(QIcon(kofi_img_path))
            b_kofi.setIconSize(QSize(180, 45)) # Puedes ajustar el tamaño aquí
            b_kofi.setStyleSheet("""
                QPushButton { border: none; background: transparent; }
                QPushButton:hover { background-color: rgba(255, 255, 255, 0.1); border-radius: 8px; }
                QPushButton:pressed { background-color: rgba(255, 255, 255, 0.2); }
            """)
        else:
            # Plan B: Si no hay imagen, usa el botón azul nativo con el color de Ko-fi
            b_kofi.setText(I18N.tr("btn_kofi"))
            b_kofi.setStyleSheet("""
                QPushButton { background-color: #00b9fe; color: white; font-weight: bold; border-radius: 4px; padding: 8px; font-size: 13px; }
                QPushButton:hover { background-color: #00a0de; }
            """)
            
        b_kofi.clicked.connect(self.open_kofi)
        rl.addWidget(b_kofi)
        self.right_scroll = self._build_side_scroll(self.right_panel, right_width)
        main_layout.addWidget(self.right_scroll)
        self._fit_ereader_to_preview()
        self._refresh_volumes_list()

    def _build_side_scroll(self, panel, width):
        panel.setMinimumWidth(width)
        panel.setMaximumWidth(width)
        scroll = QScrollArea()
        scroll.setObjectName("SideScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.viewport().setObjectName("SideScrollViewport")
        scroll.setWidget(panel)
        scroll.setFixedWidth(width + 18)
        return scroll

    def _polish_combo(self, combo):
        combo.setView(QListView(combo))
        combo.view().setObjectName("ComboPopup")
        combo.view().setFrameShape(QFrame.Shape.NoFrame)
        combo.setMaxVisibleItems(12)
        combo.setMinimumHeight(30)

    def _create_actions(self):
        for k, f in [(Qt.Key.Key_Left, self.prev_image), (Qt.Key.Key_Right, self.next_image), 
                     (Qt.Key.Key_Delete, self.delete_image), (Qt.Key.Key_Up, self.select_prev_chapter),
                     (Qt.Key.Key_Down, self.select_next_chapter)]:
            a = QAction(self); a.setShortcut(QKeySequence(k)); a.triggered.connect(f); self.addAction(a)

    def _apply_style(self):
        chevron_path = resource_path(os.path.join("gui", "assets", "chevron-down.svg")).replace("\\", "/")
        self.setStyleSheet(APP_STYLESHEET.replace("__CHEVRON_DOWN__", chevron_path))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_ereader_to_preview()

    def showEvent(self, event):
        super().showEvent(event)
        self._fit_ereader_to_preview()

    def _fit_ereader_to_preview(self):
        if not hasattr(self, "ereader_view") or not hasattr(self, "stacked_preview"):
            return

        aspect = 410 / 620
        available_width = max(260, self.stacked_preview.width() - 24)
        available_height = max(390, self.stacked_preview.height() - 92)
        max_width = min(410, available_width)
        max_height = min(620, available_height)

        width_from_height = int(max_height * aspect)
        if width_from_height < max_width:
            target_width = width_from_height
            target_height = max_height
        else:
            target_width = max_width
            target_height = int(target_width / aspect)

        if available_width >= 280 and available_height >= 420:
            target_width = max(280, target_width)
            target_height = max(420, target_height)

        if self.ereader_view.size().width() != target_width or self.ereader_view.size().height() != target_height:
            self.ereader_view.setFixedSize(target_width, target_height)
            if self.current_images and 0 <= self.current_index < len(self.current_images):
                self.ereader_view.set_pixmap(QPixmap(self.current_images[self.current_index]))

    def switch_view(self, index):
        self.stacked_preview.setCurrentIndex(index)
        self.btn_single_view.setChecked(index == 0)
        self.btn_grid_view.setChecked(index == 1)
        if index == 1: self.load_grid_images()

    def load_grid_images(self):
        self.grid_list.clear()
        if not self.current_images: return
        for i, path in enumerate(self.current_images):
            item = QListWidgetItem()
            item.setIcon(QIcon(path))
            item.setText(f"{i+1}")
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.grid_list.addItem(item)

    def load_archive_as_project(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Archivos", "", "Comic (*.cbz *.zip *.cbr *.rar)")
        if files: self.process_files(files)

    def process_files(self, files):
        if not files: return
        
        loaded_count = 0
        self.status_label.setText(f"Procesando {len(files)} archivos...")
        QApplication.processEvents()

        for file_path in sorted(files):
            try:
                filename = os.path.splitext(os.path.basename(file_path))[0]
                vol_num = 1
                v_match = re.search(r'(?:Vol|Tomo|v)\.?\s*(\d+)', filename, re.IGNORECASE)
                if v_match: vol_num = int(v_match.group(1))
                else:
                    nums = re.findall(r'\d+', filename)
                    if nums: vol_num = int(nums[-1])
                    else: vol_num = loaded_count + 1

                clean_title = re.sub(r'[\(\[].*?[\)\]]', '', filename)
                clean_title = re.sub(r'(?:Vol|Tomo|v)\.?\s*\d+', '', clean_title, flags=re.IGNORECASE).strip()
                if not clean_title: clean_title = "Manga Desconocido"

                vol_data = {
                    'number': vol_num, 
                    'title': clean_title, 
                    'start': 1.0, 
                    'end': 999.0,
                    'custom_path': file_path,
                    'is_temporary': False
                }
                
                exists_idx = next((i for i, v in enumerate(self.volumes) if v['number'] == vol_num), -1)
                if exists_idx >= 0: self.volumes[exists_idx] = vol_data
                else: self.volumes.append(vol_data)
                
                loaded_count += 1
                self.status_label.setText(f"Cargado: {filename}")
                QApplication.processEvents()

            except Exception as e:
                print(f"Error cargando {file_path}: {e}")
                continue

        self.volumes.sort(key=lambda x: x['number'])
        self._refresh_volumes_list()
        
        if self.volumes_list.count() > 0:
            self.volumes_list.setCurrentRow(0)
            self.on_volume_selected(self.volumes_list.item(0))

        QMessageBox.information(self, "Proceso Terminado", f"Se han cargado {loaded_count} archivos.")

    def delete_grid_items(self):
        items = self.grid_list.selectedItems()
        if not items: return
        if QMessageBox.question(self, "Confirmar", f"¿Eliminar {len(items)} imágenes?") != QMessageBox.StandardButton.Yes: return
        paths_to_remove = [item.data(Qt.ItemDataRole.UserRole) for item in items]
        for path in paths_to_remove:
            try:
                os.remove(path)
                if path in self.current_images: self.current_images.remove(path)
            except: pass
        self.load_grid_images()
        self.current_index = 0
        self.show_image(0)
        self.status_label.setText(f"Eliminadas {len(items)} imágenes")

    def auto_complete_end(self, text):
        if text and not self.vol_end_entry.text(): self.vol_end_entry.setText(text)

    def browse_source(self):
        f = QFileDialog.getExistingDirectory(self, "Origen")
        if f: self.src_edit.setText(f); self.detect_chapters()

    def browse_destination(self):
        f = QFileDialog.getExistingDirectory(self, "Destino")
        if f: self.dst_edit.setText(f)

    def browse_covers_folder(self):
        f = QFileDialog.getExistingDirectory(self, "Portadas")
        if f: self.covers_edit.setText(f)

    def clear_current_work(self):
        try:
            if QMessageBox.question(self, "Limpiar", "¿Reiniciar todo el trabajo?") != QMessageBox.StandardButton.Yes: return
            self.chapters = []
            self.volumes = []
            self.current_images = []
            if hasattr(self, 'chapters_list'): self.chapters_list.clear()
            if hasattr(self, 'volumes_list'): self.volumes_list.clear()
            if hasattr(self, 'grid_list'): self.grid_list.clear()
            if hasattr(self, 'manga_title_entry'): self.manga_title_entry.clear()
            if hasattr(self, 'author_edit'): self.author_edit.clear()
            if hasattr(self, 'vol_number_entry'): 
                self.vol_number_entry.setText("1")
                self.vol_start_entry.clear()
                self.vol_end_entry.clear()
            if hasattr(self, 'detect_info'): self.detect_info.setText("0 capítulos")
            if hasattr(self, 'ereader_view'): self.ereader_view.set_pixmap(None)
            if hasattr(self, 'image_counter'): self.image_counter.setText("0/0")
            self.config.clear_settings()
            self.status_label.setText("Limpio")
        except Exception as e:
            QMessageBox.warning(self, "Error al limpiar", str(e))

    def finalize_epub_workflow(self):
        if not self.volumes and not self.chapters:
            QMessageBox.information(self, "Nada que limpiar", "No hay archivos cargados en el proyecto actualmente.")
            return

        msg = ("⚠️ ADVERTENCIA DE BORRADO ⚠️\n\n"
               "Esto eliminará PERMANENTEMENTE los archivos y carpetas originales (.cbz, .cbr, imágenes) "
               "que cargaste como Origen.\n\n"
               "Solo sobrevivirán los EPUBs que ya hayas creado en tu carpeta Destino.\n\n"
               "¿Estás 100% seguro de que deseas destruir los originales para liberar espacio?")
        
        reply = QMessageBox.question(self, "Finalizar y Destruir Originales", msg, 
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, 
                                     QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            paths_to_delete = set()
            
            # Recolectar rutas de los archivos/carpetas origen cargados
            for v in self.volumes:
                if v.get('custom_path') and os.path.exists(v['custom_path']):
                    paths_to_delete.add(v['custom_path'])
            
            for c in self.chapters:
                if c.get('path') and os.path.exists(c['path']):
                    paths_to_delete.add(c['path'])
                    
            deleted_count = 0
            for path in paths_to_delete:
                try:
                    if os.path.isfile(path):
                        os.remove(path)
                    elif os.path.isdir(path):
                        shutil.rmtree(path)
                    deleted_count += 1
                except Exception as e:
                    print(f"No se pudo eliminar {path}: {e}")

            self.clear_current_work()
            
            self.status_label.setText(f"Limpieza profunda: {deleted_count} elementos originales eliminados.")
            QMessageBox.information(self, "Proceso Terminado", "¡Archivos originales eliminados y espacio en disco liberado!\n\nTu EPUB está listo en la carpeta de destino.")

    def detect_chapters(self):
        src = self.src_edit.text().strip()
        if not src or not os.path.exists(src): return
        try:
            entries = []
            
            if ArchiveManager.is_archive(src):
                entries.append((os.path.basename(src), src, None))
            elif os.path.isdir(src):
                for e in sorted(os.listdir(src)):
                    full = os.path.join(src, e)
                    is_valid_chapter = False
                    if os.path.isdir(full): is_valid_chapter = True
                    elif ArchiveManager.is_archive(full): is_valid_chapter = True
                    
                    if is_valid_chapter:
                        num = ChapterParser.parse_chapter_number(e)
                        entries.append((e, full, num))
            
            numbered = sorted([e for e in entries if e[2] is not None], key=lambda x: x[2])
            others = sorted([e for e in entries if e[2] is None], key=lambda x: x[0].lower())
            self.chapters = [{"name": n, "path": p, "number": num} for (n, p, num) in numbered + others]
            
            self.chapters_list.clear()
            for idx, ch in enumerate(self.chapters):
                disp = f"Capítulo {ch['number']}" if ch['number'] is not None else ch['name']
                if ArchiveManager.is_archive(ch['path']): disp += " (Archivo)"
                item = QListWidgetItem(disp)
                item.setData(Qt.ItemDataRole.UserRole, idx)
                if ch["number"] is not None: item.setForeground(QColor(0, 200, 0))
                self.chapters_list.addItem(item)
            self.detect_info.setText(f"{len(self.chapters)} capítulos")
            if self.chapters:
                self.chapters_list.setCurrentRow(0)
        except Exception as e: QMessageBox.critical(self, "Error", str(e))

    def on_chapter_selected(self, item):
        if not item: return
        idx = item.data(Qt.ItemDataRole.UserRole)
        if 0 <= idx < len(self.chapters):
            self.bloquear_interfaz(True) # 🔒 Bloquea todo
            self.ereader_view.screen_widget.setText("Descomprimiendo tomo...\nPor favor espera ⏳")
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            QApplication.processEvents()
            
            try:
                path = self.chapters[idx]['path']
                self.current_images = self._load_chapter_images(path)
                self.current_index = 0
                if not self.current_images:
                    self.status_label.setText("No se encontraron imágenes en este capítulo")
                    self.epub_status_label.setText("Capítulo sin imágenes")
                self.show_image(0)
                if self.stacked_preview.currentIndex() == 1: self.load_grid_images()
                
            finally:
                QApplication.restoreOverrideCursor()
                self.bloquear_interfaz(False) # 🔓 Desbloquea todo

    def _load_chapter_images(self, path):
        return find_images_in_path(path)

    def show_image(self, index):
        if not self.current_images:
            self.ereader_view.set_pixmap(None)
            self.image_counter.setText("0/0")
            return
        if index < 0 or index >= len(self.current_images): return
        self.current_index = index
        try:
            pix = QPixmap(self.current_images[index])
            self.ereader_view.set_pixmap(pix)
            self.image_counter.setText(f"{index + 1}/{len(self.current_images)}")
        except Exception as e: 
            print(f"Error mostrando imagen: {e}")

    def prev_image(self): self.show_image(self.current_index - 1)
    def next_image(self): self.show_image(self.current_index + 1)
    
    def delete_image(self):
        if not self.current_images: return
        if QMessageBox.question(self, "Borrar", "¿Borrar permanentemente?") == QMessageBox.StandardButton.Yes:
            try:
                os.remove(self.current_images[self.current_index])
                del self.current_images[self.current_index]
                if self.current_index >= len(self.current_images): self.current_index -= 1
                self.show_image(self.current_index)
                if self.stacked_preview.currentIndex() == 1: self.load_grid_images()
            except Exception as e: QMessageBox.warning(self, "Error", str(e))

    def select_prev_chapter(self):
        r = self.chapters_list.currentRow()
        if r > 0: self.chapters_list.setCurrentRow(r-1)
    def select_next_chapter(self):
        r = self.chapters_list.currentRow()
        if r < self.chapters_list.count()-1: self.chapters_list.setCurrentRow(r+1)

    def add_update_volume(self):
        t = self.manga_title_entry.text(); vn = self.vol_number_entry.text(); s = self.vol_start_entry.text(); e = self.vol_end_entry.text()
        if not all([t, vn, s, e]): return
        try:
            v_data = {'number': int(vn), 'title': t, 'start': float(s), 'end': float(e)}
            exists = next((i for i, v in enumerate(self.volumes) if v['number'] == int(vn)), -1)
            if exists >= 0: self.volumes[exists] = v_data
            else: self.volumes.append(v_data); self.volumes.sort(key=lambda x: x['number'])
            self._refresh_volumes_list(); self.config.save_volumes(self.volumes)
            if exists < 0:
                self.vol_number_entry.setText(str(int(vn)+1)); self.vol_start_entry.clear(); self.vol_end_entry.clear()
        except: QMessageBox.warning(self, "Error", "Datos inválidos")

    def delete_volume(self):
        r = self.volumes_list.currentRow()
        if r >= 0 and QMessageBox.question(self, "Borrar", "Eliminar tomo?") == QMessageBox.StandardButton.Yes:
            del self.volumes[r]; self._refresh_volumes_list(); self.config.save_volumes(self.volumes)

    def _refresh_volumes_list(self):
        self.volumes_list.clear()
        for v in self.volumes: self.volumes_list.addItem(f"{v['title']} ({v['number']}) - Cap. {v['start']} a {v['end']}")

    def on_volume_selected(self, item):
        r = self.volumes_list.currentRow()
        if r >= 0:
            v = self.volumes[r]
            self.manga_title_entry.setText(v['title'])
            self.vol_number_entry.setText(str(v['number']))
            self.vol_start_entry.setText(str(v['start']))
            self.vol_end_entry.setText(str(v['end']))
            
            if v.get('custom_path') and os.path.exists(v['custom_path']):
                self.src_edit.setText(v['custom_path'])
                self.detect_chapters()
            elif self.src_path:
                self.src_edit.setText(self.src_path)

    def organize_now(self):
        if not self.dst_edit.text():
            QMessageBox.warning(self, "Error", "Falta ruta de destino")
            return
            
        tasks = []
        dst_root = self.dst_edit.text().strip()
        
        for v in self.volumes:
            vol_folder_name = f"{v['title']} ({v['number']})"
            vol_path = os.path.join(dst_root, vol_folder_name)
            
            if v.get('custom_path') and os.path.exists(v['custom_path']):
                src_dir = v['custom_path']

                if ArchiveManager.is_archive(src_dir):
                    tasks.append((os.path.basename(src_dir), src_dir, vol_path))
                else:
                    for item in os.listdir(src_dir):
                        full_path = os.path.join(src_dir, item)
                        if os.path.isdir(full_path) or ArchiveManager.is_archive(full_path):
                            cn = ChapterParser.parse_chapter_number(item)
                            should_include = False
                            if cn is not None:
                                in_range = (v['start'] <= cn <= v['end'])
                                trailing = (cn > v['end'] and int(cn) == int(v['end']))
                                if in_range or trailing: should_include = True
                            else: should_include = True
                                
                            if should_include: tasks.append((item, full_path, vol_path))

            else:
                for c in self.chapters:
                    cn = c['number']
                    if cn is not None:
                        in_range = (v['start'] <= cn <= v['end'])
                        trailing = (cn > v['end'] and int(cn) == int(v['end']))
                        if in_range or trailing: tasks.append((c['name'], c['path'], vol_path))
        
        if not tasks:
            msg = "No se encontraron capítulos coincidentes.\n\nPosibles causas:\n1. Los números no coinciden con el rango.\n2. Carpeta vacía."
            QMessageBox.warning(self, "Aviso", msg)
            return

        self.epub_progress.setValue(0)
        self.status_label.setText("Organizando tomos...")
        self.current_org_thread = OrganizeThread(tasks)
        self.current_org_thread.progress.connect(lambda d, t, m: (self.epub_progress.setValue(int((d/t)*100) if t > 0 else 0), self.status_label.setText(m)))
        self.current_org_thread.finished.connect(lambda s, m: QMessageBox.information(self, "Fin", m) if s else None)
        self.current_org_thread.start()

    def add_covers_to_volumes(self):
        if not self.dst_edit.text() or not self.covers_edit.text(): return
        pos = "first" if self.cover_position_checkbox.isChecked() else "normal"
        self.covers_progress.setValue(0)
        self.covers_status_label.setText("Agregando portadas...")
        self.current_covers_thread = AddCoversThread(self.dst_edit.text(), self.covers_edit.text(), self.volumes, pos)
        self.current_covers_thread.progress.connect(lambda d, t, m: (self.covers_progress.setValue(int((d/t)*100) if t > 0 else 0), self.covers_status_label.setText(m)))
        self.current_covers_thread.start()

    def convert_to_epub(self):
        if not self.dst_edit.text() or not self.volumes: return
        dev = self.device_combo.currentText()
        w, h = AppConstants.DEVICE_PROFILES.get(dev, (1440, 1920))
        fmt_text = self.format_combo.currentText().split(' ')[0]
        
        opts = {
            'output_format': fmt_text,
            'split_double': self.chk_split.isChecked(), 
            'crop': self.chk_crop.isChecked(),
            'rtl': self.chk_rtl.isChecked(), 
            'upscale': self.chk_upscale.isChecked(),
            'gamma': self.spin_gamma.value(), 
            'black_borders': self.chk_black.isChecked(),
            'author': self.author_edit.text().strip() or "YomiKomi",            
            'color_mode': self.chk_color.isChecked(),
            'max_width': w, 
            'max_height': h, 
            'jpg_quality': 88
        }
        
        self.epub_progress.setValue(0)
        self.epub_status_label.setText("Preparando conversion...")
        self.current_epub_thread = CreateEpubThread(self.dst_edit.text(), self.volumes, self.src_edit.text(), opts)
        self.current_epub_thread.progress.connect(lambda d, t, m: (self.epub_progress.setValue(int((d/t)*100) if t > 0 else 0), self.epub_status_label.setText(m)))
        self.current_epub_thread.finished.connect(lambda s, m: (self.epub_progress.setValue(100 if s else 0), QMessageBox.information(self, "Fin", m) if s else QMessageBox.warning(self, "Error", m)))
        self.current_epub_thread.start()

    def check_dependencies(self):
        path_unrar = None
        if getattr(sys, 'frozen', False):
            internal = os.path.join(getattr(sys, '_MEIPASS', ''), "UnRAR.exe")
            external = os.path.join(os.path.dirname(sys.executable), "UnRAR.exe")
            if os.path.exists(internal): path_unrar = internal
            elif os.path.exists(external): path_unrar = external
        
        if not path_unrar:
             local = os.path.join(os.getcwd(), "UnRAR.exe")
             if os.path.exists(local): path_unrar = local

        if not path_unrar:
            path_unrar = shutil.which("unrar") or shutil.which("UnRAR")

        if path_unrar and configure_unrar_tool(path_unrar):
            return

        if rarfile is None:
            QMessageBox.warning(self, "Falta Dependencia", "No se encontró la librería 'rarfile'.\nInstala requirements.txt para abrir archivos .CBR.")
        else:
            QMessageBox.warning(self, "Falta Dependencia", "No se encontró 'UnRAR.exe'.\nPara .CBR, colócalo en la carpeta.")

    def clean_stale_temps(self):
        temp_dir = tempfile.gettempdir()
        try:
            for item in os.listdir(temp_dir):
                if item.startswith("yk_") or item.startswith("epub_"):
                    full_path = os.path.join(temp_dir, item)
                    try:
                        if os.path.isdir(full_path):
                            shutil.rmtree(full_path, ignore_errors=True)
                    except: pass
        except: pass

    def validate_path(self, line_edit):
        path = line_edit.text()
        base_style = "background: #353941; color: white; border-radius: 4px; padding: 5px;"
        if path and not os.path.exists(path):
            line_edit.setStyleSheet(base_style + "border: 1px solid #dc3545;")
            line_edit.setToolTip("Esta carpeta no existe")
        else:
            line_edit.setStyleSheet(base_style + "border: 1px solid #555d68;")
            line_edit.setToolTip("")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls(): event.accept()
        else: event.ignore()

    def dropEvent(self, event):
        files = []
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if os.path.isfile(path) and path.lower().endswith(('.cbz', '.zip', '.cbr', '.rar')):
                files.append(path)
        if files: self.process_files(files)

    def _load_user_prefs(self):
        try:
            raw = str(self.config.settings.value("ui_prefs", ""))
            if not raw: return
            p = json.loads(raw)
            self.device_combo.setCurrentIndex(p.get("dev", 0))
            if "fmt" in p:
                self.format_combo.setCurrentIndex(p.get("fmt", 0))
            self.author_edit.setText(p.get("aut", ""))
            self.chk_series_group.setChecked(p.get("grp", True))
            self.chk_split.setChecked(p.get("spl", False))
            self.chk_crop.setChecked(p.get("crp", True))
            self.chk_upscale.setChecked(p.get("ups", True))
            self.chk_black.setChecked(p.get("blk", False))
            self.chk_color.setChecked(p.get("col", False))
            self.chk_rtl.setChecked(p.get("rtl", True))
            self.spin_gamma.setValue(p.get("gam", 1.20))
        except: pass

    def closeEvent(self, e):
        p = {
            "dev": self.device_combo.currentIndex(),
            "fmt": self.format_combo.currentIndex(),
            "aut": self.author_edit.text(),
            "grp": self.chk_series_group.isChecked(),
            "spl": self.chk_split.isChecked(),
            "crp": self.chk_crop.isChecked(),
            "ups": self.chk_upscale.isChecked(),
            "blk": self.chk_black.isChecked(),
            "col": self.chk_color.isChecked(),
            "rtl": self.chk_rtl.isChecked(),
            "gam": self.spin_gamma.value()
        }
        self.config.settings.setValue("ui_prefs", json.dumps(p))
        e.accept()

    def bloquear_interfaz(self, bloqueado: bool):
        """Bloquea o desbloquea los paneles laterales para evitar clics durante la carga."""
        estado_activo = not bloqueado 
        
        self.left_panel.setEnabled(estado_activo)
        self.right_panel.setEnabled(estado_activo)
    
    def change_language(self, index):
        if index == 0:
            I18N.CURRENT_LANG = "es"
        else:
            I18N.CURRENT_LANG = "en"
            
        # 👇 LÍNEA MÁGICA PARA GUARDARLO 👇
        self.config.settings.setValue("app_lang", I18N.CURRENT_LANG)
            
        QMessageBox.information(self, "Idioma / Language", 
                                "Para aplicar el cambio de idioma, por favor reinicia la aplicación.\n\n"
                                "To apply the language change, please restart the application.")
    def open_kofi(self):
        QDesktopServices.openUrl(QUrl("https://ko-fi.com/vict_or853"))
