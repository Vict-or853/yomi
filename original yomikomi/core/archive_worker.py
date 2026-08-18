"""Archive helpers for CBZ/ZIP/CBR/RAR sources."""

import os
import re
import shutil
import tempfile
import zipfile
from functools import lru_cache
from typing import Optional

try:
    import rarfile
except ImportError:
    rarfile = None

from config import AppConstants, logger

class ArchiveManager:
    @staticmethod
    def is_archive(path: str) -> bool:
        return path.lower().endswith(AppConstants.SUPPORTED_ARCHIVES)

    @staticmethod
    def extract_to_temp(archive_path: str) -> Optional[str]:
        temp_dir = tempfile.mkdtemp(prefix="yk_extract_")
        try:
            if archive_path.lower().endswith(('.cbz', '.zip')):
                with zipfile.ZipFile(archive_path, 'r') as z:
                    z.extractall(temp_dir)
                return temp_dir
            
            elif archive_path.lower().endswith(('.cbr', '.rar')):
                if rarfile is None:
                    logger.error("Librería 'rarfile' no instalada.")
                    return None
                with rarfile.RarFile(archive_path) as r:
                    r.extractall(temp_dir)
                return temp_dir
        except Exception as e:
            logger.error(f"Error extrayendo {archive_path}: {e}")
            shutil.rmtree(temp_dir, ignore_errors=True)
            return None
        return None


def configure_unrar_tool(tool_path: str) -> bool:
    if tool_path and rarfile:
        rarfile.UNRAR_TOOL = tool_path
        return True
    return False


class ChapterParser:
    @staticmethod
    @lru_cache(maxsize=1000)
    def parse_chapter_number(name: str) -> Optional[float]:
        if not name:
            return None
        s = name.lower().replace(",", ".").replace("_", ".")
        patterns = [
            r'(?:cap[íi]tulo|capitulo|chapter)\s*[:\-\.]?\s*([0-9]+(?:\.[0-9]+)?)',
            r'\b(?:vol(?:umen)?|v|tomo)\s*[:\-\.]?\s*([0-9]+(?:\.[0-9]+)?)\b',
            r'^\s*([0-9]+(?:\.[0-9]+)?)\s*$',
            r'([0-9]+(?:\.[0-9]+)?)\s*[-\–\—]',
        ]
        for pat in patterns:
            m = re.search(pat, s, re.IGNORECASE)
            if m:
                try:
                    num = float(m.group(1))
                    if 0 < num < 10000:
                        return num
                except Exception:
                    continue
        return None


def natural_sort_key(path: str):
    name = os.path.basename(path).lower()
    return [int(part) if part.isdigit() else part for part in re.split(r'(\d+)', name)]


def find_images_in_path(path: str) -> list[str]:
    """Return images under a folder/archive, extracting nested archives when needed."""
    if not path or not os.path.exists(path):
        return []

    search_roots = []
    if ArchiveManager.is_archive(path):
        extracted = ArchiveManager.extract_to_temp(path)
        if extracted:
            search_roots.append(extracted)
    elif os.path.isdir(path):
        search_roots.append(path)
    elif path.lower().endswith(AppConstants.SUPPORTED_IMAGE_FORMATS):
        return [path]

    images = []
    for root_path in search_roots:
        for root, _, files in os.walk(root_path):
            for file_name in files:
                full_path = os.path.join(root, file_name)
                lower_name = file_name.lower()
                if lower_name.endswith(AppConstants.SUPPORTED_IMAGE_FORMATS):
                    images.append(full_path)
                elif ArchiveManager.is_archive(full_path):
                    nested = ArchiveManager.extract_to_temp(full_path)
                    if nested:
                        images.extend(find_images_in_path(nested))

    return sorted(dict.fromkeys(images), key=natural_sort_key)
