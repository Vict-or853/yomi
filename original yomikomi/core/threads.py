"""Background workers for organizing, cover injection and EPUB/MOBI/CBZ export."""

import io
import os
import shutil
import subprocess
import tempfile
import traceback
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Tuple

from PIL import ImageOps

from config import AppConstants, logger
from core.archive_worker import ArchiveManager, ChapterParser
from core.image_backend import ImageProcessor
from qt_compat import QThread, Signal

class OrganizeThread(QThread):
    progress = Signal(int, int, str)
    finished = Signal(bool, str)

    def __init__(self, tasks: List[Tuple[str, str, str]]):
        super().__init__()
        self.tasks = tasks
        self.cancelled = False

    def run(self):
        try:
            total = len(self.tasks)
            processed = 0
            for orig_name, src_path, dst_folder in self.tasks:
                if self.cancelled: break
                try:
                    os.makedirs(dst_folder, exist_ok=True)
                    target_name = self.generate_unique_name(orig_name, dst_folder)
                    target_path = os.path.join(dst_folder, target_name)
                    if os.path.isdir(src_path): shutil.copytree(src_path, target_path)
                    else: shutil.copy2(src_path, target_path)
                except Exception as e: logger.error(f"Error {orig_name}: {e}")
                processed += 1
                self.progress.emit(processed, total, f"Procesando {processed}/{total}")
            self.finished.emit(not self.cancelled, "Completado" if not self.cancelled else "Cancelado")
        except Exception as e: self.finished.emit(False, f"Error crítico: {str(e)}")

    def generate_unique_name(self, base_name: str, dest_folder: str) -> str:
        target_path = os.path.join(dest_folder, base_name)
        if not os.path.exists(target_path): return base_name
        name_root, ext = os.path.splitext(base_name)
        counter = 1
        while True:
            new_name = f"{name_root}_{counter}{ext}"
            if not os.path.exists(os.path.join(dest_folder, new_name)): return new_name
            counter += 1
    def cancel(self): self.cancelled = True

class AddCoversThread(QThread):
    progress = Signal(int, int, str)
    finished = Signal(bool, str)

    def __init__(self, dst_path: str, covers_folder: str, volumes: list, cover_position="first"):
        super().__init__()
        self.dst_path = dst_path
        self.covers_folder = covers_folder
        self.volumes = volumes
        self.cover_position = cover_position
        self.cancelled = False

    def run(self):
        try:
            total = len(self.volumes)
            processed = 0
            for vol in self.volumes:
                if self.cancelled: break
                try:
                    self.process_volume_cover(vol)
                    processed += 1
                    self.progress.emit(processed, total, f"Procesando tomo {vol['number']}/{total}")
                except Exception as e: logger.error(f"Error cover tomo {vol['number']}: {e}")
            self.finished.emit(not self.cancelled, "Portadas agregadas" if not self.cancelled else "Cancelado")
        except Exception as e: self.finished.emit(False, f"Error: {str(e)}")

    def process_volume_cover(self, volume: dict):
        vol_title = volume.get('title', 'Manga')
        vol_number = volume['number']
        vol_folder_name = f"{vol_title} ({vol_number})"
        vol_folder_path = os.path.join(self.dst_path, vol_folder_name)
        if not os.path.exists(vol_folder_path): return
        cover_file = self.find_cover_file(vol_number)
        if not cover_file: return
        first_chapter_path = self.find_first_chapter(vol_folder_path, volume)
        if not first_chapter_path: return
        cover_ext = os.path.splitext(cover_file)[1]
        new_cover_name = f"000_portada{cover_ext}" if self.cover_position == "first" else f"portada{cover_ext}"
        target_cover_path = os.path.join(first_chapter_path, new_cover_name)
        if os.path.exists(target_cover_path):
            try: os.remove(target_cover_path)
            except: pass
        shutil.copy2(os.path.join(self.covers_folder, cover_file), target_cover_path)

    def find_cover_file(self, vol_number):
        if not os.path.exists(self.covers_folder): return None
        vol_str = str(vol_number)
        valid_exts = ('.jpg', '.jpeg', '.png', '.webp', '.bmp')
        for f in os.listdir(self.covers_folder):
            fn = f.lower()
            if not fn.endswith(valid_exts): continue
            if fn.startswith(vol_str) or f"tomo{vol_str}" in fn or f"vol{vol_str}" in fn or f"cover{vol_str}" in fn or f"portada{vol_str}" in fn: return f
        return None

    def find_first_chapter(self, vol_folder_path: str, volume: dict):
        candidates = []
        start, end = volume['start'], volume['end']
        for item in os.listdir(vol_folder_path):
            item_path = os.path.join(vol_folder_path, item)
            if os.path.isdir(item_path):
                chap_num = ChapterParser.parse_chapter_number(item)
                if chap_num is not None:
                    if (start <= chap_num <= end) or ((chap_num > end) and (int(chap_num) == int(end))):
                        candidates.append((chap_num, item_path))
        if not candidates: return None
        candidates.sort(key=lambda x: x[0])
        return candidates[0][1]
    def cancel(self): self.cancelled = True

class CreateEpubThread(QThread):
    progress = Signal(int, int, str)
    finished = Signal(bool, str)
    book_ready = Signal(str, str, int, str, str)

    def __init__(self, dst_path: str, volumes: list, src_base_path: str, options: dict):
        super().__init__()
        self.dst_path = dst_path
        self.volumes = volumes
        self.src_base_path = src_base_path
        self.options = options
        self.out_format = options.get('output_format', 'EPUB')
        self.max_w = options.get('max_width', 1236)
        self.max_h = options.get('max_height', 1648)
        self.jpg_quality = options.get('jpg_quality', 85)
        self.author = options.get('author', 'Desconocido')
        self.cancelled = False

    def run(self):
        try:
            total = len(self.volumes)
            done = 0
            if total == 0:
                self.finished.emit(False, "No hay tomos")
                return
                
            for i, vol in enumerate(self.volumes):
                if self.cancelled: break
                
                self._emit_volume_progress(i, total, 0, f"Procesando tomo {vol['number']} ({self.out_format})")
                
                if self.out_format == 'CBZ':
                    ok, msg, final_path, cover_path = self.create_cbz_for_volume(vol, i, total)
                elif self.out_format == 'MOBI':
                    ok, msg, final_path, cover_path = self.create_mobi_for_volume(vol, i, total)
                else:
                    ok, msg, final_path, cover_path = self.create_epub_for_volume(vol, i, total)

                if ok:
                    self.book_ready.emit(
                        vol.get('title', 'Manga'), self.author, vol['number'], final_path, cover_path
                    )
                    if done + 1 == total:
                        self.progress.emit(99, 100, f"Finalizando: {msg}")
                    else:
                        self.progress.emit(done + 1, total, f"Listo: {msg}")
                else:
                    self.progress.emit(done, total, f"Error: {msg}")
                done += 1
            
            self.finished.emit(True, "Proceso completado")
        except Exception as e:
            self.finished.emit(False, f"Error fatal: {e}")

    def _emit_volume_progress(self, vol_index: int, total_vols: int, local_percent: float, message: str):
        total_vols = max(1, total_vols)
        local_percent = max(0.0, min(99.0, float(local_percent)))
        global_percent = ((vol_index + (local_percent / 100.0)) / total_vols) * 100.0
        self.progress.emit(min(99, int(global_percent)), 100, message)

    def _map_progress(self, value: float, start: float, end: float) -> float:
        value = max(0.0, min(1.0, value))
        return start + ((end - start) * value)

    def create_cbz_for_volume(self, vol: dict, vol_index: int = 0, total_vols: int = 1):
        title = vol.get('title', 'Manga')
        vol_num = vol['number']
        
        vol_folder_path = self._resolve_source_path(vol) 
        if not vol_folder_path: return False, "No se encontró origen", "", ""
        
        working_dir = vol_folder_path
        is_temp = False
        if ArchiveManager.is_archive(vol_folder_path):
            extracted = ArchiveManager.extract_to_temp(vol_folder_path)
            if extracted:
                working_dir = extracted
                is_temp = True
            else:
                return False, "Error extrayendo archivo origen", "", ""

        chapters = self._find_chapters_simple(working_dir)
        if not chapters: 
            if is_temp: shutil.rmtree(working_dir, ignore_errors=True)
            return False, "Sin imágenes", "", ""

        cbz_name = f"{title} - Vol {vol_num}.cbz"
        cbz_path = os.path.join(self.dst_path, cbz_name)
        
        home_dir = str(Path.home())
        covers_db_dir = os.path.join(home_dir, ".YomiKomi", "covers")
        os.makedirs(covers_db_dir, exist_ok=True)
        final_cover_path = os.path.join(covers_db_dir, f"{uuid.uuid4()}.jpg")
        cover_saved = False
        split = self.options.get('split_double', False)
        crop = self.options.get('crop', False)
        rtl = self.options.get('rtl', True)
        upscale = self.options.get('upscale', False)
        gamma = self.options.get('gamma', 1.0)
        black = self.options.get('black_borders', False)
        keep_color = self.options.get('color_mode', False)

        try:
            with zipfile.ZipFile(cbz_path, 'w', compression=zipfile.ZIP_STORED) as zf:
                img_id = 1
                total_imgs = len(chapters)
                for img_full in chapters:
                    if self.cancelled: return False, "Cancelado", "", ""
                    local = self._map_progress((img_id - 1) / total_imgs, 5, 92)
                    self._emit_volume_progress(vol_index, total_vols, local, f"Tomo {vol_num}: imagen {img_id}/{total_imgs}")
                    pil_imgs = ImageProcessor.process_image(
                        img_full, split, crop, rtl, upscale, gamma, black, keep_color, self.max_w, self.max_h
                    )

                    for p_img in pil_imgs:
                        if img_id == 1 and not cover_saved:
                            try:
                                thumb = p_img.copy()
                                thumb.thumbnail((300, 450))
                                thumb.save(final_cover_path, "JPEG", quality=75)
                                cover_saved = True
                            except: pass

                        img_name = f"{img_id:05d}.jpg"
                        img_byte_arr = io.BytesIO()
                        p_img.save(img_byte_arr, format='JPEG', quality=self.options.get('jpg_quality', 85))
                        zf.writestr(img_name, img_byte_arr.getvalue())
                        p_img.close()
                        img_id += 1
            self._emit_volume_progress(vol_index, total_vols, 98, f"Tomo {vol_num}: cerrando CBZ")
            if is_temp: 
                shutil.rmtree(working_dir, ignore_errors=True)
                
            return True, f"CBZ Creado: {cbz_name}", cbz_path, final_cover_path
        except Exception as e:
            if is_temp: shutil.rmtree(working_dir, ignore_errors=True) 
            return False, str(e), "", ""
        

    def _resolve_source_path(self, vol):
        if 'custom_path' in vol and os.path.exists(vol['custom_path']):
            return vol['custom_path']
        vol_folder_name = f"{vol.get('title')} ({vol['number']})"
        candidates = [
            os.path.join(self.src_base_path, vol_folder_name),
            os.path.join(getattr(self, "_source_dst_path", self.dst_path), vol_folder_name),
            os.path.join(self.dst_path, vol_folder_name),
            self.src_base_path,
        ]
        for candidate in candidates:
            if candidate and os.path.exists(candidate):
                return candidate
        return os.path.join(self.src_base_path, vol_folder_name)

    def _find_chapters_simple(self, folder):
        imgs = []
        if os.path.exists(folder):
            for root, _, files in os.walk(folder):
                for f in files:
                    if f.lower().endswith(AppConstants.SUPPORTED_IMAGE_FORMATS):
                        imgs.append(os.path.join(root, f))
        return sorted(imgs)

    def create_epub_for_volume(self, vol: dict, vol_index: int, total_vols: int, progress_start: float = 3, progress_end: float = 96):
        final_cover_path = ""
        title = vol.get('title', 'Manga')
        vol_num = vol['number']
        
        vol_folder_path = self._resolve_source_path(vol)

        if not os.path.exists(vol_folder_path):
            return False, f"Carpeta no encontrada: {vol_folder_path}", "", ""

        chapters = []
        if ArchiveManager.is_archive(vol_folder_path):
            chapters.append((vol['start'], "Capítulo Único", vol_folder_path))
        else:
            root_imgs = [f for f in os.listdir(vol_folder_path) 
                         if f.lower().endswith(AppConstants.SUPPORTED_IMAGE_FORMATS)]
            
            if len(root_imgs) > 0:
                chapters.append((vol['start'], "Capítulo Único", vol_folder_path))
            else:
                for item in sorted(os.listdir(vol_folder_path)):
                    item_path = os.path.join(vol_folder_path, item)
                    if os.path.isdir(item_path) or ArchiveManager.is_archive(item_path):
                        num = ChapterParser.parse_chapter_number(item)
                        if num is not None:
                            start, end = vol['start'], vol['end']
                            if (start <= num <= end) or ((num > end) and (int(num) == int(end))):
                                chapters.append((num, item, item_path))
                        elif vol.get('custom_path'):
                            chapters.append((len(chapters) + 1, item, item_path))

        if not chapters: 
            return False, "No se detectaron capítulos ni imágenes.", "", ""

        chapters.sort(key=lambda x: x[0] if isinstance(x[0], (int, float)) else 0)
        
        tmpdir = tempfile.mkdtemp(prefix=f"epub_{title}_{vol_num}_")
        try:
            image_progress_end = max(progress_start, progress_end - 10)
            self._emit_volume_progress(vol_index, total_vols, progress_start, f"Tomo {vol_num}: preparando EPUB")
            with open(os.path.join(tmpdir, "mimetype"), "w", encoding="utf-8") as f: f.write("application/epub+zip")
            os.makedirs(os.path.join(tmpdir, "META-INF"), exist_ok=True)
            with open(os.path.join(tmpdir, "META-INF", "container.xml"), "w", encoding="utf-8") as f:
                f.write('<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')

            oebps = os.path.join(tmpdir, "OEBPS")
            images_dir = os.path.join(oebps, "images")
            text_dir = os.path.join(oebps, "pages")
            os.makedirs(images_dir, exist_ok=True)
            os.makedirs(text_dir, exist_ok=True)

            manifest, page_items, toc_entries = [], [], []
            img_id = 1
            cover_name = None
            split = self.options.get('split_double', False)
            crop = self.options.get('crop', False)
            rtl = self.options.get('rtl', True)
            upscale = self.options.get('upscale', False)
            gamma = self.options.get('gamma', 1.0)
            black = self.options.get('black_borders', False)
            keep_color = self.options.get('color_mode', False)

            total_estimated_imgs = 0
            for _, _, c_path in chapters:
                if os.path.isdir(c_path):
                    count = len([f for f in os.listdir(c_path) if f.lower().endswith(AppConstants.SUPPORTED_IMAGE_FORMATS)])
                    total_estimated_imgs += count
                else:
                    total_estimated_imgs += 20
            
            if total_estimated_imgs == 0: total_estimated_imgs = 1 
            current_img_processed_count = 0

            for _, (c_num, c_name, c_path) in enumerate(chapters):
                working_path = c_path
                is_temp_extracted = False
                
                if ArchiveManager.is_archive(c_path):
                    extracted = ArchiveManager.extract_to_temp(c_path)
                    if extracted:
                        working_path = extracted
                        is_temp_extracted = True
                    else: continue

                i_files = []
                for root, _, files in os.walk(working_path):
                    for f in files:
                        if f.lower().endswith(AppConstants.SUPPORTED_IMAGE_FORMATS):
                            i_files.append(os.path.join(root, f))
                
                i_files.sort()
                is_start_of_chap = True

                for img_full_path in i_files:
                    if self.cancelled: return False, "Cancelado", "", ""
                    try:
                        pil_imgs = ImageProcessor.process_image(
                            img_full_path, split, crop, rtl, upscale, gamma, black, keep_color, self.max_w, self.max_h
                        )
                        for p_img in pil_imgs:
                            if img_id == 1:
                                try:
                                    cover_name = "cover.jpg"
                                    cover_img = p_img.copy()
                                    if not keep_color: cover_img = ImageOps.grayscale(cover_img)
                                    try:
                                        home_dir = str(Path.home())
                                        covers_db_dir = os.path.join(home_dir, ".YomiKomi", "covers")
                                        os.makedirs(covers_db_dir, exist_ok=True)
                                        final_cover_path = os.path.join(covers_db_dir, f"{uuid.uuid4()}.jpg")
                                        thumb = p_img.copy() 
                                        thumb.thumbnail((300, 450))
                                        thumb.save(final_cover_path, "JPEG", quality=95)
                                    except Exception: pass
                                    cover_img.save(os.path.join(images_dir, cover_name), "JPEG", quality=self.jpg_quality, optimize=True)
                                except: pass

                            dest_name = f"img_{img_id:05d}.jpg"
                            p_img.save(os.path.join(images_dir, dest_name), "JPEG", quality=self.jpg_quality, optimize=True)
                            p_img.close()
                            
                            manifest.append((dest_name, f"images/{dest_name}"))
                            p_file = f"page_{img_id:05d}.xhtml"
                            
                            if is_start_of_chap:
                                disp_name = str(c_name)
                                if isinstance(c_num, (int, float)):
                                    clean_num = int(c_num) if float(c_num).is_integer() else c_num
                                    disp_name = f"Capítulo {clean_num}"
                                elif c_name == "Capítulo Único":
                                    disp_name = "Inicio"
                                toc_entries.append((disp_name, p_file))
                                is_start_of_chap = False
                            
                            content = f'''<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml"><head><title>{dest_name}</title><meta name="viewport" content="width={self.max_w}, height={self.max_h}"/></head><body style="margin:0;padding:0;background-color:black;"><div style="text-align:center;height:100%;"><img src="../images/{dest_name}" style="height:100%;width:auto;"/></div></body></html>'''
                            with open(os.path.join(text_dir, p_file), "w", encoding="utf-8") as f: f.write(content)
                            page_items.append((p_file, dest_name))
                            
                            img_id += 1
                            current_img_processed_count += 1
                            local_pct = min(1.0, current_img_processed_count / total_estimated_imgs)
                            local_progress = self._map_progress(local_pct, progress_start, image_progress_end)
                            
                            if current_img_processed_count % 2 == 0:
                                self._emit_volume_progress(vol_index, total_vols, local_progress, f"Tomo {vol_num}: {current_img_processed_count} imgs")
                    except Exception as e:
                        print(f"Error imagen {img_full_path}: {e}")

                if is_temp_extracted:
                    try: shutil.rmtree(working_path)
                    except: pass

            self._emit_volume_progress(vol_index, total_vols, progress_end - 8, f"Tomo {vol_num}: creando índice")
            uid = str(uuid.uuid4())
            with open(os.path.join(oebps, "nav.xhtml"), "w", encoding="utf-8") as f: f.write(self._build_nav(title, vol_num, toc_entries))
            with open(os.path.join(oebps, "toc.ncx"), "w", encoding="utf-8") as f: f.write(self._build_ncx(title, uid, toc_entries))
            with open(os.path.join(oebps, "content.opf"), "w", encoding="utf-8") as f: f.write(self._build_opf(title, vol_num, uid, manifest, page_items, cover_name, rtl))

            e_name = f"{title} - Vol {vol_num}.epub"
            e_path = os.path.join(self.dst_path, e_name)
            if os.path.exists(e_path): os.remove(e_path)
            
            archive_files = []
            for r, _, fs in os.walk(tmpdir):
                for fi in fs:
                    full = os.path.join(r, fi)
                    arc = os.path.relpath(full, tmpdir)
                    if arc != "mimetype":
                        archive_files.append((full, arc))

            archive_total = max(1, len(archive_files))
            with zipfile.ZipFile(e_path, 'w') as zf:
                self._emit_volume_progress(vol_index, total_vols, progress_end - 5, f"Tomo {vol_num}: empaquetando EPUB")
                zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
                for idx, (full, arc) in enumerate(archive_files, 1):
                    zf.write(full, arc)
                    if idx == archive_total or idx % 20 == 0:
                        local_progress = self._map_progress(idx / archive_total, progress_end - 5, progress_end)
                        self._emit_volume_progress(vol_index, total_vols, local_progress, f"Tomo {vol_num}: empaquetando {idx}/{archive_total}")
            return True, f"Creado: {e_name}", e_path, final_cover_path
            
        except Exception as e:
            traceback.print_exc()
            raise e 
        finally:
            try: shutil.rmtree(tmpdir)
            except: pass

    def create_mobi_for_volume(self, vol: dict, vol_index: int, total_vols: int):
        title = vol.get('title', 'Manga')
        vol_num = vol['number']
        mobi_name = f"{title} - Vol {vol_num}.mobi"
        mobi_path = os.path.join(self.dst_path, mobi_name)
        temp_output_dir = tempfile.mkdtemp(prefix=f"mobi_{title}_{vol_num}_")
        original_dst = self.dst_path

        try:
            self._source_dst_path = original_dst
            self.dst_path = temp_output_dir
            ok, msg, epub_path, cover_path = self.create_epub_for_volume(
                vol, vol_index, total_vols, progress_start=3, progress_end=72
            )
        finally:
            self.dst_path = original_dst
            if hasattr(self, "_source_dst_path"):
                delattr(self, "_source_dst_path")

        if not ok:
            shutil.rmtree(temp_output_dir, ignore_errors=True)
            return False, msg, "", ""

        try:
            self._emit_volume_progress(vol_index, total_vols, 82, f"Tomo {vol_num}: convirtiendo a MOBI")
            ok, msg = self._convert_epub_to_mobi(epub_path, mobi_path)
            if not ok:
                return False, msg, "", ""
            self._emit_volume_progress(vol_index, total_vols, 97, f"Tomo {vol_num}: guardando MOBI")
            return True, f"MOBI Creado: {mobi_name}", mobi_path, cover_path
        finally:
            shutil.rmtree(temp_output_dir, ignore_errors=True)

    def _find_mobi_converter(self):
        names = ["ebook-convert.exe", "ebook-convert", "kindlegen.exe", "kindlegen"]
        app_dir = os.path.dirname(os.path.abspath(__file__))
        project_dir = os.path.dirname(app_dir)
        candidates = []

        for name in names:
            found = shutil.which(name)
            if found:
                candidates.append(found)

        for base in [
            project_dir,
            os.getcwd(),
            os.path.dirname(getattr(__import__("sys"), "executable", "")),
            r"C:\Program Files\Calibre2",
            r"C:\Program Files (x86)\Calibre2",
        ]:
            for name in names:
                candidates.append(os.path.join(base, name))

        for candidate in candidates:
            if candidate and os.path.exists(candidate):
                lower = os.path.basename(candidate).lower()
                if lower.startswith("ebook-convert"):
                    return "calibre", candidate
                if lower.startswith("kindlegen"):
                    return "kindlegen", candidate
        return None, None

    def _convert_epub_to_mobi(self, epub_path: str, mobi_path: str):
        converter_type, converter_path = self._find_mobi_converter()
        if not converter_path:
            return (
                False,
                "Para crear MOBI instala Calibre y deja disponible 'ebook-convert', "
                "o coloca kindlegen.exe junto a la aplicación. EPUB funciona sin esa dependencia.",
            )

        os.makedirs(os.path.dirname(mobi_path), exist_ok=True)
        if os.path.exists(mobi_path):
            os.remove(mobi_path)

        if converter_type == "calibre":
            cmd = [converter_path, epub_path, mobi_path]
            cwd = None
            expected_output = mobi_path
        else:
            cwd = os.path.dirname(epub_path)
            output_name = os.path.basename(mobi_path)
            expected_output = os.path.join(cwd, output_name)
            cmd = [converter_path, epub_path, "-o", output_name]

        try:
            completed = subprocess.run(
                cmd,
                cwd=cwd,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=1800,
                check=False,
            )
        except Exception as e:
            return False, f"No se pudo ejecutar el conversor MOBI: {e}"

        if completed.returncode != 0 or not os.path.exists(expected_output):
            output = (completed.stdout or "").strip()
            if len(output) > 800:
                output = output[-800:]
            return False, f"Error convirtiendo a MOBI con {os.path.basename(converter_path)}.\n{output}"

        if expected_output != mobi_path:
            shutil.move(expected_output, mobi_path)

        return True, "Conversión MOBI completada"

    def _build_opf(self, title, vol, uid, man, pgs, cov, rtl):
        m_items = []
        s_items = []
        if cov: m_items.append(f'<item id="cover" href="images/{cov}" media-type="image/jpeg" properties="cover-image"/>')
        m_items.append('<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>')
        m_items.append('<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>')
        for i, (_, r) in enumerate(man, 1): m_items.append(f'<item id="img{i}" href="{r}" media-type="image/jpeg"/>')
        for i, (p, _) in enumerate(pgs, 1):
            m_items.append(f'<item id="p{i}" href="pages/{p}" media-type="application/xhtml+xml"/>')
            s_items.append(f'<itemref idref="p{i}"/>')
        
        return f'''<?xml version='1.0' encoding='utf-8'?>
<package xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid" version="3.0" xml:lang="es" prefix="rendition: http://www.idpf.org/vocab/rendition/#">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="uid">{uid}</dc:identifier>
    <dc:title>{title} - Vol. {vol}</dc:title>
    <dc:creator>{self.author}</dc:creator>
    <dc:language>es</dc:language>
    <meta property="dcterms:modified">{datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}</meta>
    <meta property="rendition:layout">pre-paginated</meta>
    <meta property="rendition:orientation">portrait</meta>
    <meta property="rendition:spread">auto</meta>
    <meta name="fixed-layout" content="true"/>
    <meta name="book-type" content="comic"/>
    <meta name="orientation-lock" content="portrait"/>
    <meta name="original-resolution" content="{self.max_w}x{self.max_h}"/>
    <meta name="primary-writing-mode" content="{'horizontal-rl' if rtl else 'horizontal-lr'}"/>
    <meta name="zero-gutter" content="true"/>
    <meta name="zero-margin" content="true"/>
    <meta name="RegionMagnification" content="true"/>
  </metadata>
  <manifest>{chr(10).join(m_items)}</manifest>
  <spine toc="ncx" page-progression-direction="{'rtl' if rtl else 'ltr'}">{chr(10).join(s_items)}</spine>
</package>'''

    def _build_nav(self, t, v, toc):
        li = "".join([f'<li><a href="pages/{f}">{l}</a></li>' for l, f in toc])
        return f'''<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Nav</title></head><body><nav epub:type="toc" id="toc"><h1>{t} ({v})</h1><ol>{li}</ol></nav></body></html>'''

    def _build_ncx(self, t, uid, toc):
        pts = "".join([f'<navPoint id="np-{i}" playOrder="{i}"><navLabel><text>{l}</text></navLabel><content src="pages/{f}"/></navPoint>' for i, (l, f) in enumerate(toc, 1)])
        return f'''<?xml version="1.0" encoding="UTF-8"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1"><head><meta name="dtb:uid" content="{uid}"/><meta name="dtb:depth" content="1"/><meta name="dtb:totalPageCount" content="0"/><meta name="dtb:maxPageNumber" content="0"/></head><docTitle><text>{t}</text></docTitle><navMap>{pts}</navMap></ncx>'''

    def cancel(self): self.cancelled = True
