"""
laplace_tool.py — Ferramenta de detecção de Artefatos de Borda via Laplaciano.

O Laplaciano mede a segunda derivada (bordas) de uma imagem.
IAs e filtros pesados de Photoshop tendem a criar:
- Bordas excessivamente nítidas (over-sharpening)
- Fundos excessivamente lisos (falta de ruído de alta frequência)

Suporta padrão Bypass: se precomputed for fornecido, pula o cálculo.
"""

import cv2
import numpy as np
from PIL import Image

from app.schemas.agent_reports import AgentReport


def run_laplace_analysis(
    img: Image.Image = None, precomputed: dict = None
) -> AgentReport:
    """
    Analisa a variância do Laplaciano para detectar artefatos de borda.

    Se 'precomputed' for fornecido com 'laplace_var', retorna apenas a interpretação
    formatada sem recalcular (padrão Bypass para performance).

    Args:
        img: Imagem PIL (não usada se precomputed fornecido)
        precomputed: Dados pré-computados do forense.py

    Returns:
        AgentReport com score de anomalia de bordas
    """
    # ===== Bypass: Usar dados pré-computados =====
    if precomputed and "laplace_var" in precomputed:
        laplace_var = precomputed["laplace_var"]
        laplace_anomaly_score = precomputed.get("laplace_anomaly_score", 0.0)

        # Interpretação baseada na variância do Laplaciano
        # Fotos reais têm variância moderada
        # IA tem variância muito baixa (fundo liso) ou muito alta (over-sharpening)

        if laplace_anomaly_score > 0.70:
            score = 0.85
            confidence = 75
            explanation = (
                f"Variância do Laplaciano anormal ({laplace_var:.2f}). "
                f"A imagem apresenta padrão de bordas artificiais consistente com "
                f"over-sharpening ou geração por IA. O algoritmo detectou fundo excessivamente "
                f"liso misturado com bordas muito nítidas."
            )
        elif laplace_anomaly_score > 0.40:
            score = 0.55
            confidence = 50
            explanation = (
                f"Variância do Laplaciano moderadamente anormal ({laplace_var:.2f}). "
                f"Alguns artefatos de borda detectados, mas inconclusivos. "
                f"Pode indicar pós-processamento leve ou filtro de sharpness."
            )
        else:
            score = 0.15
            confidence = 70
            explanation = (
                f"Variância do Laplaciano natural ({laplace_var:.2f}). "
                f"Padrão de bordas consistente com fotografia real ou pós-processamento orgânico. "
                f"Sem sinais de over-sharpening ou geração sintética."
            )

        return AgentReport(
            agent_name="Laplace Edge Specialist",
            score=round(score, 4),
            confidence=confidence,
            explanation=explanation,
            raw_metrics={
                "laplace_var": round(laplace_var, 4),
                "laplace_anomaly_score": round(laplace_anomaly_score, 4),
                "from_precomputed": True,
            },
        )

    # ===== Caminho Lento: Calcular do zero =====
    try:
        if img is None:
            return AgentReport(
                agent_name="Laplace Edge Specialist",
                score=0.5,
                confidence=0,
                explanation="Imagem não fornecida e dados pré-computados ausentes.",
                raw_metrics={"error": "no image or precomputed data"},
            )

        # Converte para escala de cinza
        gray = np.array(img.convert("L"))

        # Calcula o Laplaciano (segunda derivada - bordas)
        laplacian = cv2.Laplacian(gray, cv2.CV_64F)
        laplace_var = float(laplacian.var())

        # Transforma variância em score de anomalia (0 a 1)
        # Fotos típicas têm laplace_var entre 100 e 1000
        # IA com fundo liso tem < 50
        # Over-sharpening tem > 2000
        if laplace_var < 50:
            laplace_anomaly_score = 0.9  # Fundo muito liso = possível IA
        elif laplace_var < 100:
            laplace_anomaly_score = 0.6  # Levemente abaixo do normal
        elif laplace_var > 2000:
            laplace_anomaly_score = 0.8  # Over-sharpening =可疑
        elif laplace_var > 1000:
            laplace_anomaly_score = 0.4  # Levemente acima do normal
        else:
            laplace_anomaly_score = 0.1  # Normal

        # Interpretação
        if laplace_anomaly_score > 0.70:
            score = 0.85
            confidence = 75
            explanation = (
                f"Variância do Laplaciano anormal ({laplace_var:.2f}). "
                f"A imagem apresenta padrão de bordas artificiais consistente com "
                f"over-sharpening ou geração por IA."
            )
        elif laplace_anomaly_score > 0.40:
            score = 0.55
            confidence = 50
            explanation = (
                f"Variância do Laplaciano moderadamente anormal ({laplace_var:.2f}). "
                f"Alguns artefatos de borda detectados, mas inconclusivos."
            )
        else:
            score = 0.15
            confidence = 70
            explanation = (
                f"Variância do Laplaciano natural ({laplace_var:.2f}). "
                f"Padrão de bordas consistente com fotografia real."
            )

        return AgentReport(
            agent_name="Laplace Edge Specialist",
            score=round(score, 4),
            confidence=confidence,
            explanation=explanation,
            raw_metrics={
                "laplace_var": round(laplace_var, 4),
                "laplace_anomaly_score": round(laplace_anomaly_score, 4),
            },
        )

    except Exception as e:
        return AgentReport(
            agent_name="Laplace Edge Specialist",
            score=0.5,
            confidence=0,
            explanation=f"Erro na análise de Laplaciano: {e}",
            raw_metrics={"error": str(e)},
        )


def analyze_laplace_variance(gray_img: np.ndarray) -> dict:
    """
    Função de análise direta do Laplaciano para o forense.py.

    Args:
        gray_img: Array numpy em escala de cinza

    Returns:
        Dict com 'laplace_var' e 'laplace_anomaly_score'
    """
    try:
        laplacian = cv2.Laplacian(gray_img.astype(np.uint8), cv2.CV_64F)
        laplace_var = float(laplacian.var())

        # Score de anomalia
        if laplace_var < 50:
            laplace_anomaly_score = 0.9
        elif laplace_var < 100:
            laplace_anomaly_score = 0.6
        elif laplace_var > 2000:
            laplace_anomaly_score = 0.8
        elif laplace_var > 1000:
            laplace_anomaly_score = 0.4
        else:
            laplace_anomaly_score = 0.1

        return {
            "laplace_var": round(laplace_var, 4),
            "laplace_anomaly_score": round(laplace_anomaly_score, 4),
        }
    except Exception:
        return {"laplace_var": 0.0, "laplace_anomaly_score": 0.0}
