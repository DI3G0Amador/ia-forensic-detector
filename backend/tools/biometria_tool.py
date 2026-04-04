"""Anatomia facial via MediaPipe Tasks FaceLandmarker.

Detecta anomalias em simetria e circularidade de iris usando landmarks faciais.
Executa localmente, sem API externa.
"""

from __future__ import annotations

from pathlib import Path
from threading import Lock
from urllib.request import urlretrieve

import numpy as np
from PIL import Image

from app.core.config import settings
from app.schemas.agent_reports import AgentReport

try:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision

    HAS_MEDIAPIPE = True
    MEDIAPIPE_INIT_ERROR = ""
except Exception as e:
    HAS_MEDIAPIPE = False
    MEDIAPIPE_INIT_ERROR = f"mediapipe_import_failed: {e}"


_LANDMARKER = None
_LANDMARKER_INIT_ERROR = ""
_LANDMARKER_LOCK = Lock()

# Indices de iris no modelo com refine landmarks (478 pontos)
LEFT_IRIS = [469, 470, 471, 472]
RIGHT_IRIS = [474, 475, 476, 477]


def _backend_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _resolve_model_path() -> Path:
    configured = Path(settings.MEDIAPIPE_FACE_MODEL_PATH)
    if configured.is_absolute():
        return configured
    return (_backend_root() / configured).resolve()


def _ensure_model_file(model_path: Path) -> tuple[bool, str]:
    if model_path.exists():
        return True, ""

    if not settings.MEDIAPIPE_AUTO_DOWNLOAD_MODEL:
        return False, f"face_landmarker_model_missing: {model_path}"

    try:
        model_path.parent.mkdir(parents=True, exist_ok=True)
        urlretrieve(settings.MEDIAPIPE_FACE_MODEL_URL, model_path)
    except Exception as e:
        return False, f"face_landmarker_download_failed: {e}"

    if not model_path.exists():
        return (
            False,
            f"face_landmarker_download_failed: not_found_after_download ({model_path})",
        )

    return True, ""


def _get_face_landmarker():
    global _LANDMARKER
    global _LANDMARKER_INIT_ERROR

    if _LANDMARKER is not None:
        return _LANDMARKER, ""

    if not HAS_MEDIAPIPE:
        return None, MEDIAPIPE_INIT_ERROR

    with _LANDMARKER_LOCK:
        if _LANDMARKER is not None:
            return _LANDMARKER, ""

        model_path = _resolve_model_path()
        ok, err = _ensure_model_file(model_path)
        if not ok:
            _LANDMARKER_INIT_ERROR = err
            return None, err

        try:
            options = mp_vision.FaceLandmarkerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
                running_mode=mp_vision.RunningMode.IMAGE,
                num_faces=1,
                min_face_detection_confidence=0.5,
                min_face_presence_confidence=0.5,
                min_tracking_confidence=0.5,
                output_face_blendshapes=False,
                output_facial_transformation_matrixes=False,
            )
            _LANDMARKER = mp_vision.FaceLandmarker.create_from_options(options)
            _LANDMARKER_INIT_ERROR = ""
            return _LANDMARKER, ""
        except Exception as e:
            _LANDMARKER_INIT_ERROR = f"face_landmarker_init_failed: {e}"
            return None, _LANDMARKER_INIT_ERROR


def _get_iris_metrics(landmarks, iris_indices: list[int], width: int, height: int):
    xs = [landmarks[i].x * width for i in iris_indices]
    ys = [landmarks[i].y * height for i in iris_indices]

    width_i = max(xs) - min(xs)
    height_i = max(ys) - min(ys)
    circularity = width_i / height_i if height_i > 0 else 0.0
    radius = (width_i + height_i) / 4.0
    return radius, circularity


def analyze_anatomy(img: Image.Image) -> AgentReport:
    """Analisa simetria de iris e anomalias de anatomia facial."""
    landmarker, init_error = _get_face_landmarker()
    if landmarker is None:
        return AgentReport(
            agent_name="Facial Anatomy Specialist",
            score=0.5,
            confidence=0,
            explanation="Motor de biometria (FaceLandmarker) indisponivel no ambiente. Analise ignorada.",
            raw_metrics={"error": init_error or "face_landmarker_unavailable"},
        )

    try:
        rgb = img.convert("RGB")
        width, height = rgb.size

        max_dim = 1000
        if max(width, height) > max_dim:
            scale = max_dim / max(width, height)
            new_size = (int(width * scale), int(height * scale))
            rgb = rgb.resize(new_size, Image.Resampling.BILINEAR)
            width, height = rgb.size

        np_img = np.array(rgb)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np_img)
        result = landmarker.detect(mp_img)

        if not result.face_landmarks:
            return AgentReport(
                agent_name="Facial Anatomy Specialist",
                score=0.5,
                confidence=0,
                explanation="Nenhum rosto focado o suficiente para rastreamento biometrico de alta precisao.",
                raw_metrics={"face_found": False},
            )

        landmarks = result.face_landmarks[0]

        if len(landmarks) < 478:
            return AgentReport(
                agent_name="Facial Anatomy Specialist",
                score=0.5,
                confidence=0,
                explanation="Resolucao ocular insuficiente para mapeamento vetorial de pupila e iris.",
                raw_metrics={"face_found": True, "iris_detected": False},
            )

        left_radius, left_circ = _get_iris_metrics(landmarks, LEFT_IRIS, width, height)
        right_radius, right_circ = _get_iris_metrics(
            landmarks, RIGHT_IRIS, width, height
        )

        if left_radius < 1.0 or right_radius < 1.0:
            return AgentReport(
                agent_name="Facial Anatomy Specialist",
                score=0.5,
                confidence=0,
                explanation="Rosto de perfil ou olhos muito pequenos para verificacao de micro-anatomia generativa.",
                raw_metrics={"left_radius": left_radius, "right_radius": right_radius},
            )

        symmetry_diff_percent = (
            abs(left_radius - right_radius) / max(left_radius, right_radius) * 100.0
        )
        worst_circularity_error = (
            max(abs(1.0 - left_circ), abs(1.0 - right_circ)) * 100.0
        )

        anomaly_score = 0.5
        confidence = 0
        details = ""

        if symmetry_diff_percent > 30.0 or worst_circularity_error > 25.0:
            anomaly_score = 0.95
            confidence = 90
            details = "Deteccao critica de anomalia biologica."
        elif symmetry_diff_percent > 20.0 or worst_circularity_error > 18.0:
            anomaly_score = 0.85
            confidence = 75
            details = "Desvio anatomico evidente com sinal de geracao artificial."
        elif symmetry_diff_percent < 8.0 and worst_circularity_error < 8.0:
            anomaly_score = 0.10
            confidence = 80
            details = "Simetria ocular compativel com anatomia humana real."
        else:
            anomaly_score = 0.40
            confidence = 60
            details = "Anatomia sem anomalias severas; resultado intermediario."

        return AgentReport(
            agent_name="Facial Anatomy Specialist",
            score=round(anomaly_score, 4),
            confidence=confidence,
            explanation=details,
            raw_metrics={
                "face_found": True,
                "iris_symmetry_diff_pct": round(symmetry_diff_percent, 2),
                "worst_iris_circularity_error_pct": round(worst_circularity_error, 2),
            },
        )

    except Exception as e:
        return AgentReport(
            agent_name="Facial Anatomy Specialist",
            score=0.5,
            confidence=0,
            explanation=f"Falha de execucao geometrica (FaceLandmarker): {e}",
            raw_metrics={"error": str(e)},
        )
