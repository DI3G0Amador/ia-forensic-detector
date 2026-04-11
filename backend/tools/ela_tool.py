"""
ela_tool.py — Ferramenta de Error Level Analysis.

Reusa simple_ela() do forense.py, adicionando interpretação
dos resultados em um AgentReport estruturado.

Suporta padrão Bypass: se precomputed for fornecido, pula o cálculo.
"""

import base64
import io
import numpy as np
from PIL import Image, ImageChops

from app.schemas.agent_reports import AgentReport


def run_ela_analysis(img: Image.Image = None, precomputed: dict = None) -> AgentReport:
    """
    Executa ELA na imagem e retorna relatório estruturado.

    Se 'precomputed' for fornecido com 'ela_score', retorna apenas a interpretação
    formatada sem recalcular (padrão Bypass para performance).
    """

    # ===== 1. Obtenção dos Dados (Bypass ou Cálculo) =====
    if precomputed and "ela_tampering" in precomputed:
        ela_tampering = precomputed["ela_tampering"]
        ela_origin = precomputed.get("ela_origin", precomputed.get("ela_score", 0.0))
        ela_score = max(ela_tampering, ela_origin)

        pct_high = precomputed.get("pct_high_diff", 0.0)
        max_diff = precomputed.get("max_diff", 0.0)
        ela_base64 = precomputed.get("ela_heatmap")  # Nome correto v12
        is_screenshot = precomputed.get("is_screenshot", False)
        from_precomputed = True
    elif precomputed and "ela_score" in precomputed:
        # Retrocompatibilidade
        ela_score = precomputed["ela_score"]
        ela_tampering = ela_score
        ela_origin = ela_score
        pct_high = precomputed.get("pct_high_diff", 0.0)
        max_diff = precomputed.get("max_diff", 0.0)
        ela_base64 = precomputed.get("ela_heatmap")
        is_screenshot = precomputed.get("is_screenshot", False)
        from_precomputed = True
    else:
        from_precomputed = False
        try:
            if img is None:
                return AgentReport(
                    agent_name="ELA Specialist",
                    score=0.5,
                    confidence=0,
                    explanation="Imagem não fornecida e dados pré-computados ausentes.",
                    raw_metrics={"error": "no image or precomputed data"},
                )
            img_rgb = img.convert("RGB")
            temp_io = io.BytesIO()
            img_rgb.save(temp_io, format="JPEG", quality=95)
            temp_io.seek(0)
            img_compressed = Image.open(temp_io)
            diff = ImageChops.difference(img_rgb, img_compressed)
            diff_array = np.array(diff)
            ela_score = float(np.mean(diff_array))
            diff_gray = np.mean(diff_array, axis=2)
            pct_high = float(np.mean(diff_gray > 10) * 100)
            max_diff = float(np.max(diff_gray))
            p99 = np.percentile(diff_gray, 99.5)
            scale = 255.0 / p99 if p99 > 0 else 1
            diff_scaled = diff.point(lambda i: min(255, i * scale)).convert("L")
            zero = Image.new("L", diff_scaled.size, 0)
            diff_heatmap = Image.merge("RGB", (diff_scaled, zero, zero))
            ela_io = io.BytesIO()
            diff_heatmap.save(ela_io, format="JPEG", quality=85)
            ela_base64 = base64.b64encode(ela_io.getvalue()).decode("utf-8")
            if not ela_base64.startswith("data:"):
                ela_base64 = f"data:image/jpeg;base64,{ela_base64}"
            is_screenshot = False
        except Exception as e:
            return AgentReport(
                agent_name="ELA Specialist",
                score=0.5,
                confidence=0,
                explanation=f"Erro no ELA: {e}",
            )

    # ===== 2. Interpretação Unificada (SPRINT 12 - DUAL) =====
    if ela_tampering > 0.80 or ela_origin > 0.80:
        score = max(ela_tampering, ela_origin)
        confidence = 85

        details = []
        if ela_origin > 0.70:
            details.append(
                "assinatura de compressão global coerente com algoritmos generativos (IA)"
            )
        if ela_tampering > 0.70:
            details.append(
                "picos de inconsistência local detectados (Edição Manual/Photoshop)"
            )

        explanation = f"Anomalias de compressão detectadas: {'; '.join(details)}. (score_ia={ela_origin:.2f}, score_edit={ela_tampering:.2f})."
    elif ela_tampering > 0.40 or ela_origin > 0.40:
        score = max(ela_tampering, ela_origin)
        confidence = 65
        explanation = f"Variações moderadas de compressão. Pode indicar recompressão profunda ou edição leve localizada (score_edit={ela_tampering:.2f})."
    else:
        score = max(ela_tampering, ela_origin)
        confidence = 80
        explanation = f"Compressão uniforme e orgânica (score={score:.2f}). Típico de fotos reais sem manipulação digital significativa."

    return AgentReport(
        agent_name="ELA Specialist",
        score=round(min(1.0, max(0.0, score)), 4),
        confidence=confidence,
        explanation=explanation,
        evidence=ela_base64,
        raw_metrics={
            "ela_score": round(ela_score, 4),
            "ela_origin": round(ela_origin, 4),
            "ela_tampering": round(ela_tampering, 4),
            "pct_high_diff": round(pct_high, 2),
            "max_diff": round(max_diff, 2),
            "from_precomputed": from_precomputed,
        },
    )
