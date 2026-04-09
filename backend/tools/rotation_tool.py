"""
rotation_tool.py — Ferramenta de detecção de Estresse de Rotação/Redimensionamento.

Quando uma pessoa usa "Livre Transformação" no Photoshop para girar ou esticar,
o software precisa inventar pixels novos usando interpolação bicúbica.
Isso deixa um "grid" matemático invisível que se repete a cada N pixels.

O algoritmo detecta picos periódicos na frequência que indicam interpolação artificial.

Suporta padrão Bypass: se precomputed for fornecido, pula o cálculo.
"""

import numpy as np
import cv2
from PIL import Image

from app.schemas.agent_reports import AgentReport


def run_rotation_analysis(
    img: Image.Image = None, precomputed: dict = None
) -> AgentReport:
    """
    Analisa o padrão de interpolação para detectar rotação/redimensionamento.

    Se 'precomputed' for fornecido com 'rotation_stress_score', retorna apenas
    a interpretação formatada sem recalcular (padrão Bypass).

    Args:
        img: Imagem PIL (não usada se precomputed fornecido)
        precomputed: Dados pré-computados do forense.py

    Returns:
        AgentReport com score de estresse de interpolação
    """
    # ===== Bypass: Usar dados pré-computados =====
    if precomputed and "rotation_stress_score" in precomputed:
        rotation_score = precomputed["rotation_stress_score"]

        # Interpretação
        if rotation_score > 0.60:
            score = 0.90
            confidence = 80
            explanation = (
                f"Estress de interpolação alto ({rotation_score:.2f}). "
                f"Detectados padrões periódicos consistentes com interpolação bicúbica "
                f"ou rotação/redimensionamento de objetos internos. "
                f"Alta probabilidade de edição em camadas (Photoshop)."
            )
        elif rotation_score > 0.35:
            score = 0.55
            confidence = 50
            explanation = (
                f"Estress de interpolação moderado ({rotation_score:.2f}). "
                f"Possíveis artefatos de reamostragem detectados. "
                f"Pode ser devido a redimensionamento total da imagem ou edição局部."
            )
        else:
            score = 0.10
            confidence = 75
            explanation = (
                f"Estress de interpolação baixo ({rotation_score:.2f}). "
                f"Sem padrões periódicos significativos. "
                f"A imagem aparenta ser nativa/sem transformações significativas."
            )

        return AgentReport(
            agent_name="Rotation/Resampling Specialist",
            score=round(score, 4),
            confidence=confidence,
            explanation=explanation,
            raw_metrics={
                "rotation_stress_score": round(rotation_score, 4),
                "from_precomputed": True,
            },
        )

    # ===== Caminho Lento: Calcular do zero =====
    try:
        if img is None:
            return AgentReport(
                agent_name="Rotation/Resampling Specialist",
                score=0.5,
                confidence=0,
                explanation="Imagem não fornecida e dados pré-computados ausentes.",
                raw_metrics={"error": "no image or precomputed data"},
            )

        # Converte para escala de cinza
        gray = np.array(img.convert("L"))

        # Executa a análise de estresse de rotação
        result = analyze_rotation_stress(gray)
        rotation_score = result["rotation_stress_score"]

        # Interpretação
        if rotation_score > 0.60:
            score = 0.90
            confidence = 80
            explanation = (
                f"Estress de interpolação alto ({rotation_score:.2f}). "
                f"Detectados padrões periódicos consistentes com interpolação bicúbica."
            )
        elif rotation_score > 0.35:
            score = 0.55
            confidence = 50
            explanation = (
                f"Estress de interpolação moderado ({rotation_score:.2f}). "
                f"Possíveis artefatos de reamostragem detectados."
            )
        else:
            score = 0.10
            confidence = 75
            explanation = (
                f"Estress de interpolação baixo ({rotation_score:.2f}). "
                f"Sem padrões periódicos significativos."
            )

        return AgentReport(
            agent_name="Rotation/Resampling Specialist",
            score=round(score, 4),
            confidence=confidence,
            explanation=explanation,
            raw_metrics={
                "rotation_stress_score": round(rotation_score, 4),
            },
        )

    except Exception as e:
        return AgentReport(
            agent_name="Rotation/Resampling Specialist",
            score=0.5,
            confidence=0,
            explanation=f"Erro na análise de estresse de rotação: {e}",
            raw_metrics={"error": str(e)},
        )


def analyze_rotation_stress(gray_img: np.ndarray) -> dict:
    """
    Analisa padrões de interpolação para detectar rotação/redimensionamento.

    Implementa uma versão simplificada do algoritmo de Popescu-Farid:
    - Aplica filtro passa-alta para remover estrutura
    - Busca picos periódicos na frequência (FFT)
    - Picos regulares = interpolação artificial

    Args:
        gray_img: Array numpy em escala de cinza

    Returns:
        Dict com 'rotation_stress_score' (0.0 a 1.0)
    """
    try:
        h, w = gray_img.shape

        # Redimensiona se muito grande (otimização)
        max_dim = 1024
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            gray_img = cv2.resize(
                gray_img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA
            )
            h, w = gray_img.shape

        # 1. Filtro passa-alta (elimina estrutura da imagem, sobra ruído de interpolação)
        kernel = np.array([[-1, -1, -1], [-1, 8, -1], [-1, -1, -1]]) / 8.0
        high_pass = cv2.filter2D(gray_img.astype(float), -1, kernel)

        # 2. FFT 2D
        f = np.fft.fft2(high_pass)
        fshift = np.fft.fftshift(f)
        magnitude = np.abs(fshift)

        # 3. Análise de periodicidade no domínio da frequência
        # Procura picos em anéis concêntricos (indicativo de grid de interpolação)
        center_y, center_x = h // 2, w // 2

        # Análise radial: soma a energia em cada distância do centro
        max_radius = min(h, w) // 4
        radial_profile = []

        for r in range(1, max_radius):
            y_min = max(0, center_y - r)
            y_max = min(h, center_y + r)
            x_min = max(0, center_x - r)
            x_max = min(w, center_x + r)

            # Calcula energia média no anel de raio r
            mask = np.zeros((h, w), dtype=bool)
            cv2.circle(mask, (center_x, center_y), r, 1, -1)
            cv2.circle(mask, (center_x, center_y), r - 1, 0, -1)

            if np.sum(mask) > 0:
                energy = np.mean(magnitude[mask])
                radial_profile.append(energy)
            else:
                radial_profile.append(0)

        # 4. Detecta periodicidade (picos regulares no perfil radial)
        if len(radial_profile) > 10:
            radial_arr = np.array(radial_profile)

            # Normaliza
            radial_arr = radial_arr / (np.max(radial_arr) + 1e-10)

            # Detecta se há picos periódicos (grid de interpolação)
            # Compara variância local com variância global
            window = 5
            local_var = np.array(
                [
                    np.var(radial_arr[max(0, i - window) : i])
                    for i in range(len(radial_arr))
                ]
            )
            global_var = np.var(radial_arr)

            # Se há padrões repetitivos, a variância local será maior que a global
            periodic_ratio = np.mean(local_var) / (global_var + 1e-10)

            # Transforma em score (0 a 1)
            # periodic_ratio > 2 indica forte periodicidade (interpolação)
            rotation_stress_score = min(1.0, max(0.0, (periodic_ratio - 1.0) / 2.0))

        else:
            rotation_stress_score = 0.0

        return {"rotation_stress_score": round(rotation_stress_score, 4)}

    except Exception:
        return {"rotation_stress_score": 0.0}
