# image_type_classifier.py
class ImageTypeClassifier:
    def classify(self, profile: dict) -> str:
        res = profile["resolution"]
        ar = profile["aspect_ratio"]
        size_kb = profile.get("file_size_kb", 0)
        quality = profile.get("jpeg_quality_estimate", 75)

        # Screenshot / Print de rede social
        if (res < 1_500_000 or size_kb < 450) and 0.4 < ar < 0.75:
            return "screenshot"

        # Foto de câmera original (celulares modernos)
        if (res > 4_000_000 and profile.get("has_strong_exif", False)) or (
            res > 5_500_000 and quality > 65
        ):
            return "camera_original"

        # Retrato / Selfie
        if 0.75 < ar < 1.4 and res > 700_000:
            return "portrait"

        # Paisagem
        if (ar > 1.55 or ar < 0.65) and res > 1_200_000:
            return "landscape"

        # Baixa resolução / Meme
        if res < 900_000:
            return "low_res_meme"

        # Muito comprimida
        if quality < 58 or size_kb < 250:
            return "highly_compressed"

        return "generic"
