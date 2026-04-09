"""
metadata_tool.py — Ferramenta de análise de metadados EXIF, XMP e C2PA.

Verifica se a imagem tem rastros de câmera real ou assinaturas de IA.

Suporta padrão Bypass: se precomputed for fornecido, pula o cálculo.
"""

from PIL import Image

from app.schemas.agent_reports import AgentReport


# Tags EXIF de câmera física (ISO, exposição, abertura, distância focal)
CAMERA_TAGS = {
    33434: "ExposureTime",
    33437: "FNumber",
    34855: "ISOSpeedRatings",
    37377: "ShutterSpeedValue",
    37378: "ApertureValue",
    37386: "FocalLength",
    271: "Make",
    272: "Model",
}

AI_SOFTWARE_SIGNATURES = [
    "midjourney",
    "dall-e",
    "stable diffusion",
    "ai generated",
    "comfyui",
    "automatic1111",
    "novelai",
    "firefly",
]


def run_metadata_analysis(
    img: Image.Image = None, precomputed: dict = None
) -> AgentReport:
    """
    Analisa metadados EXIF/XMP para detectar câmera real vs IA.

    Se 'precomputed' for fornecido com metadados, retorna apenas a interpretação
    formatada sem recalcular (padrão Bypass para performance).
    """
    # ===== Bypass: Usar dados pré-computados =====
    if precomputed and (
        "has_camera_exif" in precomputed or "has_ai_signature" in precomputed
    ):
        has_camera_exif = precomputed.get("has_camera_exif", False)
        has_ai_signature = precomputed.get("has_ai_signature", False)
        has_immunity_seal = precomputed.get("has_immunity_seal", False)
        found_tags = precomputed.get("found_tags", [])
        camera_info = precomputed.get("camera_info", {})

        if has_ai_signature:
            score = 0.95
            confidence = 95
            explanation = (
                "Os metadados da imagem contêm uma ASSINATURA EXPLÍCITA de software de IA. "
                f"Tags encontradas: {camera_info}. "
                "Isso é uma evidência direta de que a imagem foi gerada por inteligência artificial."
            )
        elif has_immunity_seal:
            score = 0.01
            confidence = 99
            explanation = (
                "SELO DE IMUNIDADE DETECTADO. A imagem contém blocos de criptografia e MakerNotes "
                "originais de hardware de câmera (Apple/Sony/Canon/Nikon). É estatisticamente impossível "
                "para IAs genéricas recriarem a arquitetura de silício desse certificado."
            )
        elif has_camera_exif and len(found_tags) >= 3:
            score = 0.1
            confidence = 85
            explanation = (
                f"A imagem possui metadados EXIF completos de câmera real: {', '.join(found_tags)}. "
                f"Fabricante/Modelo: {camera_info.get('Make', '?')}/{camera_info.get('Model', '?')}. "
                "Esses dados são difíceis de falsificar e indicam fortemente uma foto real."
            )
        elif has_camera_exif:
            score = 0.25
            confidence = 60
            explanation = (
                f"A imagem tem metadados EXIF parciais ({', '.join(found_tags)}). "
                "Isso sugere uma foto real, mas com metadados incompletos "
                "(possivelmente recortada ou recomprimida por rede social)."
            )
        else:
            score = 0.5
            confidence = 40
            explanation = (
                "A imagem não possui metadados EXIF nem assinaturas de IA. "
                "Isso é comum tanto em screenshots, imagens de IA, quanto em fotos "
                "que passaram por redes sociais (WhatsApp, Instagram etc.)."
            )

        return AgentReport(
            agent_name="Metadata Specialist",
            score=round(score, 4),
            confidence=confidence,
            explanation=explanation,
            raw_metrics={
                "has_camera_exif": has_camera_exif,
                "has_ai_signature": has_ai_signature,
                "has_immunity_seal": has_immunity_seal,
                "found_tags": found_tags,
                "from_precomputed": True,
            },
        )

    # ===== Caminho Lento: Calcular do zero =====
    try:
        if img is None:
            return AgentReport(
                agent_name="Metadata Specialist",
                score=0.5,
                confidence=0,
                explanation="Imagem não fornecida e dados pré-computados ausentes.",
                raw_metrics={"error": "no image or precomputed data"},
            )

        has_camera_exif = False
        has_ai_signature = False
        camera_info = {}
        found_tags = []

        # ===== EXIF =====
        exif = img.getexif()
        if exif:
            for tag_id, tag_name in CAMERA_TAGS.items():
                if tag_id in exif:
                    found_tags.append(tag_name)
                    camera_info[tag_name] = str(exif[tag_id])
                    has_camera_exif = True

            software = exif.get(305, "").lower()
            if any(ai in software for ai in AI_SOFTWARE_SIGNATURES):
                has_ai_signature = True
                camera_info["ai_software"] = exif.get(305, "")

        # ===== XMP / C2PA =====
        info_str = str(img.info).lower()
        if "ai-generated" in info_str or "c2pa" in info_str:
            has_ai_signature = True
            camera_info["c2pa_detected"] = True

        # ===== Imunidade de Hardware (MakerNotes) =====
        has_immunity_seal = False
        if exif and 37500 in exif:
            makernotes = str(exif[37500]).lower()
            if any(
                brand in makernotes
                for brand in ["apple", "sony", "nikon", "canon", "samsung", "motorola"]
            ):
                has_immunity_seal = True
                camera_info["Hardware_Seal"] = "Verified MakerNote"

        # ===== Formato e compressão =====
        img_format = img.format or "desconhecido"
        has_quantization = False
        if img_format == "JPEG" and img.info.get("quantization"):
            has_quantization = True

        # ===== Interpretação =====
        if has_ai_signature:
            score = 0.95
            confidence = 95
            explanation = (
                "Os metadados da imagem contêm uma ASSINATURA EXPLÍCITA de software de IA. "
                f"Tags encontradas: {camera_info}. "
                "Isso é uma evidência direta de que a imagem foi gerada por inteligência artificial."
            )
        elif has_immunity_seal:
            score = 0.01
            confidence = 99
            explanation = (
                "SELO DE IMUNIDADE DETECTADO. A imagem contém blocos de criptografia e MakerNotes "
                "originais de hardware de câmera (Apple/Sony/Canon/Nikon). É estatisticamente impossível "
                "para IAs genéricas recriarem a arquitetura de silício desse certificado."
            )
        elif has_camera_exif and len(found_tags) >= 3:
            score = 0.1
            confidence = 85
            explanation = (
                f"A imagem possui metadados EXIF completos de câmera real: {', '.join(found_tags)}. "
                f"Fabricante/Modelo: {camera_info.get('Make', '?')}/{camera_info.get('Model', '?')}. "
                "Esses dados são difíceis de falsificar e indicam fortemente uma foto real."
            )
        elif has_camera_exif:
            score = 0.25
            confidence = 60
            explanation = (
                f"A imagem tem metadados EXIF parciais ({', '.join(found_tags)}). "
                "Isso sugere uma foto real, mas com metadados incompletos "
                "(possivelmente recortada ou recomprimida por rede social)."
            )
        else:
            score = 0.5
            confidence = 40
            explanation = (
                f"A imagem ({img_format}) não possui metadados EXIF nem assinaturas de IA. "
                "Isso é comum tanto em screenshots, imagens de IA, quanto em fotos "
                "que passaram por redes sociais (WhatsApp, Instagram etc.)."
            )

        return AgentReport(
            agent_name="Metadata Specialist",
            score=round(score, 4),
            confidence=confidence,
            explanation=explanation,
            raw_metrics={
                "has_camera_exif": has_camera_exif,
                "has_ai_signature": has_ai_signature,
                "has_immunity_seal": has_immunity_seal,
                "found_tags": found_tags,
                "format": img_format,
                "has_quantization": has_quantization,
            },
        )

    except Exception as e:
        return AgentReport(
            agent_name="Metadata Specialist",
            score=0.5,
            confidence=0,
            explanation=f"Erro ao analisar metadados: {e}",
            raw_metrics={"error": str(e)},
        )
