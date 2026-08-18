"""Configuration, constants, translations and persistent settings."""

import json
import logging
import os
import sys
import tempfile

from qt_compat import QSettings

log_file = os.path.join(tempfile.gettempdir(), "yomikomi_tana.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(log_file, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("YomiKomiTana")


class AppConstants:
    SUPPORTED_ARCHIVES = ('.cbz', '.zip', '.cbr', '.rar')
    SUPPORTED_IMAGE_FORMATS = (
        '.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif',
        '.tif', '.tiff', '.jfif', '.avif'
    )
    
    DEVICE_PROFILES = {
        "Kindle Paperwhite 11 (2021)": (1236, 1648),
        "Kindle Paperwhite 10 (2018)": (1072, 1448),
        "Kindle Oasis 2/3": (1264, 1680),
        "Kindle Scribe": (1860, 2480),
        "Kindle Basic (2022)": (1072, 1448),
        "Kindle Basic (2019)": (600, 800),
        "Kobo Libra 2": (1264, 1680),
        "Kobo Sage": (1440, 1920),
        "Kobo Clara 2E": (1072, 1448),
        "Kobo Elipsa": (1404, 1872),
        "Kindle Colorsoft": (1236, 1648), 
        "Kobo Libra Colour": (1264, 1680),
        "Genérico / Alta Calidad": (1440, 1920)
    }
    
    DEFAULT_EPUB_SETTINGS = {
        'max_width': 1236,
        'max_height': 1648,
        'jpg_quality': 85
    }

class I18N:
    CURRENT_LANG: str = "es"  # Cambia a "en" para probar el inglés

    TEXTS = {
        "es": {
            # --- Títulos de los Paneles ---
            "grp_paths": "Rutas de Trabajo",
            "grp_volumes": "Gestión de Tomos",
            "grp_covers": "Agregar Portadas",
            "grp_preview": "Vista Previa",
            "grp_chapters": "Capítulos Detectados",
            "grp_output": "Opciones de Salida",
            
            # --- Rutas ---
            "btn_open_archive": "📂 Abrir Archivo CBZ/CBR",
            "lbl_src_folder": "Carpeta Origen:",
            "lbl_dst_folder": "Carpeta Destino:",
            
            # --- Tomos ---
            "lbl_manga_title": "Título del Manga:",
            "ph_manga_title": "Ej: One Piece, Attack on Titan...",
            "lbl_vol_num": "N° Tomo:",
            "lbl_start": "Inicio:",
            "lbl_end": "Fin:",
            "btn_add_update": "➕ Agregar/Actualizar",
            "btn_delete": "🗑️ Eliminar",
            "lbl_configured_vols": "Tomos Configurados:",
            "btn_organize": "🚀 Organizar Ahora",
            "lbl_ready": "Listo",
            
            # --- Portadas ---
            "lbl_covers_folder": "Carpeta Portadas:",
            "chk_first_img_cover": "Primera imagen como portada",
            "btn_add_covers": "🖼️ Agregar Portadas",
            
            # --- Vista Previa ---
            "btn_single_view": "Vista Simple",
            "btn_grid_view": "Vista Cuadrícula",
            "lbl_select_chapter": "Selecciona un capítulo",
            "btn_del_current_img": "🗑️ Eliminar Imagen Actual",
            "btn_del_selected": "🗑️ Eliminar Seleccionados",
            
            # --- Capítulos ---
            "lbl_0_chapters": "0 capítulos",
            "btn_clean": "🧹 Limpiar",
            "btn_finalize": "🔥 FINALIZAR TRABAJO",
            
            # --- Salida (EPUB) ---
            "lbl_format": "Formato:",
            "lbl_device_profile": "Perfil de Dispositivo:",
            "lbl_author": "Autor:",
            "ph_author": "Ej: Eiichiro Oda",
            "chk_series": "Marcar como Serie (Agrupar)",
            "chk_split": "Dividir dobles páginas",
            "chk_crop": "Auto-crop",
            "chk_upscale": "Upscale (Estirar)",
            "chk_black": "Bordes Negros",
            "chk_color": "Mantener Color (Color Mode)",
            "lbl_gamma": "Gamma:",
            "chk_rtl": "Modo Manga (RTL)",
            "btn_convert": "📖 Crear libro",

            # 👇 --- NUEVOS TOOLTIPS (AYUDAS VISUALES) --- 👇
            "tt_format": "<b>EPUB:</b> Para leer en e-readers modernos (Kindle, Kobo).<br><b>MOBI:</b> Kindle antiguo; requiere Calibre/ebook-convert o kindlegen.exe.<br><b>CBZ:</b> Para apps de cómics en PC/Tablet.",
            "tt_profile": "Ajusta la resolución máxima de las imágenes al tamaño exacto de la pantalla de tu dispositivo para ahorrar espacio y mejorar el rendimiento.",
            "tt_author": "Nombre del autor o mangaka que aparecerá en los metadatos del libro.",
            "tt_series": "Agrupa todos los tomos bajo el mismo nombre de serie en la biblioteca de tu e-reader.",
            "tt_split": "Corta las imágenes panorámicas (páginas dobles) a la mitad para leerlas como páginas individuales en pantallas pequeñas.",
            "tt_crop": "Elimina los márgenes blancos innecesarios alrededor de las viñetas de forma automática.",
            "tt_upscale": "Estira las imágenes pequeñas para que ocupen toda la pantalla del e-reader.",
            "tt_black": "Rellena los espacios vacíos (o márgenes) con color negro en lugar de blanco. Ideal para leer de noche o en modo oscuro.",
            "tt_color": "Mantiene las imágenes a color. Desactívalo para forzar el blanco y negro (reduce el peso del archivo y mejora la lectura en pantallas de tinta electrónica).",
            "tt_gamma": "Ajusta el contraste de los grises. Valores menores oscurecen la imagen, valores mayores la aclaran.",
            "tt_rtl": "Lectura de Derecha a Izquierda (Right-to-Left). Imprescindible para que el manga japonés pase de página en la dirección correcta.",
            "btn_kofi": "☕ Apóyame en Ko-fi"
        },
        "en": {
            # --- Panel Titles ---
            "grp_paths": "Working Paths",
            "grp_volumes": "Volume Management",
            "grp_covers": "Add Covers",
            "grp_preview": "Preview",
            "grp_chapters": "Detected Chapters",
            "grp_output": "Output Options",
            
            # --- Paths ---
            "btn_open_archive": "📂 Open CBZ/CBR Archive",
            "lbl_src_folder": "Source Folder:",
            "lbl_dst_folder": "Destination Folder:",
            
            # --- Volumes ---
            "lbl_manga_title": "Manga Title:",
            "ph_manga_title": "Ex: One Piece, Attack on Titan...",
            "lbl_vol_num": "Vol N°:",
            "lbl_start": "Start:",
            "lbl_end": "End:",
            "btn_add_update": "➕ Add/Update",
            "btn_delete": "🗑️ Delete",
            "lbl_configured_vols": "Configured Volumes:",
            "btn_organize": "🚀 Organize Now",
            "lbl_ready": "Ready",
            
            # --- Covers ---
            "lbl_covers_folder": "Covers Folder:",
            "chk_first_img_cover": "First image as cover",
            "btn_add_covers": "🖼️ Add Covers",
            
            # --- Preview ---
            "btn_single_view": "Single View",
            "btn_grid_view": "Grid View",
            "lbl_select_chapter": "Select a chapter",
            "btn_del_current_img": "🗑️ Delete Current Image",
            "btn_del_selected": "🗑️ Delete Selected",
            
            # --- Chapters ---
            "lbl_0_chapters": "0 chapters",
            "btn_clean": "🧹 Clean",
            "btn_finalize": "🔥 FINALIZE WORK",
            
            # --- Output (EPUB) ---
            "lbl_format": "Format:",
            "lbl_device_profile": "Device Profile:",
            "lbl_author": "Author:",
            "ph_author": "Ex: Eiichiro Oda",
            "chk_series": "Mark as Series (Group)",
            "chk_split": "Split double pages",
            "chk_crop": "Auto-crop",
            "chk_upscale": "Upscale (Stretch)",
            "chk_black": "Black Borders",
            "chk_color": "Keep Color (Color Mode)",
            "lbl_gamma": "Gamma:",
            "chk_rtl": "Manga Mode (RTL)",
            "btn_convert": "📖 Create book",

            # 👇 --- NEW TOOLTIPS --- 👇
            "tt_format": "<b>EPUB:</b> For modern e-readers (Kindle, Kobo).<br><b>MOBI:</b> Older Kindle format; requires Calibre/ebook-convert or kindlegen.exe.<br><b>CBZ:</b> For comic apps on PC/Tablet.",
            "tt_profile": "Adjusts the maximum image resolution to the exact screen size of your device to save space and improve performance.",
            "tt_author": "Name of the author or mangaka that will appear in the book's metadata.",
            "tt_series": "Groups all volumes under the same series name in your e-reader's library.",
            "tt_split": "Cuts panoramic images (double pages) in half to read them as single pages on small screens.",
            "tt_crop": "Automatically removes unnecessary white margins around panels.",
            "tt_upscale": "Stretches small images to fill the e-reader screen.",
            "tt_black": "Fills empty spaces (margins) with black instead of white. Ideal for night reading or dark mode.",
            "tt_color": "Keeps color images. Disable to force black and white (reduces file size and improves reading on e-ink screens).",
            "tt_gamma": "Adjusts gray contrast. Lower values darken the image, higher values lighten it.",
            "tt_rtl": "Right-to-Left reading. Essential for Japanese manga to turn pages in the correct direction.",
            "btn_kofi": "☕ Support me on Ko-fi"
        }
    }
    @staticmethod
    def tr(key: str) -> str:
        lang_dict = I18N.TEXTS.get(I18N.CURRENT_LANG, I18N.TEXTS["es"])
        return lang_dict.get(key, key)


class AppConfig:
    def __init__(self, org="YomiKomi", app="YomiKomiTana"):
        self.settings = QSettings(org, app)

    def get_last_path(self, key: str, default: str = "") -> str:
        return str(self.settings.value(key, default))

    def set_last_path(self, key: str, path: str):
        if path and os.path.exists(path):
            self.settings.setValue(key, path)

    def save_volumes(self, volumes):
        try:
            self.settings.setValue("volumes", json.dumps(volumes, ensure_ascii=False))
            return True
        except Exception as e:
            logger.error(f"Error saving volumes: {e}")
            return False

    def load_volumes(self):
        try:
            raw = str(self.settings.value("volumes", ""))
            if not raw:
                return []
            return json.loads(raw)
        except Exception:
            return []

    def clear_settings(self):
        self.settings.clear()


def resource_path(relative_path: str) -> str:
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)
