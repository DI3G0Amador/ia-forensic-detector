"""
screenshot_tool.py — Ferramenta para detecção de prints de tela.

Prints de tela descartam o ruído de sensor original e podem mascarar manipulações.
Esta ferramenta busca por evidências de captura de tela via metadados, proporção
de tela e heurísticas de barra de status (UI).
"""

from PIL import Image
import numpy as np

SCREENSHOT_KEYWORDS = [
    "screenshot",
    "screen capture",
    "snipping tool",
    "snag",
    "iphone",
    "android",
    "windows",
    "mac os",
]

# Proporções comuns de captura de tela de celulares (largura/altura ou altura/largura)
COMMON_ASPECT_RATIOS = [
    16 / 9,  # Tradicional
    18 / 9,  # Android moderno
    19.5 / 9,  # iPhone
    20 / 9,  # Samsung
    21 / 9,
]


def analyze_screenshot(img: Image.Image) -> tuple[bool, str, dict]:
    """
    Analisa se a imagem é um print de tela.
    Retorna: (is_screenshot, reason, metrics)
    """
    try:
        width, height = img.size
        img_format = (img.format or "desconhecido").lower()
        aspect_ratio = max(width, height) / min(width, height)

        is_screenshot = False
        reason = ""
        metrics = {
            "is_screenshot": False,
            "matched_keyword": None,
            "matched_aspect_ratio": None,
            "format": img_format,
        }

        # 1. Metadados (Software/Creator)
        exif = img.getexif()
        software_field = ""
        if exif:
            software_field = str(exif.get(305, "")).lower()  # Software tag

        for keyword in SCREENSHOT_KEYWORDS:
            if keyword in software_field:
                is_screenshot = True
                reason = f"Metadados indicam ferramenta de captura: {keyword}"
                metrics["matched_keyword"] = keyword
                break

        # 2. Resolução / Proporção de Tela
        # Se for PNG e tiver proporção exata de celular, altíssima chance de print.
        matched_ratio = None
        for ratio in COMMON_ASPECT_RATIOS:
            if abs(aspect_ratio - ratio) < 0.05:  # Margem de tolerância
                matched_ratio = ratio
                metrics["matched_aspect_ratio"] = ratio
                break

        if not is_screenshot and matched_ratio is not None and img_format == "png":
            is_screenshot = True
            reason = (
                f"Proporção típica de smartphone ({matched_ratio:.2f}:1) salva em PNG."
            )

        # 3. Heurística de Barra de Status (Cor Sólida no topo/rodapé)
        # Em muitos prints do WhatsApp/Instagram, o topo ou rodapé pode ser quase uma cor sólida.
        if not is_screenshot:
            try:
                img_array = np.array(img.convert("RGB"))
                top_bar = img_array[:10, :, :]
                bottom_bar = img_array[-10:, :, :]

                # Se a variância de cores no topo ou rodapé for quase zero, é uma barra de UI
                var_top = np.var(top_bar)
                var_bottom = np.var(bottom_bar)

                if var_top < 5.0 or var_bottom < 5.0:
                    # Pode ser UI, mas precisamos de outra evidência para não dar falso positivo
                    if matched_ratio is not None:
                        is_screenshot = True
                        reason = "Bordas de cor sólida (indicam barra de status ou app) + proporção de smartphone."
                        metrics["ui_bars_detected"] = True
            except Exception:
                pass

        metrics["is_screenshot"] = is_screenshot
        return is_screenshot, reason, metrics

    except Exception as e:
        return False, f"Erro na detecção de print: {e}", {"error": str(e)}


def extract_screenshot_focus_region(img: Image.Image) -> tuple[Image.Image, dict]:
    """
    Extrai uma região central de foco para screenshots de apps sociais.

    Objetivo: reduzir ruído de UI (barras, ícones, comentários) que causa
    falso positivo em CMFD ao analisar a tela inteira.

    Estratégia leve e determinística (baixo custo):
    - remove margens laterais pequenas
    - remove topo/rodapé onde normalmente ficam barras de navegação e UI
    - mantém o miolo da tela, onde geralmente está a foto principal
    """
    try:
        width, height = img.size

        # Evita recortes agressivos em imagens pequenas
        if width < 320 or height < 320:
            return img, {
                "applied": False,
                "reason": "image_too_small",
                "bbox": (0, 0, width, height),
            }

        # Crop conservador para telas de apps (Instagram/WhatsApp/TikTok/etc)
        x0 = int(width * 0.06)
        x1 = int(width * 0.94)
        y0 = int(height * 0.12)
        y1 = int(height * 0.88)

        # Sanidade mínima de dimensão útil
        if (x1 - x0) < int(width * 0.45) or (y1 - y0) < int(height * 0.45):
            return img, {
                "applied": False,
                "reason": "roi_too_small",
                "bbox": (0, 0, width, height),
            }

        cropped = img.crop((x0, y0, x1, y1))
        return cropped, {
            "applied": True,
            "reason": "screenshot_ui_crop",
            "bbox": (x0, y0, x1, y1),
        }
    except Exception as e:
        width, height = img.size
        return img, {
            "applied": False,
            "reason": f"crop_error:{e}",
            "bbox": (0, 0, width, height),
        }
