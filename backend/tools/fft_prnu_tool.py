"""
fft_prnu_tool.py — Ferramenta de análise de ruído, frequência e padrão Bayer.

Combina 3 análises físicas: PRNU (Wavelet), CFA (Bayer) e FFT.
Reusa funções do forense.py.
"""
import numpy as np
import numpy.fft as fft_lib
import pywt
from PIL import Image
from scipy.ndimage import gaussian_filter

from app.schemas.agent_reports import AgentReport


def run_noise_fft_analysis(img: Image.Image) -> AgentReport:
    """
    Executa análise de ruído de sensor (PRNU), padrão Bayer (CFA) 
    e frequências (FFT) na imagem.
    """
    try:
        img_rgb = img.convert('RGB')
        img_array = np.array(img_rgb)
        gray = np.mean(img_array, axis=2)
        
        # ===== PRNU (Wavelet) =====
        try:
            coeffs = pywt.dwt2(gray, 'db4')
            cA, (cH, cV, cD) = coeffs
            cA_zero = np.zeros_like(cA)
            noise_residual = pywt.idwt2((cA_zero, (cH, cV, cD)), 'db4')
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
        center = magnitude[h//2-s_h:h//2+s_h, w//2-s_w:w//2+s_w]
        border = magnitude.mean()
        fft_score = max(0.0, min(1.0, (np.mean(center) - border) / 100.0))
        
        # ===== Interpretação composta =====
        # PRNU: câmeras reais > 10, IA < 2
        prnu_is_real = prnu_var > 10.0
        prnu_is_ia = prnu_var < 2.0
        
        # CFA: câmeras reais têm gradientes irregulares (> 4)
        cfa_is_real = cfa_grad > 4.0
        
        # Combina as 3 métricas
        ia_signals = 0
        real_signals = 0
        
        if prnu_is_ia:
            ia_signals += 2  # PRNU baixo é forte indício de IA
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
        
        # Explicação
        details = []
        if prnu_is_ia:
            details.append(f"o ruído do sensor é muito baixo (PRNU={prnu_var:.1f}), típico de IA")
        elif prnu_is_real:
            details.append(f"o ruído do sensor é natural (PRNU={prnu_var:.1f}), típico de câmera real")
        else:
            details.append(f"o ruído do sensor está em zona intermediária (PRNU={prnu_var:.1f})")
            
        if cfa_is_real:
            details.append(f"o padrão Bayer mostra gradientes irregulares (CFA={cfa_grad:.1f}), consistente com câmera")
        else:
            details.append(f"o padrão Bayer tem gradientes suaves (CFA={cfa_grad:.1f}), possível IA")
        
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
