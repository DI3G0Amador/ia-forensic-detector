from PIL import Image
import numpy as np
from dataclasses import dataclass
from typing import Dict
from tools.screenshot_tool import analyze_screenshot


@dataclass
class ImageContext:
    is_screenshot: bool
    is_low_res: bool
    is_high_compression: bool
    is_portrait: bool
    estimated_quality: int
    weight_multipliers: Dict[str, float]


class ContextClassifier:
    """
    Classifica o contexto da imagem (origem provável e qualidade)
    para ajustar dinamicamente os pesos dos motores forenses.
    """

    @staticmethod
    def _detect_blockiness(img: Image.Image) -> float:
        """
        Calcula o nível de 'blockiness' (artefatos 8x8 de JPEG).
        Retorna um valor de 0 a 1 (0 = limpa, 1 = muito comprimida).
        """
        try:
            # Converte para tons de cinza e redimensiona se for gigante
            gray = img.convert("L")
            if max(gray.size) > 1024:
                gray.thumbnail((1024, 1024))

            arr = np.array(gray).astype(float)
            h, w = arr.shape
            if h < 16 or w < 16:
                return 0.0

            # Diferença vertical nas bordas 8x8
            diff_v = np.abs(arr[7 : h - 8 : 8, :] - arr[8 : h - 8 : 8, :])
            # Diferença vertical dentro dos blocos (referência)
            ref_v = np.abs(arr[4 : h - 11 : 8, :] - arr[5 : h - 11 : 8, :])

            score_v = np.mean(diff_v) / (np.mean(ref_v) + 1e-5)

            # Diferença horizontal nas bordas 8x8
            diff_h = np.abs(arr[:, 7 : w - 8 : 8] - arr[:, 8 : w - 8 : 8])
            ref_h = np.abs(arr[:, 4 : w - 11 : 8] - arr[:, 5 : w - 11 : 8])

            score_h = np.mean(diff_h) / (np.mean(ref_h) + 1e-5)

            # Scores acima de 1.5 indicam descontinuidade nas bordas 8x8 (compressão agressiva)
            final_score = (score_v + score_h) / 2.0
            return float(min(1.0, max(0.0, (final_score - 1.0) / 2.0)))
        except:
            return 0.0

    @staticmethod
    def classify(img: Image.Image) -> ImageContext:
        width, height = img.size

        # 1. Detecção de Screenshot (Usa a ferramenta existente + melhorias)
        is_scr, reason, scr_metrics = analyze_screenshot(img)

        # 2. Resolução (Imagens < 800px perdem detalhes de alta frequência como PRNU)
        is_low_res = width * height < 1200 * 1000

        # 3. Estimativa de Compressão (Heurística baseada em blocos 8x8)
        block_score = ContextClassifier._detect_blockiness(img)
        is_high_compression = block_score > 0.4

        estimated_quality = 95
        if is_high_compression:
            estimated_quality = 70
        elif is_scr:
            estimated_quality = 80

        # DETERMINAÇÃO DO CAMINHO (PATHWAY)
        # Dirty: Print OU Alta Compressão OU Resolução muito baixa
        is_dirty = is_scr or (block_score > 0.3) or (width * height < 800 * 600)

        # 4. Cálculo de Multiplicadores de Peso
        multipliers = {
            "ml": 1.0,  # ML é geralmente o mais robusto a compressão
            "prnu": 1.0,
            "cfa": 1.0,
            "fft": 1.0,
            "ela": 1.0,
            "anatomy": 1.0,
            "cmfd": 1.0,
        }

        # AJUSTES AGRESSIVOS BASEADOS NO CAMINHO
        if is_dirty:
            # Em imagens sujas, ignoramos sinais de hardware que o Photoshop/WhatsApp destrói
            multipliers["prnu"] = 0.05
            multipliers["cfa"] = 0.05
            multipliers["fft"] = 0.2
            multipliers["ela"] = 0.8
            # CMFD permanece ativo; a supressão fina de UI é feita no FusionEngine
            # com guard-rail por quantidade extrema de matches em screenshot.
            multipliers["cmfd"] = 1.0
            multipliers["ml"] = 1.3  # Força total no ConvNeXtV2
            multipliers["anatomy"] = 1.5  # Força total em Biometria
        else:
            # Imagens limpas: Física é soberana
            multipliers["prnu"] = 1.2
            multipliers["cfa"] = 1.1
            multipliers["ml"] = 0.9
            multipliers["anatomy"] = 1.0

        return ImageContext(
            is_screenshot=is_scr,
            is_low_res=is_low_res,
            is_high_compression=is_high_compression,
            is_portrait=(height > width),
            estimated_quality=estimated_quality,
            weight_multipliers=multipliers,
        )
