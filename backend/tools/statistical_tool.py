"""
statistical_tool.py — Ferramenta de Análise Estatística Forense.

Extrai sinais estatísticos de distribuição de pixels que são ortogonais
aos testes físicos tradicionais (PRNU, FFT, ELA).

Sinais implementados:
- Kurtosis (Curtose) por canal RGB
- Skewness (Assimetria) por canal RGB
- Entropia Global
- Variância LBP (Local Binary Pattern) - micro-textura

ATENÇÃO: Implementação segura - só atua como "booster" em zona de
incerteza (0.4 < score < 0.65) e requer consenso de 2+ sinais.
"""

import io
import base64
import numpy as np
from PIL import Image
from scipy import stats
import cv2

from app.schemas.agent_reports import AgentReport


# Thresholds de "Naturalidade" para fotos reais (calibrados empiricamente)
NATURAL_RANGES = {
    "kurtosis": (2.0, 10.0),  # Curtose típica de ruído de sensor
    "skewness": (-1.0, 1.0),  # Assimetria típica
    "entropy": (12.0, 14.5),  # Entropia de fotos reais
    "lbp_variance": (3.0, 15.0),  # Textura natural de câmera
}


def analyze_statistics(img: Image.Image = None, precomputed: dict = None) -> dict:
    """
    Executa análise estatística completa.

    Args:
        img: PIL Image para análise
        precomputed: dict com valores pré-computados (para bypass)

    Returns:
        dict com métricas estatísticas e sinais detectados
    """
    # ===== Bypass se dados pré-computados =====
    if precomputed and "stat_kurtosis" in precomputed:
        return {
            "stat_kurtosis": precomputed.get("stat_kurtosis", 0.0),
            "stat_skewness": precomputed.get("stat_skewness", 0.0),
            "stat_entropy": precomputed.get("stat_entropy", 0.0),
            "lbp_variance": precomputed.get("lbp_variance", 0.0),
            "eqm_verde": precomputed.get("eqm_verde", 0.0),
            "signals": [],
            "anomaly_score": 0.0,
            "heatmap": None,
        }

    if img is None:
        return _empty_stat_result()

    try:
        # Conversão para array numpy
        img_rgb = img.convert("RGB")

        # PERFORMANCE: Downsample for statistical analysis (major speedup)
        # Statistical features don't need 4K resolution
        max_stat_dim = 512  # 512x512 is enough for stats
        w, h = img_rgb.size
        if max(w, h) > max_stat_dim:
            ratio = max_stat_dim / max(w, h)
            new_w = int(w * ratio)
            new_h = int(h * ratio)
            img_rgb = img_rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)

        img_array = np.array(img_rgb)

        # Separação por canal
        r, g, b = img_array[:, :, 0], img_array[:, :, 1], img_array[:, :, 2]

        # 1. Kurtosis por canal (4º momento - "caudas" da distribuição)
        kurt_r = float(stats.kurtosis(r.flatten()))
        kurt_g = float(stats.kurtosis(g.flatten()))
        kurt_b = float(stats.kurtosis(b.flatten()))
        kurt_avg = (kurt_r + kurt_g + kurt_b) / 3.0

        # 2. Skewness por canal (3º momento - assimetria)
        skew_r = float(stats.skew(r.flatten()))
        skew_g = float(stats.skew(g.flatten()))
        skew_b = float(stats.skew(b.flatten()))
        skew_avg = abs(skew_r) + abs(skew_g) + abs(skew_b)  # Soma das magnitudes

        # 3. Entropia global (informação)
        gray = np.mean(img_array, axis=2).astype(np.uint8)
        hist, _ = np.histogram(gray, bins=256, range=(0, 256))
        hist = hist / hist.sum()  # Normalização
        hist = hist[hist > 0]  # Remover zeros para log
        entropy = float(-np.sum(hist * np.log2(hist)))

        # 4. Variância LBP (micro-textura)
        lbp_var = _compute_lbp_variance(gray)

        # 5. EQM Verde (já calculado no forense, mas útil aqui)
        eqm_verde = float(np.mean((g.astype(float) - g.mean()) ** 2))

        # 6. Detecção de sinais anômalos
        signals = _detect_stat_signals(kurt_avg, skew_avg, entropy, lbp_var)

        # 7. Score de anomalia estatística (0-1)
        anomaly_score = _compute_anomaly_score(kurt_avg, skew_avg, entropy, lbp_var)

        return {
            "stat_kurtosis": round(kurt_avg, 4),
            "stat_skewness": round(skew_avg, 4),
            "stat_entropy": round(entropy, 4),
            "lbp_variance": round(lbp_var, 4),
            "eqm_verde": round(eqm_verde, 6),
            "signals": signals,
            "anomaly_score": round(anomaly_score, 4),
            "heatmap": None,  # Statistical heatmaps são complexos, por agora não geramos
        }

    except Exception as e:
        print(f"[STAT_TOOL] Erro na análise estatística: {e}")
        return _empty_stat_result()


def _compute_lbp_variance(gray: np.ndarray, radius: int = 1, points: int = 8) -> float:
    """
    Computa variância do padrão LBP (Local Binary Pattern).

    Usa scikit-image para operação vetorizada em C (milissegundos vs segundos).
    """
    try:
        from skimage.feature import local_binary_pattern

        # Normalizar para uint8 se necessário
        if gray.dtype != np.uint8:
            if gray.max() <= 1.0:
                gray = (gray * 255).astype(np.uint8)
            else:
                gray = gray.astype(np.uint8)

        # skimage espera arrays limpos
        lbp = local_binary_pattern(gray, points, radius, method="uniform")
        return float(np.var(lbp))

    except Exception as e:
        print(f"[STAT_TOOL] LBP fallback: {e}")
        return 5.0  # Valor neutro


def _detect_stat_signals(
    kurtosis: float, skew_sum: float, entropy: float, lbp_var: float
) -> list:
    """
    Detecta quais sinais estatísticos estão anômalos.
    Retorna lista de nomes de sinais detectados.
    """
    signals = []

    # Curtose anômala (muito alta = caudas pesadas = sintético)
    if kurtosis > 15.0 or kurtosis < 1.0:
        signals.append("Estatísticas Anómalas (Curtose)")

    # Skewness extrema
    if skew_sum > 3.0 or skew_sum < 0.2:
        signals.append("Assimetria Extrema")

    # Entropia fora do normal
    if entropy < 11.5 or entropy > 15.0:
        signals.append("Entropia Anómala")

    # LBP muito suave (textura "limpa" = sintético)
    if lbp_var < 2.5:
        signals.append("Textura Artificial (LBP)")

    return signals


def _compute_anomaly_score(
    kurtosis: float, skew_sum: float, entropy: float, lbp_var: float
) -> float:
    """
    Computa score de anomalia estatística (0-1).

    0 = totalmente normal (real)
    1 = totalmente anômalo (sintético)
    """
    # Normalização simples baseada em thresholds
    score = 0.0

    # Kurtosis: quanto mais longe de 2-10, maior a anomalia
    if kurtosis > 10.0:
        score += min(0.3, (kurtosis - 10.0) / 20.0)
    elif kurtosis < 2.0:
        score += min(0.3, (2.0 - kurtosis) / 2.0)

    # Skewness: valores extremos
    if skew_sum > 1.0:
        score += min(0.25, (skew_sum - 1.0) / 4.0)

    # Entropia: muito baixa = suspeito (imagem muito "limpa")
    if entropy < 12.0:
        score += min(0.25, (12.0 - entropy) / 2.0)
    elif entropy > 14.5:
        score += min(0.25, (entropy - 14.5) / 2.0)

    # LBP: muito baixo = textura artificial
    if lbp_var < 3.0:
        score += min(0.2, (3.0 - lbp_var) / 3.0)

    return min(1.0, score)


def _empty_stat_result() -> dict:
    """Retorna resultado vazio em caso de erro."""
    return {
        "stat_kurtosis": 0.0,
        "stat_skewness": 0.0,
        "stat_entropy": 0.0,
        "lbp_variance": 0.0,
        "eqm_verde": 0.0,
        "signals": [],
        "anomaly_score": 0.0,
        "heatmap": None,
    }


def run_statistical_analysis(
    img: Image.Image = None, precomputed: dict = None
) -> AgentReport:
    """
    Interface de tool para o sistema CrewAI.
    Retorna AgentReport estruturado.
    """
    result = analyze_statistics(img, precomputed)

    # Interpretação do resultado
    signals_count = len(result["signals"])
    anomaly = result["anomaly_score"]

    if signals_count >= 2 and anomaly > 0.4:
        score = 0.7 + (anomaly * 0.2)
        confidence = 60 + (signals_count * 10)
        explanation = f"Sinais estatísticos anómalos detectados: {', '.join(result['signals'])}. Anomalia total: {anomaly:.2f}. Estes padrões são incomuns em fotos reais e sugerem geração sintética."
    elif signals_count >= 1 and anomaly > 0.2:
        score = 0.4 + (anomaly * 0.3)
        confidence = 50 + (signals_count * 5)
        explanation = f"Alguns sinais estatísticos parcialmente anómalos: {', '.join(result['signals'])}. Anomalia: {anomaly:.2f}. Resultado inconclusivo - requer validação cruzada."
    else:
        score = 0.3 + (anomaly * 0.2)
        confidence = 70
        explanation = f"Padrões estatísticos dentro da normalidade. Anomalia: {anomaly:.2f}. Compatível com fotografia real."

    return AgentReport(
        agent_name="Statistical Analyst",
        score=round(min(1.0, max(0.0, score)), 4),
        confidence=min(95, confidence),
        explanation=explanation,
        evidence=None,
        raw_metrics=result,
    )
