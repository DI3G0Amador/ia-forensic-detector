"""
fft_prnu_tool.py — Ferramenta de análise de ruído, frequência e padrão Bayer.

Combina 3 análises físicas: PRNU (Wavelet), CFA (Bayer) e FFT.
Reusa funções do forense.py.

Suporta padrão Bypass: se precomputed for fornecido, pula o cálculo.
"""

import numpy as np
import numpy.fft as fft_lib
import pywt
from PIL import Image
from scipy.ndimage import gaussian_filter

from app.schemas.agent_reports import AgentReport


def run_noise_fft_analysis(
    img: Image.Image = None, precomputed: dict = None
) -> AgentReport:
    """
    Executa análise de ruído de sensor (PRNU), padrão Bayer (CFA)
    e frequências (FFT) na imagem.

    Se 'precomputed' for fornecido com 'prnu_var', retorna apenas a interpretação
    formatada sem recalcular (padrão Bypass para performance).
    """
    # ===== Bypass: Usar dados pré-computados =====
    if precomputed and "prnu_var" in precomputed:
        prnu_var = precomputed["prnu_var"]
        cfa_grad = precomputed.get("cfa_grad", 0.0)

        # Dual-Context FFT (SPRINT 12)
        fft_origin = precomputed.get("fft_origin", precomputed.get("fft_score", 0.0))
        fft_tampering = precomputed.get("fft_tampering", 0.0)
        fft_lines = precomputed.get("fft_lines_count", 0)

        # ===== Interpretação composta =====
        prnu_is_real = prnu_var > 4.5
        prnu_is_ia = prnu_var < 2.0
        cfa_is_real = cfa_grad > 4.0

        ia_signals = 0
        real_signals = 0

        if prnu_is_ia:
            ia_signals += 2
        elif prnu_is_real:
            real_signals += 2

        if not cfa_is_real:
            ia_signals += 1
        else:
            real_signals += 1

        details = []
        if prnu_is_ia:
            details.append(
                f"o ruído do sensor é muito baixo (PRNU={prnu_var:.1f}), típico de IA"
            )
        elif prnu_is_real:
            details.append(
                f"o ruído do sensor é natural (PRNU={prnu_var:.1f}), típico de câmera real"
            )
        else:
            details.append(
                f"o ruído do sensor está em zona intermediária (PRNU={prnu_var:.1f})"
            )

        if cfa_is_real:
            details.append(
                f"o padrão Bayer mostra gradientes irregulares (CFA={cfa_grad:.1f}), consistente com câmera"
            )
        else:
            details.append(
                f"o padrão Bayer tem gradientes suaves (CFA={cfa_grad:.1f}), possível IA"
            )

        if fft_origin > 0.60 or fft_lines > 5:
            ia_signals += 1
            details.append(
                f"detectadas {fft_lines} linhas de interferência espectral sugerindo grades de IA (fft_origin={fft_origin:.2f})"
            )

        if fft_tampering > 0.60:
            details.append(
                f"anomalias de energia espectral sugerindo cortes ou redimensionamento brusco (fft_edit={fft_tampering:.2f})"
            )

        total_signals = ia_signals + real_signals
        if total_signals > 0:
            score = ia_signals / total_signals
        else:
            score = 0.5

        confidence = min(95, 50 + abs(ia_signals - real_signals) * 15)

        if score > 0.55:
            lead = "A análise física da imagem apresenta indícios de geração por IA"
        elif score < 0.35:
            lead = "A análise física da imagem é consistente com uma fotografia real"
        else:
            lead = "A análise física da imagem é inconclusiva"

        explanation = f"{lead}: {'; '.join(details)}."

        return AgentReport(
            agent_name="Noise/FFT Specialist",
            score=round(min(1.0, max(0.0, score)), 4),
            confidence=confidence,
            explanation=explanation,
            raw_metrics={
                "prnu_var": round(prnu_var, 4),
                "cfa_grad": round(cfa_grad, 2),
                "fft_score": round(fft_origin, 4),
                "fft_origin": round(fft_origin, 4),
                "fft_tampering": round(fft_tampering, 4),
                "fft_lines_count": fft_lines,
                "from_precomputed": True,
            },
        )

    # ===== Caminho Lento: Calcular do zero =====
    try:
        if img is None:
            return AgentReport(
                agent_name="Noise/FFT Specialist",
                score=0.5,
                confidence=0,
                explanation="Imagem não fornecida e dados pré-computados ausentes.",
                raw_metrics={"error": "no image or precomputed data"},
            )

        img_rgb = img.convert("RGB")
        img_array = np.array(img_rgb)
        gray = np.mean(img_array, axis=2)

        # ===== PRNU (Wavelet) =====
        try:
            coeffs = pywt.dwt2(gray, "db4")
            cA, (cH, cV, cD) = coeffs
            cA_zero = np.zeros_like(cA)
            noise_residual = pywt.idwt2((cA_zero, (cH, cV, cD)), "db4")
            prnu_var = float(np.var(noise_residual))
        except Exception:
            smoothed = gaussian_filter(gray, sigma=4)
            prnu_var = float(np.var(gray - smoothed))

        # ===== CFA (Bayer) =====
        diff_h = np.abs(gray[:, :-1] - gray[:, 1:])
        diff_v = np.abs(gray[:-1, :] - gray[1:, :])
        cfa_grad = float((np.mean(diff_h) + np.mean(diff_v)) / 2.0)

        # ===== FFT =====
        f = fft_lib.fft2(gray.astype(float))
        fshift = fft_lib.fftshift(f)
        magnitude = 20 * np.log(np.abs(fshift) + 1e-10)

        h, w = magnitude.shape
        s_h, s_w = min(50, h // 2), min(50, w // 2)
        center = magnitude[h // 2 - s_h : h // 2 + s_h, w // 2 - s_w : w // 2 + s_w]
        border = magnitude.mean()
        fft_score = max(0.0, min(1.0, (np.mean(center) - border) / 100.0))

        # ===== Interpretação composta =====
        prnu_is_real = prnu_var > 4.5
        prnu_is_ia = prnu_var < 2.0
        cfa_is_real = cfa_grad > 4.0

        ia_signals = 0
        real_signals = 0

        if prnu_is_ia:
            ia_signals += 2
        elif prnu_is_real:
            real_signals += 2

        if not cfa_is_real:
            ia_signals += 1
        else:
            real_signals += 1

        if fft_score > 0.5:
            ia_signals += 1

        total_signals = ia_signals + real_signals
        if total_signals > 0:
            score = ia_signals / total_signals
        else:
            score = 0.5

        confidence = min(95, 50 + abs(ia_signals - real_signals) * 15)

        details = []
        if prnu_is_ia:
            details.append(
                f"o ruído do sensor é muito baixo (PRNU={prnu_var:.1f}), típico de IA"
            )
        elif prnu_is_real:
            details.append(
                f"o ruído do sensor é natural (PRNU={prnu_var:.1f}), típico de câmera real"
            )
        else:
            details.append(
                f"o ruído do sensor está em zona intermediária (PRNU={prnu_var:.1f})"
            )

        if cfa_is_real:
            details.append(
                f"o padrão Bayer mostra gradientes irregulares (CFA={cfa_grad:.1f}), consistente com câmera"
            )
        else:
            details.append(
                f"o padrão Bayer tem gradientes suaves (CFA={cfa_grad:.1f}), possível IA"
            )

        if score > 0.55:
            lead = "A análise física da imagem apresenta indícios de geração por IA"
        elif score < 0.35:
            lead = "A análise física da imagem é consistente com uma fotografia real"
        else:
            lead = "A análise física da imagem é inconclusiva"

        explanation = f"{lead}: {'; '.join(details)}."

        return AgentReport(
            agent_name="Noise/FFT Specialist",
            score=round(min(1.0, max(0.0, score)), 4),
            confidence=confidence,
            explanation=explanation,
            raw_metrics={
                "prnu_var": round(prnu_var, 4),
                "cfa_grad": round(cfa_grad, 2),
                "fft_score": round(fft_score, 4),
            },
        )

    except Exception as e:
        return AgentReport(
            agent_name="Noise/FFT Specialist",
            score=0.5,
            confidence=0,
            explanation=f"Erro na análise de ruído/frequência: {e}",
            raw_metrics={"error": str(e)},
        )
