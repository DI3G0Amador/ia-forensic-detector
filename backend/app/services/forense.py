import base64
import io
import logging
from types import SimpleNamespace
import numpy as np
import numpy.fft as fft
import pywt
import cv2
from PIL import Image, ImageChops
from scipy.ndimage import gaussian_filter
from .ml_service import predict_image_ai
from .context_service import ContextClassifier, ImageContext
from .fusion_engine import FusionEngine, ForensicMetrics
from .orchestrator import AdaptiveOrchestrator
from tools.cmfd_tool import analyze_cloning_cmfd
from tools.biometria_tool import analyze_anatomy, detect_face_landmarks
from tools.metadata_tool import run_metadata_analysis
from tools.screenshot_tool import analyze_screenshot, extract_screenshot_focus_region
from tools.laplace_tool import analyze_laplace_variance
from tools.rotation_tool import analyze_rotation_stress
from tools.statistical_tool import analyze_statistics
from tools.signature_tool import check_ai_signatures
from tools.deepfake_tool import analyze_deepfake
from ..core.exceptions import ForensicProcessingError

# Limite máximo de dimensão para as análises matemáticas pesadas (evitar OOM)
MAX_IMAGE_DIMENSION = 4096
logger = logging.getLogger(__name__)

# Instância única do Orchestrator para reduzir overhead por requisição
orchestrator = AdaptiveOrchestrator()


def simple_ela(img: Image.Image, target_quality: int = 95) -> dict:
    """
    Calcula Error Level Analysis (ELA) adaptativo (FASE 1).
    target_quality: Qualidade de recompressão ajustada pelo contexto.
    """
    try:
        img_rgb = img.convert("RGB")

        # Salva na qualidade alvo e reabre para ver a diferença de recompressão
        temp_io = io.BytesIO()
        img_rgb.save(temp_io, format="JPEG", quality=target_quality)
        temp_io.seek(0)
        img_compressed = Image.open(temp_io)

        diff = ImageChops.difference(img_rgb, img_compressed)
        diff_array = np.array(diff).astype(float)

        # Métrica 1: Média Global (Intensidade da falha de compressão)
        ela_global_avg = float(np.mean(diff_array))

        # Métrica 2: Desvio Padrão Local (Inconsistência de edição)
        ela_local_std = float(np.std(diff_array))

        # Normalização de Scores calibrada para JPEG 95-75
        # Quanto menor a qualidade alvo, maior o erro natural, então subimos o divisor
        divisor = 15.0 * (target_quality / 95.0)
        origin_score = min(1.0, ela_global_avg / max(1.0, divisor))

        tampering_score = min(1.0, (ela_local_std / (ela_global_avg + 1e-5)) * 0.5)

        # Visual (Heatmap)
        diff_gray = np.mean(diff_array, axis=2)
        p99 = np.percentile(diff_gray, 99.5)
        scale = 255.0 / p99 if p99 > 0 else 1
        diff_scaled = diff.point(lambda i: min(255, i * scale)).convert("L")
        zero = Image.new("L", diff_scaled.size, 0)
        diff_heatmap = Image.merge("RGB", (diff_scaled, zero, zero))

        ela_io = io.BytesIO()
        diff_heatmap.save(ela_io, format="JPEG", quality=85)
        ela_base64 = base64.b64encode(ela_io.getvalue()).decode("utf-8")

        return {
            "origin_score": round(origin_score, 4),
            "tampering_score": round(tampering_score, 4),
            "ela_heatmap": f"data:image/jpeg;base64,{ela_base64}",
            "ela_raw_avg": ela_global_avg,
        }
    except Exception:
        return {"origin_score": 0.0, "tampering_score": 0.0, "ela_heatmap": ""}


def extract_metadata_flags(img: Image.Image) -> tuple[bool, bool]:
    """Busca rastros de câmeras reais ou assinaturas explícitas de IA nos metadados."""
    has_camera_exif = False
    has_ai_signature = False

    try:
        exif = img.getexif()
        if exif:
            camera_tags = [271, 272, 33434, 33437, 34855, 37377, 37378, 37386]
            if any(tag in exif for tag in camera_tags):
                has_camera_exif = True

            software = exif.get(305, "").lower()
            if any(
                ai in software
                for ai in ["midjourney", "dall-e", "stable diffusion", "ai generated"]
            ):
                has_ai_signature = True

        info_str = str(img.info).lower()
        if "ai-generated" in info_str or "c2pa" in info_str:
            has_ai_signature = True

    except Exception:
        pass

    return has_camera_exif, has_ai_signature


def compute_export_like_score(
    img: Image.Image, has_camera_exif: bool, is_screenshot: bool
) -> float:
    """Prior fraco para canvas com perfil típico de export sintético."""
    try:
        width, height = img.size
        img_format = (img.format or "").lower()

        if img_format != "png" or has_camera_exif or is_screenshot:
            return 0.0

        if max(width, height) < 1536:
            return 0.0

        return 1.0 if width % 64 == 0 and height % 64 == 0 else 0.0
    except Exception:
        return 0.0


def analyze_cfa_artifacts(img_array_or_gray: np.ndarray) -> float:
    """Verifica a consistência da matriz do Filtro de Cor Bayer interpolado."""
    if img_array_or_gray.ndim == 3:
        gray = np.mean(img_array_or_gray, axis=2)
    else:
        gray = img_array_or_gray
    diff_h = np.abs(gray[:, :-1] - gray[:, 1:])
    diff_v = np.abs(gray[:-1, :] - gray[1:, :])
    return float((np.mean(diff_h) + np.mean(diff_v)) / 2.0)


def analyze_fft_dual(gray_img: np.ndarray) -> dict:
    """Análise FFT Dual calibrada."""
    try:
        f = np.fft.fft2(gray_img.astype(float))
        fshift = np.fft.fftshift(f)
        magnitude = 20 * np.log(np.abs(fshift) + 1e-10)

        magnitude_normalized = cv2.normalize(
            magnitude, None, 0, 255, cv2.NORM_MINMAX, dtype=cv2.CV_8U
        )

        _, thresh = cv2.threshold(magnitude_normalized, 180, 255, cv2.THRESH_BINARY)
        lines = cv2.HoughLinesP(
            thresh, 1, np.pi / 180, 50, minLineLength=30, maxLineGap=5
        )
        lines_detected = len(lines) if lines is not None else 0
        origin_fft_score = min(1.0, lines_detected / 15.0)

        high_freq_patch = magnitude_normalized[0:100, 0:100]
        tampering_fft_score = min(1.0, np.std(high_freq_patch) / 65.0)

        visual_fft = cv2.cvtColor(magnitude_normalized, cv2.COLOR_GRAY2BGR)
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                cv2.line(visual_fft, (x1, y1), (x2, y2), (0, 0, 255), 2)

        _, buffer = cv2.imencode(
            ".jpg", visual_fft, [int(cv2.IMWRITE_JPEG_QUALITY), 80]
        )
        fft_base64 = base64.b64encode(buffer).decode("utf-8")

        return {
            "origin_fft_score": round(origin_fft_score, 4),
            "tampering_fft_score": round(tampering_fft_score, 4),
            "fft_lines_count": lines_detected,
            "fft_heatmap_base64": f"data:image/jpeg;base64,{fft_base64}",
        }
    except Exception:
        return {
            "origin_fft_score": 0.0,
            "tampering_fft_score": 0.0,
            "fft_heatmap_base64": "",
        }


def analyze_prnu_variance(gray_img: np.ndarray) -> dict:
    """Isola o ruído Wavelet e mede variância."""
    try:
        coeffs = pywt.dwt2(gray_img, "db4")
        cA, (cH, cV, cD) = coeffs
        cA_zero = np.zeros_like(cA)
        noise_residual = pywt.idwt2((cA_zero, (cH, cV, cD)), "db4")
        prnu_var = float(np.var(noise_residual))

        noise_amplified = np.clip(np.abs(noise_residual) * 10, 0, 255).astype(np.uint8)
        noise_heatmap = cv2.applyColorMap(noise_amplified, cv2.COLORMAP_VIRIDIS)
        _, buffer = cv2.imencode(
            ".jpg", noise_heatmap, [int(cv2.IMWRITE_JPEG_QUALITY), 80]
        )
        prnu_base64 = base64.b64encode(buffer).decode("utf-8")

        return {
            "prnu_var": round(prnu_var, 4),
            "prnu_heatmap_base64": f"data:image/jpeg;base64,{prnu_base64}",
        }
    except Exception:
        return {"prnu_var": 0.0, "prnu_heatmap_base64": ""}


def analyze_image(image_data: bytes | str, allow_screenshot: bool = False) -> dict:
    """Pipeline forense principal calibrado para detecção de IA (Fase 1 e 2)."""
    try:
        if isinstance(image_data, str):
            image_bytes = base64.b64decode(image_data)
        else:
            image_bytes = image_data

        img = Image.open(io.BytesIO(image_bytes))
        img.verify()
        img = Image.open(io.BytesIO(image_bytes))
        width, height = img.size

        # 0. Adaptive Orchestrator - Pré-análise inteligente
        orchestration = orchestrator.analyze(img, image_bytes)
        logger.debug(
            "orchestrator image_type=%s early_exit=%s motors=%s",
            orchestration.get("image_type"),
            orchestration.get("early_exit", False),
            orchestration.get("route_config", {}).get("motors", []),
        )

        # Se Early Exit, retorna direto
        if orchestration.get("early_exit"):
            logger.info(
                "orchestrator early_exit classification=%s fake_score=%.3f",
                orchestration.get("classification", "Incerto"),
                float(orchestration.get("fake_score", 0.0)),
            )
            return {
                "fake_score": orchestration.get("fake_score", 0.0),
                "classification": orchestration.get("classification", "Real"),
                "image_type": orchestration.get("image_type"),
                "early_exit": True,
                "profile": orchestration.get("profile"),
                "message": orchestration.get("classification"),
                "ml_score": orchestration.get("fake_score", 0.0),
                "ela_score": 0.0,
                "prnu_var": 0.0,
                "cfa_grad": 0.0,
                "source_score": 0.0,
                "tampering_score": 0.0,
            }

        # Store route config for fusion engine
        route_config = orchestration.get("route_config", {})
        image_type = orchestration.get("image_type", "generic")
        profile = orchestration.get("profile", {})

        # 2. Classificação de Contexto (FASE 1)
        context = ContextClassifier.classify(img)

        # Note: We no longer block on screenshot/high_compression to avoid double-loading.
        # Accuracy is high enough to process directly.
        is_screenshot = context.is_screenshot
        is_high_compression = context.is_high_compression

        has_camera_exif, has_ai_signature = extract_metadata_flags(img)

        # Sprint 13: Full signature analysis (now runs through full pipeline)
        known_ai_signature = check_ai_signatures(img, image_bytes)

        export_like_score = compute_export_like_score(
            img, has_camera_exif=has_camera_exif, is_screenshot=context.is_screenshot
        )

        # Note: We no longer short-circuit on AI signature
        # This allows the full analysis to run for the technical report
        # The signature trigger is now handled in fusion_engine.py

        # 3. Análises Paralelas
        img_for_physics = img
        if max(width, height) > MAX_IMAGE_DIMENSION:
            left = (width - MAX_IMAGE_DIMENSION) / 2
            top = (height - MAX_IMAGE_DIMENSION) / 2
            img_for_physics = img.crop(
                (left, top, left + MAX_IMAGE_DIMENSION, top + MAX_IMAGE_DIMENSION)
            )

        # Em screenshots, tentamos focar na região da foto para evitar ruído de UI
        # (ícones, barras e textos repetitivos geram falso positivo em CMFD).
        img_for_tampering = img_for_physics
        roi_meta = {
            "applied": False,
            "reason": "not_screenshot",
            "bbox": (0, 0, width, height),
        }
        if context.is_screenshot:
            roi_img, roi_info = extract_screenshot_focus_region(img_for_physics)
            img_for_tampering = roi_img
            roi_meta = roi_info

        img_array = np.array(img_for_physics.convert("RGB"))
        gray = np.mean(img_array, axis=2).astype(float)
        tamper_array = np.array(img_for_tampering.convert("RGB"))
        gray_tampering = np.mean(tamper_array, axis=2).astype(float)

        # Adaptive routing: decide which engines run for this image profile
        motors = set(route_config.get("motors", []))
        run_ml = "convnext" in motors
        # ELA e um dos visuais mais importantes para a UI e e barata o suficiente
        # para sempre ser calculada, mesmo quando nao pesar na rota principal.
        run_ela = True
        run_prnu = "prnu" in motors
        run_cfa = "cfa" in motors
        run_fft = "fft" in motors
        run_metadata = "metadata" in motors
        run_anatomy = "anatomy" in motors
        run_laplace = "laplace" in motors
        run_rotation = "rotation" in motors or run_laplace or run_fft
        run_cmfd = "cmfd" in motors or run_laplace or run_fft or run_ela
        run_deepfake = "deepfake" in motors or run_anatomy

        # Pre-step: Run face detection once only when needed
        face_data = (
            detect_face_landmarks(img)
            if (run_anatomy or run_deepfake)
            else {"face_detected": False}
        )

        from concurrent.futures import ThreadPoolExecutor

        # Prepare precomputed dicts for tools that can use shared face data
        anatomy_precomputed = (
            {"face_data": face_data}
            if (run_anatomy and face_data.get("face_detected"))
            else {}
        )

        with ThreadPoolExecutor(max_workers=6) as ex:
            f_ml = ex.submit(predict_image_ai, img) if run_ml else None
            f_ela = (
                ex.submit(simple_ela, img, context.estimated_quality)
                if run_ela
                else None
            )
            f_cfa = ex.submit(analyze_cfa_artifacts, gray) if run_cfa else None
            f_cmfd = (
                ex.submit(analyze_cloning_cmfd, img_for_tampering) if run_cmfd else None
            )
            f_anatomy = (
                ex.submit(analyze_anatomy, img, anatomy_precomputed)
                if run_anatomy
                else None
            )
            f_meta = ex.submit(run_metadata_analysis, img) if run_metadata else None
            f_fft = ex.submit(analyze_fft_dual, gray) if run_fft else None
            f_prnu = ex.submit(analyze_prnu_variance, gray) if run_prnu else None
            f_laplace = (
                ex.submit(analyze_laplace_variance, gray) if run_laplace else None
            )
            f_rotation = (
                ex.submit(analyze_rotation_stress, gray_tampering)
                if run_rotation
                else None
            )
            f_deepfake = (
                ex.submit(analyze_deepfake, img, None, face_data)
                if run_deepfake
                else None
            )
            # Note: statistical analysis runs synchronously with downsampling for speed

            ml_score, is_ml_loaded = f_ml.result() if f_ml else (0.0, False)
            ela_data = (
                f_ela.result()
                if f_ela
                else {"origin_score": 0.0, "tampering_score": 0.0, "ela_heatmap": ""}
            )
            cfa_grad = f_cfa.result() if f_cfa else 0.0
            meta_rep = f_meta.result() if f_meta else SimpleNamespace(raw_metrics={})
            fft_data = (
                f_fft.result()
                if f_fft
                else {
                    "origin_fft_score": 0.0,
                    "tampering_fft_score": 0.0,
                    "fft_lines_count": 0,
                    "fft_heatmap_base64": "",
                }
            )
            prnu_data = (
                f_prnu.result()
                if f_prnu
                else {"prnu_var": 0.0, "prnu_heatmap_base64": ""}
            )
            cmfd_rep = f_cmfd.result() if f_cmfd else SimpleNamespace(raw_metrics={})
            ant_rep = (
                f_anatomy.result()
                if f_anatomy
                else SimpleNamespace(score=0.0, raw_metrics={})
            )
            lap_data = (
                f_laplace.result()
                if f_laplace
                else {"laplace_var": 0.0, "laplace_anomaly_score": 0.0}
            )
            rot_data = (
                f_rotation.result() if f_rotation else {"rotation_stress_score": 0.0}
            )
            deepfake_data = (
                f_deepfake.result()
                if f_deepfake
                else {"deepfake_score": 0.0, "signals": [], "face_detected": False}
            )

        # Run statistical analysis synchronously (fast due to downsampling)
        stat_data = analyze_statistics(img)

        # 4. Decisão via FusionEngine (FASE 2)
        metrics = ForensicMetrics(
            ml_score=ml_score,
            prnu_var=prnu_data["prnu_var"],
            cfa_grad=cfa_grad,
            fft_origin=fft_data["origin_fft_score"],
            fft_tampering=fft_data["tampering_fft_score"],
            ela_origin=ela_data["origin_score"],
            ela_tampering=ela_data["tampering_score"],
            cmfd_features=cmfd_rep.raw_metrics.get("cloned_features", 0),
            iris_error=ant_rep.raw_metrics.get("worst_iris_circularity_error_pct", 0),
            laplace_anomaly=lap_data["laplace_anomaly_score"],
            rotation_stress=rot_data["rotation_stress_score"],
            export_like_score=export_like_score,
            has_immunity_seal=meta_rep.raw_metrics.get("has_immunity_seal", False),
            stat_kurtosis=stat_data.get("stat_kurtosis", 0.0),
            stat_skewness=stat_data.get("stat_skewness", 0.0),
            stat_entropy=stat_data.get("stat_entropy", 0.0),
            lbp_variance=stat_data.get("lbp_variance", 0.0),
            stat_signals=stat_data.get("signals", []),
            known_ai_signature=known_ai_signature,
            deepfake_score=deepfake_data.get("deepfake_score", 0.0),
            deepfake_signals=deepfake_data.get("signals", []),
            received_size=f"{width}x{height}",
        )

        res = FusionEngine.evaluate(metrics, context, image_type=image_type)

        return {
            "received_size": f"{width}x{height}",
            "image_type": image_type,
            "profile": profile,
            "route_config": route_config,
            "early_exit": False,
            "prnu_var": round(metrics.prnu_var, 4),
            "cfa_grad": round(cfa_grad, 2),
            "ml_score": round(ml_score, 4) if is_ml_loaded else 0.0,
            "fake_score": res.fake_score,
            "classification": res.classification,
            "absolute_trigger": res.absolute_trigger,
            "is_screenshot": context.is_screenshot,
            "screenshot_roi_applied": roi_meta.get("applied", False),
            "screenshot_roi_reason": roi_meta.get("reason", ""),
            "ela_heatmap": ela_data["ela_heatmap"],
            "ela_heatmap_full": ela_data["ela_heatmap"],  # Alias para o front
            "ela_score": ela_data["origin_score"],
            "ela_origin": ela_data["origin_score"],
            "ela_tampering": ela_data["tampering_score"],
            "fft_heatmap": fft_data["fft_heatmap_base64"],
            "fft_lines_count": fft_data.get("fft_lines_count", 0),
            "fft_origin": fft_data["origin_fft_score"],
            "fft_tampering": fft_data["tampering_fft_score"],
            "prnu_heatmap": prnu_data["prnu_heatmap_base64"],
            "source_score": res.source_score,
            "classificacao_origem": res.classificacao_origem,
            "tampering_score": res.tampering_score,
            "classificacao_integridade": res.classificacao_integridade,
            "combined_verdict": res.combined_verdict,
            "combined_summary": res.combined_summary,
            "dominant_signals": res.dominant_signals,
            "suppressed_signals": res.suppressed_signals,
            "laplace_var": lap_data["laplace_var"],
            "laplace_anomaly_score": lap_data["laplace_anomaly_score"],
            "rotation_stress_score": rot_data["rotation_stress_score"],
            "export_like_score": export_like_score,
            "has_immunity_seal": meta_rep.raw_metrics.get("has_immunity_seal", False),
            "cmfd_features": int(metrics.cmfd_features),
            "anatomy_score": round(ant_rep.score, 4),
            "iris_error": ant_rep.raw_metrics.get(
                "worst_iris_circularity_error_pct", 0
            ),
            "supervisor_explanation": "Análise forense com Fusão de Sensores Adaptativa. Pesos ajustados dinamicamente para o contexto da imagem.",
            "stat_kurtosis": stat_data.get("stat_kurtosis", 0.0),
            "stat_skewness": stat_data.get("stat_skewness", 0.0),
            "stat_entropy": stat_data.get("stat_entropy", 0.0),
            "lbp_variance": stat_data.get("lbp_variance", 0.0),
            "stat_signals": stat_data.get("signals", []),
            "known_ai_signature": known_ai_signature,
            "deepfake_score": deepfake_data.get("deepfake_score", 0.0),
            "deepfake_signals": deepfake_data.get("signals", []),
            "deepfake_face_detected": deepfake_data.get("face_detected", False),
        }
    except Exception as e:
        import traceback

        print(traceback.format_exc())
        raise ForensicProcessingError("Falha no processamento forense.") from e
