import base64
import io
import numpy as np
import numpy.fft as fft
import pywt  # Necessário instalar: pip install PyWavelets
import cv2
from PIL import Image, ImageChops
from scipy.ndimage import gaussian_filter
from .ml_service import predict_image_ai
from tools.cmfd_tool import analyze_cloning_cmfd
from tools.biometria_tool import analyze_anatomy
from tools.metadata_tool import run_metadata_analysis
from tools.screenshot_tool import analyze_screenshot
from tools.laplace_tool import analyze_laplace_variance
from tools.rotation_tool import analyze_rotation_stress

# Limite máximo de dimensão para as análises matemáticas pesadas (evitar OOM)
MAX_IMAGE_DIMENSION = 4096


def simple_ela(img: Image.Image) -> tuple[float, str]:
    """Calcula Error Level Analysis (ELA) e gera um heatmap base64."""
    try:
        img_rgb = img.convert("RGB")

        temp_io = io.BytesIO()
        img_rgb.save(temp_io, format="JPEG", quality=95)
        temp_io.seek(0)
        img_compressed = Image.open(temp_io)

        diff = ImageChops.difference(img_rgb, img_compressed)
        diff_array = np.array(diff)
        ela_score = float(np.mean(diff_array))

        # Usa o percentil 99.5 para evitar que outliers estraguem a escala visual
        diff_gray = np.mean(diff_array, axis=2)
        p99 = np.percentile(diff_gray, 99.5)
        scale = 255.0 / p99 if p99 > 0 else 1

        diff_scaled = diff.point(lambda i: min(255, i * scale)).convert("L")
        zero = Image.new("L", diff_scaled.size, 0)
        diff_heatmap = Image.merge("RGB", (diff_scaled, zero, zero))

        ela_io = io.BytesIO()
        diff_heatmap.save(ela_io, format="JPEG", quality=85)
        ela_base64 = base64.b64encode(ela_io.getvalue()).decode("utf-8")

        return ela_score, ela_base64
    except Exception:
        return 0.0, ""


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


def analyze_cfa_artifacts(img_array_or_gray: np.ndarray) -> float:
    """Verifica a consistência da matriz do Filtro de Cor Bayer interpolado."""
    if img_array_or_gray.ndim == 3:
        gray = np.mean(img_array_or_gray, axis=2)
    else:
        gray = img_array_or_gray
    diff_h = np.abs(gray[:, :-1] - gray[:, 1:])
    diff_v = np.abs(gray[:-1, :] - gray[1:, :])
    return float((np.mean(diff_h) + np.mean(diff_v)) / 2.0)


def detect_beauty_filter(hsv_array: np.ndarray) -> bool:
    """Detecta variância atipicamente baixa em áreas que correspondem a tons de pele."""
    try:
        H, S, V = hsv_array[:, :, 0], hsv_array[:, :, 1], hsv_array[:, :, 2]
        skin_mask = ((H < 35) | (H > 240)) & (S > 25) & (S < 150) & (V > 100)

        skin_pixels = np.sum(skin_mask)
        total_pixels = hsv_array.shape[0] * hsv_array.shape[1]

        if skin_pixels > (total_pixels * 0.01):
            skin_v = V[skin_mask]
            if np.var(skin_v) < 150.0:
                return True
    except Exception:
        pass
    return False


def analyze_fft_with_hough(gray_img: np.ndarray) -> dict:
    """
    Analisa o espectro de Fourier usando Transformada de Hough para detectar
    linhas retas e padrões geométricos (indicativo de geração por rede neural).

    Retorna métricas matemáticas e heatmap visual com linhas detectadas.
    """
    try:
        # 1. Gera o espectro FFT
        f = np.fft.fft2(gray_img.astype(float))
        fshift = np.fft.fftshift(f)
        magnitude = 20 * np.log(np.abs(fshift) + 1e-10)

        # 2. Normaliza para 8-bits (0-255) para o OpenCV
        magnitude_normalized = cv2.normalize(
            magnitude, None, 0, 255, cv2.NORM_MINMAX, dtype=cv2.CV_8U
        )

        # 3. Binarização (destaca apenas os picos de alta frequência mais fortes)
        _, thresh = cv2.threshold(magnitude_normalized, 180, 255, cv2.THRESH_BINARY)

        # 4. Transformada de Hough Probabilística (detecta linhas retas)
        lines = cv2.HoughLinesP(
            thresh,
            rho=1,
            theta=np.pi / 180,
            threshold=50,
            minLineLength=30,
            maxLineGap=5,
        )

        # Prepara imagem visual para o Frontend (RGB para desenhar linhas vermelhas)
        visual_fft = cv2.cvtColor(magnitude_normalized, cv2.COLOR_GRAY2BGR)
        lines_detected = 0

        if lines is not None:
            lines_detected = len(lines)
            # Desenha linhas vermelhas em cima do espectro
            for line in lines:
                x1, y1, x2, y2 = line[0]
                cv2.line(visual_fft, (x1, y1), (x2, y2), (0, 0, 255), 2)

        # Converte para Base64
        _, buffer = cv2.imencode(
            ".jpg", visual_fft, [int(cv2.IMWRITE_JPEG_QUALITY), 80]
        )
        fft_base64 = base64.b64encode(buffer).decode("utf-8")

        # Score: Mais linhas = mais provável IA
        fft_score = min(1.0, lines_detected / 15.0)

        return {
            "fft_score": round(fft_score, 4),
            "fft_lines_count": lines_detected,
            "fft_heatmap_base64": f"data:image/jpeg;base64,{fft_base64}",
        }

    except Exception as e:
        return {"fft_score": 0.5, "fft_lines_count": 0, "fft_heatmap_base64": ""}


def analyze_prnu_variance(gray_img: np.ndarray) -> dict:
    """
    Isola o ruído usando Wavelets e mede a variância (caos do ruído).
    Também gera um mapa de calor visual do ruído para o Frontend.

    IAs tendem a criar texturas excessivamente limpas (baixa variância).
    Câmeras reais geram ruído aleatório natural (alta variância).
    """
    try:
        # 1. Extração do ruído usando Wavelets (Daubechies-4)
        coeffs = pywt.dwt2(gray_img, "db4")
        cA, (cH, cV, cD) = coeffs

        # Zera a aproximação para sobrar apenas os detalhes (ruído)
        cA_zero = np.zeros_like(cA)
        noise_residual = pywt.idwt2((cA_zero, (cH, cV, cD)), "db4")

        # 2. Calcula a variância do ruído
        prnu_var = float(np.var(noise_residual))

        # 3. Gera heatmap visual do ruído
        # Amplifica o ruído invisível para ser visível ao olho humano
        noise_amplified = np.clip(np.abs(noise_residual) * 10, 0, 255).astype(np.uint8)

        # Aplica colormap VIRIDIS para visualização de ruído
        noise_heatmap = cv2.applyColorMap(noise_amplified, cv2.COLORMAP_VIRIDIS)

        # Converte para Base64
        _, buffer = cv2.imencode(
            ".jpg", noise_heatmap, [int(cv2.IMWRITE_JPEG_QUALITY), 80]
        )
        prnu_base64 = base64.b64encode(buffer).decode("utf-8")

        return {
            "prnu_var": round(prnu_var, 4),
            "prnu_heatmap_base64": f"data:image/jpeg;base64,{prnu_base64}",
        }

    except Exception as e:
        return {"prnu_var": 0.0, "prnu_heatmap_base64": ""}


def analyze_image(image_data: bytes | str, allow_screenshot: bool = False) -> dict:
    """Pipeline forense principal. Suporta Base64 (testes) e Bytes puros (API Multipart).
    Se allow_screenshot for False e detectar screenshot, aborta e pede confirmação."""
    try:
        # Resolve a compatibilidade retroativa para não quebrar seus scripts de teste
        if isinstance(image_data, str):
            image_bytes = base64.b64decode(image_data)
        else:
            image_bytes = image_data

        img = Image.open(io.BytesIO(image_bytes))
        img.verify()
        img = Image.open(io.BytesIO(image_bytes))
        width, height = img.size

        # Detecção de Screenshot (Sprint 12)
        is_screenshot, scr_reason, scr_metrics = analyze_screenshot(img)

        # Se for print (ou ruído zero físico) e o usuário não autorizou ainda
        if is_screenshot and not allow_screenshot:
            return {
                "fake_score": 0.0,
                "classification": "Incerto",
                "message": f"Pre-Check: Imagem é uma Captura de Tela ({scr_reason}). Precisa confirmar para continuar.",
                "is_screenshot": True,
                "requires_confirmation": True,
                "screenshot_reason": scr_reason,
            }

        # FASE 1: Metadados (Short-Circuit)
        has_camera_exif, has_ai_signature = extract_metadata_flags(img)

        # Se for IA assinada, retorna de cara
        if has_ai_signature:
            return {
                "fake_score": 0.99,
                "classification": "Provável IA",
                "message": "Assinatura de IA encontrada nos metadados.",
                "is_screenshot": False,
            }

        if is_screenshot:
            # Em prints, ELA é mais sensível (menos atrito na fórmula)
            ela_score, ela_base64 = simple_ela(img)
            ela_weight = min(1.0, ela_score)
        else:
            ela_score, ela_base64 = simple_ela(img)
            ela_weight = min(1.0, ela_score / 2.0)

        from concurrent.futures import ThreadPoolExecutor

        # FASE 2 & 3 Paralelizadas: Análises Físicas, ML e Clonagem
        img_for_physics = img
        if max(width, height) > MAX_IMAGE_DIMENSION:
            left = (width - MAX_IMAGE_DIMENSION) / 2
            top = (height - MAX_IMAGE_DIMENSION) / 2
            img_for_physics = img.crop(
                (left, top, left + MAX_IMAGE_DIMENSION, top + MAX_IMAGE_DIMENSION)
            )

        img_array_original = np.array(img_for_physics.convert("RGB"))
        hsv_array = np.array(img_for_physics.convert("HSV"))
        gray_original = np.mean(img_array_original, axis=2).astype(float)

        # Usar paralelismo para as análises demoradas
        with ThreadPoolExecutor(max_workers=6) as executor:
            future_cfa = executor.submit(analyze_cfa_artifacts, gray_original)
            future_beauty = executor.submit(detect_beauty_filter, hsv_array)
            future_ml = executor.submit(predict_image_ai, img)
            future_cmfd = executor.submit(analyze_cloning_cmfd, img)
            future_anatomy = executor.submit(analyze_anatomy, img)
            future_metadata = executor.submit(run_metadata_analysis, img)

            cfa_gradient = future_cfa.result()
            has_beauty_filter = future_beauty.result()
            raw_ml_score, is_ml_loaded = future_ml.result()
            cmfd_report = future_cmfd.result()
            anatomy_report = future_anatomy.result()
            metadata_report = future_metadata.result()

        # Extração de resultados das features paralelas
        cmfd_features = cmfd_report.raw_metrics.get("cloned_features", 0)
        worst_iris_error = anatomy_report.raw_metrics.get(
            "worst_iris_circularity_error_pct", 0
        )
        iris_symmetry_diff = anatomy_report.raw_metrics.get("iris_symmetry_diff_pct", 0)
        has_immunity_seal = metadata_report.raw_metrics.get("has_immunity_seal", False)
        effective_ml = min(raw_ml_score, 0.85)

        # FASE 2.1: FFT com Transformada de Hough (nova função com heatmap visual)
        fft_data = analyze_fft_with_hough(gray_original)
        fft_score = fft_data["fft_score"]
        fft_lines_count = fft_data["fft_lines_count"]
        fft_heatmap = fft_data["fft_heatmap_base64"]

        # FASE 2.2: PRNU com Variância e Heatmap (nova função)
        prnu_data = analyze_prnu_variance(gray_original)
        prnu_noise_var = prnu_data["prnu_var"]  # Sobrescreve o valor antigo
        prnu_heatmap = prnu_data["prnu_heatmap_base64"]

        brightness_var = float(np.var(img_array_original))
        entropia_approx = float(np.std(img_array_original))

        # FASE 4: Fusão de Dados e Limiares (RECALIBRADO para evitar Falsos Positivos)
        avg_brightness = float(np.mean(img_array_original))
        is_low_light = avg_brightness < 70.0

        var_score = min(1.0, brightness_var / 12000.0)
        entropy_score = min(1.0, entropia_approx / 110.0)

        # Limiares de ruído físico
        SAFE_PRNU = 8.0 if is_low_light else 12.0
        SAFE_CFA = 10.0 if is_low_light else 15.0

        # Porto Seguro EXTREMO (REFORÇADO)
        porto_seguro_real = False
        is_safe_ela = ela_score < 0.70

        if not is_screenshot:
            if has_camera_exif and is_safe_ela:
                porto_seguro_real = True
            elif prnu_noise_var > 8.0 and ela_score < 0.50:
                porto_seguro_real = True

        phase3_penalty = 0.0
        if not is_screenshot:
            if prnu_noise_var < 1.1:
                phase3_penalty += 0.20
            elif prnu_noise_var < 2.2:
                phase3_penalty += 0.10

        if ela_score > 0.80:  # Muito sensível a IA
            phase3_penalty += 0.20

        # SPRINT 11: Caça-Camaleão
        if (
            not is_screenshot
            and cfa_gradient < 3.0
            and ela_score >= 0.60
            and not has_camera_exif
        ):
            phase3_penalty += 0.25

        if entropia_approx < 50.0 and effective_ml > 0.65 and not has_beauty_filter:
            phase3_penalty += 0.10

        # Bônus por evidência de mundo real
        real_evidence_bonus = 0.15 if has_beauty_filter else 0.0
        if not is_screenshot and prnu_noise_var > 22.0:
            real_evidence_bonus += 0.15
        if has_camera_exif:
            real_evidence_bonus += 0.15

        if ela_score < 0.40:
            real_evidence_bonus += 0.10

        # ==========================================
        # SPRINT 10: SISTEMA DE DESQUALIFICAÇÃO (OUTLIERS)
        # ==========================================
        disqualified_tests = []
        fft_weight = 0.20
        var_weight = 0.10

        # Filtro de Consenso: ViT e ELA indicam Foto Real Sólida
        if is_ml_loaded and raw_ml_score < 0.35 and ela_score < 0.50:
            # FFT Surtando sozinho = Outlier de Falso Positivo (provável compressão WhatsApp/Baixa Luz)
            if fft_score > 0.60:
                fft_weight = 0.0
                disqualified_tests.append(
                    "Noise/FFT Specialist (Estatística Anômala Desqualificada pelo Consenso ELA+ViT)"
                )

            # Luminância Surtando sozinho, mas tem certificado físico = Outlier
            if var_score > 0.60 and has_camera_exif:
                var_weight = 0.0
                disqualified_tests.append(
                    "Luminance Variance (Desqualificado frente ao Certificado EXIF Original)"
                )

        # Zera os ruídos físicos se for Screenshot
        if is_screenshot:
            fft_weight = 0.0
            var_weight = 0.0
            disqualified_tests.append(
                "Noise/FFT Specialist (Desabilitado - Motivo: Print de Tela detectado)"
            )

        # Cálculo da base estatística com Pesos Dinâmicos Filtrados
        base_stat_score = (
            0.40 * ela_weight
            + fft_weight * fft_score
            + 0.15 * (1 - entropy_score)
            + var_weight * var_score
            + phase3_penalty
            - real_evidence_bonus
        )

        fake_score = base_stat_score

        if is_ml_loaded:
            is_high_conf_ml = raw_ml_score > 0.90
            is_suspicious_ela = ela_score > 0.80

            # REGRA DE PESO DINÂMICO:
            # Se o ELA é suspeito, confiamos mais no ML (mesmo com ruído físico)
            if is_suspicious_ela and is_high_conf_ml:
                ml_weight = 0.50 if has_camera_exif else 0.80
            elif ela_score < 0.45 and prnu_noise_var > 6.0:
                # Porto Seguro Real: Compressão orgânica e física coerente.
                # Reduzimos o peso do ML para evitar falsos positivos de ViT.
                ml_weight = 0.10 if has_camera_exif else 0.15
            elif ela_score < 0.50 and prnu_noise_var > 4.5:
                # Regra legada para compressão moderada
                ml_weight = 0.20
            elif raw_ml_score < 0.15 and ela_score >= 0.60:
                # SPRINT 11 FIX: ML errou feio (diz Real) mas ELA diz "zona vermelha moderada".
                # IA sofisticada enganou o ViT. Reduzimos peso do ML para que o ELA lidere.
                ml_weight = 0.15
            elif prnu_noise_var > 14.0:
                ml_weight = 0.25  # Proteção contra fotos granuladas reais
            elif has_camera_exif:
                ml_weight = 0.40
            elif is_high_conf_ml:
                ml_weight = 0.70
            else:
                ml_weight = 0.45

            # Fluxo Otimizado para Screenshot: ML + Anatomia governam
            if is_screenshot:
                ml_weight = min(0.90, ml_weight * 1.50)  # +50% no papel do ML

            fake_score = ml_weight * raw_ml_score + (1 - ml_weight) * base_stat_score

            # Caso especial: ML diz real, mas ELA diz IA gritante
            if raw_ml_score < 0.20 and ela_score >= 0.85:
                fake_score += 0.20

            # CAÇA-FANTASMA: Filtro de Ruído Sintético (Fake Film Grain de Midjourney/SD)
            # IA enche a imagem de ruído granulado (PRNU > 6.0) para parecer analógica e enganar o ViT.
            # Mas a IA não possui filtro Bayer físico, então o CFA continua liso (< 3.0).
            if prnu_noise_var > 6.0 and cfa_gradient < 3.0 and not has_camera_exif:
                porto_seguro_real = False  # Revoga o porto seguro falso
                fake_score = max(fake_score, 0.75)  # Puxa pro lado da IA

        # Aplicação final do Porto Seguro
        if porto_seguro_real:
            # CAP para fotos reais comprovadas pela física (força Fake Score para Real)
            fake_score = min(fake_score, 0.35)

        # SELO CRIPTOGRÁFICO DE IMUNIDADE (MakerNotes Apple/Sony/Nikon)
        # É a prova processual máxima de hardware real inalterado.
        if has_immunity_seal:
            fake_score = 0.05

        fake_score = min(1.0, max(0.0, fake_score))

        # ==========================================
        # FASE 3.1: REGRAS DE SUPRESSÃO (Anti Falsos Positivos)
        # ==========================================
        suppressed_signals = []
        image_resolution = width * height

        # 1. Regra da Baixa Resolução / Compressão de Rede Social
        if image_resolution < 800 * 800:
            ela_score = min(ela_score, 0.45)
            suppressed_signals.append(
                "ELA (Suprimido devido a baixa resolução da imagem)"
            )

        # 2. Regra do Filtro de Beleza / Pele Suavizada
        if has_beauty_filter:
            prnu_noise_var = max(prnu_noise_var, 4.0)
            suppressed_signals.append(
                "PRNU (Suprimido pois o filtro de beleza destruiu o ruído natural)"
            )

        # 3. Regra do Screenshot (Print de Tela)
        if is_screenshot:
            prnu_noise_var = 5.0
            cfa_gradient = 5.0
            fft_score = 0.0
            suppressed_signals.append(
                "Física de Lente (PRNU/CFA/FFT suprimidos pois é uma captura de tela)"
            )

        # ==========================================
        # FASE 3.2: MATRIZ 2D (Origem vs Integridade)
        # ==========================================

        # === EXECUTANDO AS NOVAS ANÁLISES (Fase 4) ===
        laplace_data = analyze_laplace_variance(gray_original)
        laplace_var = laplace_data["laplace_var"]
        laplace_anomaly_score = laplace_data["laplace_anomaly_score"]

        rotation_data = analyze_rotation_stress(gray_original)
        rotation_stress_score = rotation_data["rotation_stress_score"]

        # === REGRAS DE SUPRESSÃO DAS NOVAS FERRAMENTAS (Fase 4) ===
        # Rotation: Ignora se for print ou compactada
        if is_screenshot or image_resolution < 800 * 800:
            rotation_stress_score = 0.0
            suppressed_signals.append(
                "Rotation Stress (Suprimido por compactação/baixa resolução)"
            )

        # Laplace: Se tem ruído orgânico forte, perdoa (foto real)
        if prnu_noise_var > 5.0:
            laplace_anomaly_score = 0.0  # Ruído natural perdoa anomalias de borda
        # Fotos noturnas (ISO alto) podem ter bordas naturais suaves
        # Mas se tem pouco ruído E alta variância de borda = over-sharpening

        # EIXO 1: PLACAR DE ORIGEM (De onde veio? 0.0 = Câmera, 1.0 = IA)
        origem_prnu_score = max(0.0, min(1.0, (6.0 - prnu_noise_var) / 6.0))
        origem_cfa_score = max(0.0, min(1.0, (5.0 - cfa_gradient) / 5.0))

        # Matriz 2D atualizada com pesos suaves (Fase 4)
        source_score = (
            (effective_ml * 0.40)
            + (origem_prnu_score * 0.25)  # Reduzido de 0.30 para abrir espaço
            + (origem_cfa_score * 0.20)
            + (fft_score * 0.10)
            + (laplace_anomaly_score * 0.05)  # NOVO: peso leve (5%)
        )

        # Penalidades e Bônus na Origem
        if has_immunity_seal:
            source_score = 0.01

        if source_score > 0.65:
            classificacao_origem = "Gerada por IA"
        elif source_score < 0.35:
            classificacao_origem = "Câmera Real"
        else:
            classificacao_origem = "Origem Incerta"

        # EIXO 2: PLACAR DE INTEGRIDADE (Foi adulterada? 0.0 = Intacta, 1.0 = Manipulada)
        integridade_cmfd_score = min(1.0, cmfd_features / 15.0)

        # Matriz 2D atualizada com peso médio para Rotation (Fase 4)
        tampering_score = (
            (integridade_cmfd_score * 0.50)  # Reduzido de 0.60
            + (ela_score * 0.35)  # Reduzido de 0.40
            + (rotation_stress_score * 0.15)  # NOVO: peso médio (15%)
        )

        if tampering_score > 0.60 or cmfd_features > 15:
            classificacao_integridade = "Manipulada Digitalmente"
        elif tampering_score < 0.30:
            classificacao_integridade = "Intacta"
        else:
            classificacao_integridade = "Possível Edição Leve"

        # ==========================================
        # FASE 3.3: SINAIS DOMINANTES (O que mais gritou?)
        # ==========================================
        signals_dict = {
            "ViT_ML_Confianca": effective_ml,
            "Falta_de_Ruido_Sensor": origem_prnu_score,
            "Padrao_Bayer_Artificial": origem_cfa_score,
            "Geometria_FFT": fft_score,
            "Clonagem_Pixels_CMFD": integridade_cmfd_score,
            "Anomalia_Compressao_ELA": ela_score,
            "Anomalia_Biometrica": min(1.0, worst_iris_error / 25.0),
            # Novas ferramentas (Fase 4)
            "Laplace_Edge_Anomaly": laplace_anomaly_score,
            "Rotation_Stress": rotation_stress_score,
        }

        anomalias = {k: v for k, v in signals_dict.items() if v > 0.55}

        top_anomalias = sorted(
            anomalias.items(), key=lambda item: item[1], reverse=True
        )[:2]
        dominant_signals = [item[0] for item in top_anomalias]

        if not dominant_signals:
            if source_score < 0.35 and tampering_score < 0.30:
                dominant_signals = [
                    "Consistencia_Fisica_Natural",
                    "Padrao_Compressao_Organico",
                ]
            else:
                dominant_signals = ["Nenhum_Sinal_Extremo"]

        # ==========================================
        # FASE 5: ÁRVORE HIERÁRQUICA DE VEREDITO (SPRINT 9)
        # ==========================================

        # TIER 2 (Conjunto Relativo - Base)
        classification = (
            "Provável IA"
            if fake_score > 0.55
            else "Provável real"
            if fake_score < 0.42
            else "Incerto"
        )
        absolute_trigger = None

        # TIER 1 (Regras Absolutas Imutáveis - Sobrescrevem o Tier 2)

        # 1. Imunidade de Hardware (Maior nível processual de Realidade)
        if has_immunity_seal:
            classification = "Real (Autenticidade de Hardware)"
            absolute_trigger = "immunity"

        # 2. Fraude Humana (Maior nível de adulteração de pixels reais)
        if cmfd_features > 10:
            if classification == "Provável IA":
                classification = "IA (Com Edição de Photoshop)"
            elif (
                classification == "Provável real"
                or classification == "Real (Autenticidade de Hardware)"
            ):
                classification = "Real (Com Edição de Photoshop)"
            else:
                classification = "Manipulação Humana (Photoshop)"

            fake_score = max(fake_score, 0.70)
            absolute_trigger = "cmfd"
        elif cmfd_features > 4:
            if classification == "Provável real":
                classification = "Provável real (Possível Edição Leve)"

        # 3. Anomalia Biológica Generativa (Maior nível de alucinação estrutural de IA)
        if worst_iris_error > 35.0 or iris_symmetry_diff > 40.0:
            classification = "IA (Aberrações Biológicas)"
            fake_score = max(fake_score, 0.95)
            absolute_trigger = "anatomy"

        return {
            "received_size": f"{width}x{height}",
            "prnu_var": round(prnu_noise_var, 4),
            "cfa_grad": round(cfa_gradient, 2),
            "ela_score": round(ela_score, 2),
            "cmfd_features": cmfd_features,
            "anatomy_score": round(max(worst_iris_error, iris_symmetry_diff) / 100.0, 4),
            "global_symmetry_diff_pct": round(
                anatomy_report.raw_metrics.get("global_symmetry_diff_pct", 0.0), 2
            ),
            "iris_symmetry_diff_pct": round(iris_symmetry_diff, 2),
            "worst_iris_circularity_error_pct": round(worst_iris_error, 2),
            "ml_score": round(raw_ml_score, 4) if is_ml_loaded else 0.0,
            "ml_human_prob": round(1.0 - raw_ml_score, 4) if is_ml_loaded else 0.0,
            "fft_score": round(fft_score, 4),
            "has_camera_exif": has_camera_exif,
            "has_ai_signature": has_ai_signature,
            "has_immunity_seal": has_immunity_seal,
            "found_tags": metadata_report.raw_metrics.get("found_tags", []),
            "camera_info": metadata_report.raw_metrics.get("camera_info", {}),
            "fake_score": round(fake_score, 4),
            "classification": classification,
            "absolute_trigger": absolute_trigger,  # Usado pelo CrewAI Supervisor
            "is_forced": False,  # Removido o threshold estrito anterior, a hierarquia atua.
            "disqualified_tests": disqualified_tests,  # Sprint 10
            "is_screenshot": is_screenshot,
            "requires_confirmation": False,
            "screenshot_reason": scr_reason if is_screenshot else "",
            "message": "Análise otimizada aplicada por detecção de print de tela."
            if is_screenshot
            else "",
            "ela_heatmap_full": f"data:image/jpeg;base64,{ela_base64}"
            if ela_base64
            else "",
            # Novos heatmaps visuais (Fase 2)
            "fft_heatmap": fft_heatmap if fft_heatmap else "",
            "fft_lines_count": fft_lines_count,
            "prnu_heatmap": prnu_heatmap if prnu_heatmap else "",
            # Fase 3: Matriz 2D e Sinais Dominantes
            "source_score": round(source_score, 4),
            "classificacao_origem": classificacao_origem,
            "tampering_score": round(tampering_score, 4),
            "classificacao_integridade": classificacao_integridade,
            "dominant_signals": dominant_signals,
            "suppressed_signals": suppressed_signals,
            # Fase 4: Novas ferramentas (Laplace + Rotation)
            "laplace_var": laplace_var,
            "laplace_anomaly_score": laplace_anomaly_score,
            "rotation_stress_score": rotation_stress_score,
        }
    except Exception as e:
        raise ValueError("Erro no processamento forense da imagem.") from e
