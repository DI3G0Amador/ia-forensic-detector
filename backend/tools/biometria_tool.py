"""Anatomia facial via MediaPipe Tasks FaceLandmarker.

Detecta anomalias em simetria e circularidade de iris usando landmarks faciais.
Executa localmente, sem API externa.

Suporta padrão Bypass: se precomputed for fornecido, pula o cálculo.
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
                output_face_blendshapes=True,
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


def _dist3d(lm1, lm2):
    return np.sqrt((lm1.x - lm2.x) ** 2 + (lm1.y - lm2.y) ** 2 + (lm1.z - lm2.z) ** 2)


def detect_face_landmarks(img: Image.Image) -> dict:
    """
    Detecta landmarks faciais e blendshapes (sem análise de anatomia).
    Retorna os dados necessários para deepfake e anatomia compartilharem.
    """
    landmarker, init_error = _get_face_landmarker()
    if landmarker is None:
        return {
            "face_detected": False,
            "error": init_error or "landmarker_unavailable",
        }

    try:
        rgb = img.convert("RGB")
        width, height = rgb.size

        max_dim = 1000
        if max(width, height) > max_dim:
            scale = max_dim / max(width, height)
            new_size = (int(width * scale), int(height * scale))
            rgb = rgb.resize(new_size, Image.Resampling.BILINEAR)
            width, height = new_size

        np_img = np.array(rgb)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np_img)
        result = landmarker.detect(mp_img)

        if not result.face_landmarks or len(result.face_landmarks) == 0:
            return {
                "face_detected": False,
                "width": width,
                "height": height,
                "error": None,
            }

        landmarks = result.face_landmarks[0]
        blendshapes = result.face_blendshapes[0] if result.face_blendshapes else None

        xs = [lm.x * width for lm in landmarks]
        ys = [lm.y * height for lm in landmarks]
        face_bbox = (
            int(min(xs)),
            int(min(ys)),
            int(max(xs)),
            int(max(ys)),
        )

        return {
            "face_detected": True,
            "landmarks": landmarks,
            "blendshapes": blendshapes,
            "face_bbox": face_bbox,
            "width": width,
            "height": height,
            "error": None,
        }

    except Exception as e:
        return {
            "face_detected": False,
            "error": str(e),
        }


def analyze_anatomy(img: Image.Image = None, precomputed: dict = None) -> AgentReport:
    """
    Analisa simetria de iris e anomalias de anatomia facial.
    Pode usar dados faciais pré-computados para performance.
    """
    # ===== Bypass: Usar resultados finais pré-computados (Matriz 2D cache) =====
    if precomputed and "anatomy_score" in precomputed:
        global_sym = precomputed.get("global_symmetry_diff_pct", 0.0)
        iris_sym = precomputed.get("iris_symmetry_diff_pct", 0.0)
        worst_iris = precomputed.get("worst_iris_circularity_error_pct", 0.0)
        face_found = precomputed.get("face_found", True)
        has_iris = precomputed.get("iris_detected", False)
        anomaly_score = precomputed["anatomy_score"]

        # Interpretação baseada nos dados pré-computados
        if iris_sym > 30.0 or worst_iris > 25.0:
            details = "Anomalia severa: Deformação detectada na íris/pupila (comum em IAs)."
            confidence = 90
        elif iris_sym > 20.0 or worst_iris > 18.0:
            details = "Anomalia moderada: Íris distorcida."
            confidence = 85
        elif global_sym > 18.0:
            details = "Anomalia severa: Estrutura 3D do rosto altamente assimétrica."
            confidence = 90
        elif global_sym > 12.0:
            details = "Anomalia: Geometria facial levemente distorcida."
            confidence = 70
        elif anomaly_score < 0.3 and global_sym < 5.0:
            details = "Simetria espacial e biomecânica consistentes com rostos orgânicos."
            confidence = 85
        else:
            details = "Análise anatômica base sem falhas graves evidentes."
            confidence = 60

        return AgentReport(
            agent_name="Facial Anatomy Specialist",
            score=round(anomaly_score, 4),
            confidence=confidence,
            explanation=details,
            raw_metrics={
                "face_found": face_found,
                "iris_detected": has_iris,
                "global_symmetry_diff_pct": round(global_sym, 2),
                "iris_symmetry_diff_pct": round(iris_sym, 2),
                "worst_iris_circularity_error_pct": round(worst_iris, 2),
                "from_precomputed": True,
            },
        )

    # ===== Caminho de Processamento: Usar landmarks pré-computados ou calcular =====
    landmarks = None
    blendshapes = None
    face_found = False
    width, height = (0, 0)
    
    if img:
        width, height = img.size

    # Tenta usar dados compartilhados (Pre-step do forense.py)
    if precomputed and "face_data" in precomputed:
        face_data = precomputed["face_data"]
        if face_data.get("face_detected") and face_data.get("landmarks"):
            landmarks = face_data["landmarks"]
            blendshapes = face_data.get("blendshapes")
            face_found = True
            width = face_data.get("width", width)
            height = face_data.get("height", height)

    # Fallback: Calcular se não tiver precomputed (ex: quando roda isolado)
    if not face_found and img:
        fd_res = detect_face_landmarks(img)
        if fd_res.get("face_detected"):
            landmarks = fd_res["landmarks"]
            blendshapes = fd_res.get("blendshapes")
            face_found = True
            width = fd_res.get("width", width)
            height = fd_res.get("height", height)

    if not face_found:
        return AgentReport(
            agent_name="Facial Anatomy Specialist",
            score=0.5,
            confidence=0,
            explanation="Nenhum rosto focado o suficiente para rastreamento biometrico de alta precisao.",
            raw_metrics={"face_found": False},
        )

    try:
        if len(landmarks) < 478:
            return AgentReport(
                agent_name="Facial Anatomy Specialist",
                score=0.5,
                confidence=0,
                explanation="Resolucao ocular insuficiente para mapeamento vetorial de pupila e iris.",
                raw_metrics={"face_found": True, "iris_detected": False},
            )

        left_radius, left_circ = _get_iris_metrics(landmarks, LEFT_IRIS, width, height)
        right_radius, right_circ = _get_iris_metrics(landmarks, RIGHT_IRIS, width, height)

        # Simetria Global 3D
        d_eye_left = _dist3d(landmarks[1], landmarks[33])
        d_eye_right = _dist3d(landmarks[1], landmarks[263])
        sym_eye = abs(d_eye_left - d_eye_right) / max((d_eye_left + d_eye_right) / 2, 1e-6) * 100

        d_mouth_left = _dist3d(landmarks[1], landmarks[61])
        d_mouth_right = _dist3d(landmarks[1], landmarks[291])
        sym_mouth = abs(d_mouth_left - d_mouth_right) / max((d_mouth_left + d_mouth_right) / 2, 1e-6) * 100

        d_ear_left = _dist3d(landmarks[1], landmarks[234])
        d_ear_right = _dist3d(landmarks[1], landmarks[454])
        sym_ear = abs(d_ear_left - d_ear_right) / max((d_ear_left + d_ear_right) / 2, 1e-6) * 100

        global_symmetry_diff = (sym_eye + sym_mouth + sym_ear) / 3.0

        blendshape_penalty = 0.0
        if blendshapes:
            b_dict = {b.category_name: b.score for b in blendshapes}
            jaw_open = b_dict.get("jawOpen", 0)
            mouth_close = b_dict.get("mouthClose", 0)
            if jaw_open > 0.5 and mouth_close > 0.5:
                blendshape_penalty += 0.3
            if abs(b_dict.get("mouthSmileLeft", 0) - b_dict.get("mouthSmileRight", 0)) > 0.5:
                blendshape_penalty += 0.2

        has_iris = left_radius >= 1.0 and right_radius >= 1.0
        iris_symmetry_diff_percent = 0.0
        worst_circularity_error = 0.0

        if has_iris:
            iris_symmetry_diff_percent = abs(left_radius - right_radius) / max(left_radius, right_radius) * 100.0
            worst_circularity_error = max(abs(1.0 - left_circ), abs(1.0 - right_circ)) * 100.0

        anomaly_score = 0.2
        confidence = 90 if has_iris else 70
        details = "Análise anatômica base sem falhas graves evidentes."

        if has_iris:
            if iris_symmetry_diff_percent > 30.0 or worst_circularity_error > 25.0:
                anomaly_score = max(anomaly_score, 0.95)
                details = "Anomalia severa: Deformação detectada na íris/pupila (comum em IAs)."
            elif iris_symmetry_diff_percent > 20.0 or worst_circularity_error > 18.0:
                anomaly_score = max(anomaly_score, 0.85)
                details = "Anomalia moderada: Íris distorcida."
        else:
            details = "Baixa resolução ocular: Avaliando apenas simetria facial geral e expressões."

        if global_symmetry_diff > 18.0:
            anomaly_score = max(anomaly_score, 0.90)
            details += " | Anomalia severa: Estrutura 3D do rosto altamente assimétrica."
        elif global_symmetry_diff > 12.0:
            anomaly_score = max(anomaly_score, 0.70)
            details += " | Anomalia: Geometria facial levemente distorcida."

        anomaly_score = min(1.0, anomaly_score + blendshape_penalty)

        if anomaly_score < 0.3 and global_symmetry_diff < 5.0:
            anomaly_score = 0.05 if (has_iris and worst_circularity_error < 8.0) else 0.1
            details = "Simetria espacial e biomecânica consistentes com rostos orgânicos."

        return AgentReport(
            agent_name="Facial Anatomy Specialist",
            score=round(anomaly_score, 4),
            confidence=confidence,
            explanation=details,
            raw_metrics={
                "face_found": True,
                "iris_detected": has_iris,
                "global_symmetry_diff_pct": round(global_symmetry_diff, 2),
                "iris_symmetry_diff_pct": round(iris_symmetry_diff_percent, 2),
                "worst_iris_circularity_error_pct": round(worst_circularity_error, 2),
                "blendshape_penalty": round(blendshape_penalty, 2),
            },
        )
    except Exception as e:
        return AgentReport(
            agent_name="Facial Anatomy Specialist",
            score=0.5,
            confidence=0,
            explanation=f"Falha de execucao geometrica: {e}",
            raw_metrics={"error": str(e)},
        )
