"""Image transformations used while building CBZ/EPUB output."""

from typing import List

from PIL import Image, ImageChops, ImageOps

from config import logger

class ImageProcessor:
    @staticmethod
    def process_image(img_path: str, split_double: bool, crop: bool, rtl: bool, upscale: bool, gamma: float, fill_black: bool, keep_color: bool, max_w: int, max_h: int) -> List[Image.Image]:
        processed_images = []
        try:
            with Image.open(img_path) as img:
                if img.mode != 'RGB': 
                    img = img.convert('RGB')
                
                w, h = img.size
                is_landscape = w > (h * 1.2)
                
                if is_landscape:
                    if split_double:
                        left_part = img.crop((0, 0, w // 2, h))
                        right_part = img.crop((w // 2, 0, w, h))
                        parts = [right_part, left_part] if rtl else [left_part, right_part]
                    else:
                        img_rotated = img.rotate(90, expand=True)
                        parts = [img_rotated]
                else:
                    parts = [img]
                
                for part in parts:
                    final_img = part
                    
                    if crop: 
                        final_img = ImageProcessor._autocrop(final_img)
                    
                    final_img = ImageProcessor._resize_smart(final_img, max_w, max_h, upscale, fill_black)
                    
                    if keep_color:
                        if final_img.mode != 'RGB':
                            final_img = final_img.convert('RGB')
                    else:
                        final_img = ImageOps.grayscale(final_img)
                    
                    if gamma != 1.0: 
                        final_img = ImageProcessor._apply_gamma(final_img, gamma)
                    
                    processed_images.append(final_img.copy())
                    
        except Exception as e:
            logger.error(f"Error procesando imagen {img_path}: {e}")
            try: processed_images.append(Image.open(img_path).convert('RGB'))
            except: pass
        return processed_images

    @staticmethod
    def _autocrop(img: Image.Image) -> Image.Image:
        try:
            bg = Image.new(img.mode, img.size, img.getpixel((0, 0)))
            diff = ImageChops.difference(img, bg)
            diff = ImageChops.add(diff, diff, 2.0, -100)
            bbox = diff.getbbox()
            if bbox: return img.crop(bbox)
            return img
        except Exception: return img

    @staticmethod
    def _resize_smart(img: Image.Image, max_w: int, max_h: int, upscale: bool, fill_black: bool) -> Image.Image:
        w, h = img.size
        ratio_w = max_w / w
        ratio_h = max_h / h
        scale = min(ratio_w, ratio_h)
        if not upscale and scale > 1.0: scale = 1.0
        new_w = int(w * scale)
        new_h = int(h * scale)
        
        resample_method = Image.Resampling.LANCZOS
        resized_img = img.resize((new_w, new_h), resample_method)
        
        bg_color = (0, 0, 0) if fill_black else (255, 255, 255)
        new_img = Image.new("RGB", (max_w, max_h), bg_color)
        
        offset_x = (max_w - new_w) // 2
        offset_y = (max_h - new_h) // 2
        new_img.paste(resized_img, (offset_x, offset_y))
        return new_img

    @staticmethod
    def _apply_gamma(img: Image.Image, gamma: float = 1.0) -> Image.Image:
        inv_gamma = 1.0 / gamma
        table = [int(((i / 255.0) ** inv_gamma) * 255) for i in range(256)]
        
        if img.mode == 'L':
            img = img.point(table)
        else:
            img = img.point(table * 3)
        return img
