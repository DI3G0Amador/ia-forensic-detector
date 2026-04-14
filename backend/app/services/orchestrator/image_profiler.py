# image_profiler.py
import numpy as np
from PIL import Image
import io


class ImageProfiler:
    def run(self, img: Image.Image, image_bytes: bytes = None) -> dict:
        profile = {}

        profile["width"] = img.width
        profile["height"] = img.height
        profile["resolution"] = img.width * img.height
        profile["aspect_ratio"] = round(img.width / img.height, 3)
        profile["format"] = img.format or "UNKNOWN"

        img_rgb = img.convert("RGB")
        img_array = np.array(img_rgb)

        profile["entropy"] = float(np.std(img_array))
        profile["brightness_var"] = float(np.var(img_array))
        profile["mean_brightness"] = float(np.mean(img_array))
        profile["is_low_light"] = profile["mean_brightness"] < 75

        profile["jpeg_quality_estimate"] = self._estimate_jpeg_quality(img, image_bytes)
        profile["file_size_kb"] = len(image_bytes) / 1024 if image_bytes else 0

        # EXIF
        exif = img.getexif()
        profile["has_exif"] = bool(exif)
        profile["has_strong_exif"] = bool(exif and len(exif) > 8)

        return profile

    def _estimate_jpeg_quality(self, img: Image.Image, image_bytes=None) -> float:
        """Estimativa melhorada de qualidade JPEG"""
        try:
            if image_bytes is None:
                buf = io.BytesIO()
                img.convert("RGB").save(buf, format="JPEG", quality=95, optimize=True)
                image_bytes = buf.getvalue()

            size_kb = len(image_bytes) / 1024

            # Lógica mais inteligente baseada em tamanho + resolução
            if size_kb < 150:
                return 45.0
            elif size_kb < 400:
                return 65.0
            elif size_kb < 800:
                return 78.0
            elif size_kb < 1500:
                return 85.0
            else:
                return 92.0
        except:
            return 75.0
