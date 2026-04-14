# orchestrator.py
from PIL import Image
from .image_profiler import ImageProfiler
from .image_type_classifier import ImageTypeClassifier


class AdaptiveOrchestrator:
    def __init__(self):
        self.profiler = ImageProfiler()
        self.classifier = ImageTypeClassifier()

    def analyze(self, img: Image.Image, image_bytes: bytes = None) -> dict:
        profile = self.profiler.run(img, image_bytes)
        image_type = self.classifier.classify(profile)
        route_config = self._get_route_config(image_type, profile)

        early_result = self._check_early_exit(profile, image_type, route_config)
        if early_result:
            early_result.update(
                {"image_type": image_type, "profile": profile, "early_exit": True}
            )
            return early_result

        return {
            "image_type": image_type,
            "profile": profile,
            "route_config": route_config,
            "early_exit": False,
            "needs_full_analysis": True,
        }

    def _get_route_config(self, image_type: str, profile: dict) -> dict:
        configs = {
            "screenshot": {
                "motors": ["convnext", "metadata", "beauty_filter", "cmfd"],
                "weights": {"convnext": 0.85, "prnu": 0.02, "ela": 0.08, "fft": 0.05},
                "early_exit_threshold": 0.88,
            },
            "camera_original": {
                "motors": ["prnu", "cfa", "ela", "metadata", "convnext"],
                "weights": {"convnext": 0.35, "prnu": 0.40, "cfa": 0.15, "ela": 0.10},
                "early_exit_threshold": 0.94,
            },
            "portrait": {
                "motors": ["convnext", "anatomy", "fft", "deepfake"],
                "weights": {"convnext": 0.55, "anatomy": 0.35, "deepfake": 0.10},
                "early_exit_threshold": 0.90,
            },
            "landscape": {
                "motors": ["prnu", "fft", "laplace", "convnext"],
                "weights": {"convnext": 0.45, "prnu": 0.30, "fft": 0.15},
                "early_exit_threshold": 0.85,
            },
            "low_res_meme": {
                "motors": ["convnext", "ela"],
                "weights": {"convnext": 0.75},
                "early_exit_threshold": 0.88,
            },
            "highly_compressed": {
                "motors": ["convnext", "metadata"],
                "weights": {"convnext": 0.90},
                "early_exit_threshold": 0.92,
            },
            "generic": {
                "motors": ["convnext", "prnu", "ela"],
                "weights": {"convnext": 0.60, "prnu": 0.20, "ela": 0.20},
                "early_exit_threshold": 0.85,
            },
        }
        return configs.get(image_type, configs["generic"])

    def _check_early_exit(
        self, profile: dict, image_type: str, route: dict
    ) -> dict | None:
        # Porto Seguro Real (Câmera)
        if image_type == "camera_original" and profile.get("has_strong_exif"):
            return {
                "fake_score": 0.09,
                "classification": "Real (Porto Seguro - EXIF + Física)",
                "early_exit": True,
            }

        # Screenshots muito comprimidos -> Incerto (evita falso positivo)
        if image_type == "screenshot":
            quality = profile.get("jpeg_quality_estimate", 75)
            if quality < 65:
                return {
                    "fake_score": 0.48,
                    "classification": "Incerto (Screenshot Comprimido)",
                    "early_exit": True,
                }

            # Se qualidade razoável, ainda roda ConvNeXt com peso alto

        # Low quality / memes - CONTINUA PARA FUSÃO (Sprint 13/14)
        # Removido early exit de 0.45 para permitir score adaptativo J
        return None

        return None
