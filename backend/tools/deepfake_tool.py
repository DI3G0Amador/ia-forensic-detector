"""
deepfake_tool.py — Ferramenta de Detecção de Deepfakes (Face Swap).

Analisa evidências de manipulação facial usando:
- Boundary Analysis (descontinuidade de borda na máscara facial)
- YCrCb Mismatch (diferença de crominância face vs pescoço)
- LBP Micro-texture comparison (consistência de ruído estatístico)

Utiliza o MediaPipe já carregado pelo biometria_tool para performance.
"""

import numpy as np
from PIL import Image
from typing import Optional
import logging
import cv2

logger = logging.getLogger(__name__)

# Import from existing tools to reuse MediaPipe
try:
    from tools.biometria_tool import _get_face_landmarker

    MEDIAPIPE_AVAILABLE = True
except ImportError:
    MEDIAPIPE_AVAILABLE = False
    logger.warning("MediaPipe not available for deepfake analysis")


def analyze_deepfake(
    img: Image.Image = None, precomputed: dict = None, face_data: dict = None
) -> dict:
    """
    Executa análise de deepfake/facial manipulation.

    Args:
        img: PIL Image para análise
        precomputed: dict com valores pré-computados (bypass mode)
        face_data: dict com dados pré-computados de detecção facial (de detect_face_landmarks)
                   Estrutura esperada: { face_detected, face_bbox, width, height, landmarks }

    Returns:
        dict com métricas de deepfake e sinais detectados
    """
    # Bypass mode
    if precomputed and "deepfake_score" in precomputed:
        return {
            "deepfake_score": precomputed.get("deepfake_score", 0.0),
            "boundary_score": precomputed.get("boundary_score", 0.0),
            "ycrcb_mismatch": precomputed.get("ycrcb_mismatch", 0.0),
            "lbp_consistency": precomputed.get("lbp_consistency", 0.0),
            "signals": precomputed.get("deepfake_signals", []),
            "face_detected": precomputed.get("face_detected", False),
        }

    if img is None:
        return _empty_deepfake_result()

    try:
        # Conversão para array numpy
        img_rgb = img.convert("RGB")
        width, height = img_rgb.size

        # Increase resolution to 1000px for better detection (matching anatomy)
        max_dim = 1000
        if max(width, height) > max_dim:
            ratio = max_dim / max(width, height)
            new_w = int(width * ratio)
            new_h = int(height * ratio)
            img_rgb = img_rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)
            width, height = new_w, new_h

        np_img = np.array(img_rgb)

        # Try to use precomputed face data (from detect_face_landmarks)
        face_detected = False
        face_bbox = None

        if face_data and face_data.get("face_detected"):
            face_detected = True
            # Scale face_bbox if image was downsampled
            scale = (
                width / face_data.get("width", width)
                if face_data.get("width", 0) > 0
                else 1.0
            )
            raw_bbox = face_data.get("face_bbox")
            if raw_bbox:
                x1, y1, x2, y2 = raw_bbox
                face_bbox = (
                    int(x1 * scale),
                    int(y1 * scale),
                    int(x2 * scale),
                    int(y2 * scale),
                )

        # Fallback: try to detect face with MediaPipe if not provided
        elif MEDIAPIPE_AVAILABLE:
            try:
                import mediapipe as mp
                from mediapipe.tasks.python import vision

                landmarker, _ = _get_face_landmarker()
                if landmarker:
                    mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np_img)
                    result = landmarker.detect(mp_img)

                    if result.face_landmarks and len(result.face_landmarks) > 0:
                        face_detected = True
                        landmarks = result.face_landmarks[0]
                        xs = [lm.x * width for lm in landmarks]
                        ys = [lm.y * height for lm in landmarks]
                        face_bbox = (
                            int(min(xs)),
                            int(min(ys)),
                            int(max(xs)),
                            int(max(ys)),
                        )
            except Exception as e:
                logger.debug(f"MediaPipe face detection failed: {e}")

        # Se não detectar face, retornar resultado neutro
        if not face_detected:
            return {
                "deepfake_score": 0.0,
                "boundary_score": 0.0,
                "ycrcb_mismatch": 0.0,
                "lbp_consistency": 0.0,
                "signals": ["Nenhuma face detectada para análise"],
                "face_detected": False,
            }

        # Análise de fronteira (Boundary Analysis)
        boundary_score = _analyze_face_boundary(np_img, face_bbox)

        # Análise de crominância (YCrCb Mismatch)
        ycrcb_mismatch = _analyze_ycrcb_mismatch(np_img, face_bbox)

        # Análise de micro-textura (LBP consistency)
        lbp_consistency = _analyze_lbp_consistency(np_img, face_bbox)

        # Calcular score final de deepfake
        deepfake_score = _compute_deepfake_score(
            boundary_score, ycrcb_mismatch, lbp_consistency
        )

        # Detectar sinais
        signals = _detect_deepfake_signals(
            boundary_score, ycrcb_mismatch, lbp_consistency
        )

        return {
            "deepfake_score": round(deepfake_score, 4),
            "boundary_score": round(boundary_score, 4),
            "ycrcb_mismatch": round(ycrcb_mismatch, 4),
            "lbp_consistency": round(lbp_consistency, 4),
            "signals": signals,
            "face_detected": True,
            "face_bbox": face_bbox,
        }

    except Exception as e:
        logger.error(f"Deepfake analysis failed: {e}")
        return _empty_deepfake_result()


def _analyze_face_boundary(np_img: np.ndarray, face_bbox: tuple) -> float:
    """
    Analisa a descontinuidade de borda na fronteira da máscara facial.
    Deepfakes tendem a ter bordas mais suaves/borradas na transição face-fundo.
    """
    if face_bbox is None:
        return 0.0

    x1, y1, x2, y2 = face_bbox
    h, w = np_img.shape[:2]

    # Expand bounding box slightly for boundary analysis
    margin = int((x2 - x1) * 0.1)
    x1 = max(0, x1 - margin)
    y1 = max(0, y1 - margin)
    x2 = min(w, x2 + margin)
    y2 = min(h, y2 + margin)

    # Extract face region
    face_region = np_img[y1:y2, x1:x2]

    # Convert to grayscale for edge detection
    gray = np.mean(face_region, axis=2).astype(float)

    # Use cv2.Laplacian for robust edge detection with consistent shapes
    laplacian = cv2.Laplacian(gray, cv2.CV_64F)
    laplacian = np.abs(laplacian)

    # Calculate edge variance at boundaries (inner 20% and outer 20%)
    inner_start = int(laplacian.shape[0] * 0.2)
    inner_end = int(laplacian.shape[0] * 0.8)

    inner_edges = laplacian[inner_start:inner_end, :]
    outer_edges = np.concatenate([laplacian[:inner_start, :], laplacian[inner_end:, :]])

    inner_var = np.var(inner_edges) if inner_edges.size > 0 else 0
    outer_var = np.var(outer_edges) if outer_edges.size > 0 else 0

    # Deepfake indicator: very smooth boundary (low variance)
    if outer_var < inner_var * 0.5:
        return min(1.0, 1.0 - (inner_var * 0.5 / (outer_var + 0.001)))

    return 0.0


def _analyze_ycrcb_mismatch(np_img: np.ndarray, face_bbox: tuple) -> float:
    """
    Analisa diferença de crominância entre face e pescoço.
    Deepfakes often have inconsistent color transfer.
    """
    if face_bbox is None:
        return 0.0

    x1, y1, x2, y2 = face_bbox
    h, w = np_img.shape[:2]

    # Face region
    face = np_img[y1:y2, x1:x2]

    # Neck region (below face)
    neck_top = min(h, y2)
    neck_bottom = min(h, y2 + int((y2 - y1) * 0.5))
    neck_region = np_img[neck_top:neck_bottom, x1:x2]

    if neck_region.size == 0:
        return 0.0

    # Convert to YCrCb
    def rgb_to_ycrcb(arr):
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        y = 0.299 * r + 0.587 * g + 0.114 * b
        cr = 128 + 0.5 * r - 0.419 * g - 0.081 * b
        cb = 128 - 0.169 * r - 0.331 * g + 0.5 * b
        return y, cr, cb

    face_y, face_cr, face_cb = rgb_to_ycrcb(face)
    neck_y, neck_cr, neck_cb = rgb_to_ycrcb(neck_region)

    # Compare Cr and CB distributions
    face_cr_mean = np.mean(face_cr)
    neck_cr_mean = np.mean(neck_cr)
    face_cb_mean = np.mean(face_cb)
    neck_cb_mean = np.mean(neck_cb)

    cr_diff = abs(face_cr_mean - neck_cr_mean)
    cb_diff = abs(face_cb_mean - neck_cb_mean)

    # Large differences indicate color mismatch
    mismatch = (cr_diff + cb_diff) / 255.0

    return min(1.0, mismatch * 2)


def _analyze_lbp_consistency(np_img: np.ndarray, face_bbox: tuple) -> float:
    """
    Analisa se o ruído estatístico (LBP) da face é consistente com o restante.
    """
    if face_bbox is None:
        return 0.0

    x1, y1, x2, y2 = face_bbox
    h, w = np_img.shape[:2]

    # Face center region
    cx = (x1 + x2) // 2
    cy = (y1 + y2) // 2
    face_size = (x2 - x1) // 2

    face_center = np_img[
        cy - face_size // 2 : cy + face_size // 2,
        cx - face_size // 2 : cx + face_size // 2,
    ]

    # Forehead region (above face)
    forehead_top = max(0, y1 - face_size // 4)
    forehead_bottom = y1
    forehead = np_img[forehead_top:forehead_bottom, x1:x2]

    if forehead.size == 0 or face_center.size == 0:
        return 0.0

    # Simple texture variance comparison
    face_var = np.var(face_center)
    forehead_var = np.var(forehead)

    # In real photos, texture should be similar
    # In deepfakes, there's often a "smoothing" effect on face
    if face_var < forehead_var * 0.5:
        return min(1.0, 1.0 - (face_var / (forehead_var * 0.5 + 0.001)))

    return 0.0


def _compute_deepfake_score(boundary: float, ycrcb: float, lbp: float) -> float:
    """
    Computa score final de deepfake a partir dos 3 indicadores.
    """
    # Weighted average - boundary is most important for face swap
    score = (boundary * 0.5) + (ycrcb * 0.3) + (lbp * 0.2)
    return min(1.0, score)


def _detect_deepfake_signals(boundary: float, ycrcb: float, lbp: float) -> list:
    """
    Detecta sinais de deepfake baseados nosscores.
    """
    signals = []

    if boundary > 0.6:
        signals.append("Bordas Faciais Suavizadas (Boundary Anomaly)")

    if ycrcb > 0.5:
        signals.append("Descontinuidade Cromática (YCrCb Mismatch)")

    if lbp > 0.5:
        signals.append("Textura Facial Anômala (LBP Inconsistency)")

    if boundary > 0.3 and ycrcb > 0.3:
        signals.append("Evidência de Face Swap")

    return signals


def _empty_deepfake_result() -> dict:
    """Retorna resultado vazio em caso de erro."""
    return {
        "deepfake_score": 0.0,
        "boundary_score": 0.0,
        "ycrcb_mismatch": 0.0,
        "lbp_consistency": 0.0,
        "signals": [],
        "face_detected": False,
    }


def run_deepfake_analysis(img: Image.Image = None, precomputed: dict = None) -> dict:
    """
    Wrapper para manter compatibilidade com o sistema de tools.
    """
    return analyze_deepfake(img, precomputed)
