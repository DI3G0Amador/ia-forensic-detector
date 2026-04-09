"""
cmfd_tool.py — Ferramenta de Detecção de Copy-Move Forgery (Clonagem de Pixels)

Utiliza o algoritmo SIFT (Scale-Invariant Feature Transform) do OpenCV para
encontrar anomalias de geometria clonada dentro da mesma imagem.

Suporta padrão Bypass: se precomputed for fornecido, pula o cálculo.
"""

import cv2
import numpy as np
from PIL import Image

from app.schemas.agent_reports import AgentReport


def analyze_cloning_cmfd(
    img: Image.Image = None, precomputed: dict = None
) -> AgentReport:
    """
    Analisa a imagem em busca de clonagem de pixels (Copy-Move Forgery).
    Retorna métricas de anomalia baseadas em Similaridade Espacial.

    Se 'precomputed' for fornecido com 'cmfd_features', retorna apenas a interpretação
    formatada sem recalcular (padrão Bypass para performance).
    """
    # ===== Bypass: Usar dados pré-computados =====
    if precomputed and "cmfd_features" in precomputed:
        cloned_features = precomputed["cmfd_features"]

        if cloned_features > 30:
            score = 0.99
            confidence = 95
            details = f"Atenção CRÍTICA: Detectados {cloned_features} blocos geométricos idênticos. A probabilidade de fraude por Copy-Move beira 100%!"
        elif cloned_features > 18:
            score = 0.85
            confidence = 80
            details = f"Atenção: Detectados {cloned_features} pares de similaridade espacial anômala. Fortes indícios de carimbo de clonagem."
        elif cloned_features > 12:
            score = 0.65
            confidence = 40
            details = f"Alerta leve: Alguns pequenos pontos suspeitos ({cloned_features}). Pode ser textura natural repetitiva (tijolos) ou pequena edição."
        else:
            score = 0.10
            confidence = 85
            details = (
                "Sem evidências concretas de Copy-Move Forgery (clonagem interna)."
            )

        return AgentReport(
            agent_name="Cloning Specialist",
            score=round(score, 4),
            confidence=confidence,
            explanation=details,
            raw_metrics={
                "cloned_features": cloned_features,
                "from_precomputed": True,
            },
        )

    # ===== Caminho Lento: Calcular do zero =====
    try:
        if img is None:
            return AgentReport(
                agent_name="Cloning Specialist",
                score=0.5,
                confidence=0,
                explanation="Imagem não fornecida e dados pré-computados ausentes.",
                raw_metrics={"error": "no image or precomputed data"},
            )

        # Converter PIL para OpenCV format (BGR) e depois Gray
        img_rgb = img.convert("RGB")
        img_cv = np.array(img_rgb)
        img_gray = cv2.cvtColor(img_cv, cv2.COLOR_RGB2GRAY)

        # Redimensionamento dinâmico para evitar lentidão
        h, w = img_gray.shape
        max_dim = 1500
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            new_w, new_h = int(w * scale), int(h * scale)
            img_gray = cv2.resize(
                img_gray, (new_w, new_h), interpolation=cv2.INTER_AREA
            )

        # 1. Extração de Features com SIFT
        sift = cv2.SIFT_create(nfeatures=1500)
        keypoints, descriptors = sift.detectAndCompute(img_gray, None)

        # Se a imagem for uma tela preta/branca lisa ou não tiver texturas
        if descriptors is None or len(keypoints) < 50:
            return AgentReport(
                agent_name="Cloning Specialist",
                score=0.5,
                confidence=0,
                explanation="Imagem sem texturas suficientes para extrair pontos de ancoragem geométricos (SIFT invalido).",
                raw_metrics={"clusters_found": 0, "sift_points": 0},
            )

        # 2. Matching de Similaridade
        bf = cv2.BFMatcher(cv2.NORM_L2, crossCheck=False)
        matches = bf.knnMatch(descriptors, descriptors, k=3)

        good_matches = []
        min_spatial_distance = 100.0

        for m_bunch in matches:
            if len(m_bunch) < 3:
                continue

            m1, m2, m3 = m_bunch[0], m_bunch[1], m_bunch[2]

            if m1.distance > 0.01:
                continue

            if m2.distance < 0.55 * m3.distance:
                pt1 = keypoints[m1.queryIdx].pt
                pt2 = keypoints[m2.trainIdx].pt

                spatial_dist = np.sqrt((pt1[0] - pt2[0]) ** 2 + (pt1[1] - pt2[1]) ** 2)

                if spatial_dist > min_spatial_distance:
                    good_matches.append(m2)

        # 3. Contabilização da Gravidade (Bidirecional)
        cloned_features = len(good_matches) // 2

        score = 0.5
        confidence = 0
        details = ""

        # Limiares endurecidos para não punir fotos reais
        if cloned_features > 30:
            score = 0.99
            confidence = 95
            details = f"Atenção CRÍTICA: Detectados {cloned_features} blocos geométricos idênticos. A probabilidade de fraude por Copy-Move beira 100%!"
        elif cloned_features > 18:
            score = 0.85
            confidence = 80
            details = f"Atenção: Detectados {cloned_features} pares de similaridade espacial anômala. Fortes indícios de carimbo de clonagem."
        elif cloned_features > 12:
            score = 0.65
            confidence = 40
            details = f"Alerta leve: Alguns pequenos pontos suspeitos ({cloned_features}). Pode ser textura natural repetitiva (tijolos) ou pequena edição."
        else:
            score = 0.10
            confidence = 85
            details = (
                "Sem evidências concretas de Copy-Move Forgery (clonagem interna)."
            )

        return AgentReport(
            agent_name="Cloning Specialist",
            score=round(score, 4),
            confidence=confidence,
            explanation=details,
            raw_metrics={
                "cloned_features": cloned_features,
                "sift_keypoints": len(keypoints),
            },
        )

    except Exception as e:
        return AgentReport(
            agent_name="Cloning Specialist",
            score=0.5,
            confidence=0,
            explanation=f"Erro analítico (SIFT): {str(e)}",
            raw_metrics={"error": str(e)},
        )
