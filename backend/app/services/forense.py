import base64
import io
import numpy as np
import numpy.fft as fft
import pywt  # Necessário instalar: pip install PyWavelets
from PIL import Image, ImageChops
from scipy.ndimage import gaussian_filter
from .ml_service import predict_image_ai

# Limite máximo de dimensão para as análises matemáticas pesadas (evitar OOM)
MAX_IMAGE_DIMENSION = 4096

def simple_ela(img: Image.Image) -> tuple[float, str]:
    """Calcula Error Level Analysis (ELA) e gera um heatmap base64."""
    try:
        img_rgb = img.convert('RGB')
        
        temp_io = io.BytesIO()
        img_rgb.save(temp_io, format='JPEG', quality=95)
        temp_io.seek(0)
        img_compressed = Image.open(temp_io)
        
        diff = ImageChops.difference(img_rgb, img_compressed)
        diff_array = np.array(diff)
        ela_score = float(np.mean(diff_array))

        # Usa o percentil 99.5 para evitar que outliers estraguem a escala visual
        diff_gray = np.mean(diff_array, axis=2)
        p99 = np.percentile(diff_gray, 99.5)
        scale = 255.0 / p99 if p99 > 0 else 1
        
        diff_scaled = diff.point(lambda i: min(255, i * scale)).convert('L')
        zero = Image.new('L', diff_scaled.size, 0)
        diff_heatmap = Image.merge('RGB', (diff_scaled, zero, zero))
        
        ela_io = io.BytesIO()
        diff_heatmap.save(ela_io, format='JPEG', quality=85)
        ela_base64 = base64.b64encode(ela_io.getvalue()).decode('utf-8')
        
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
            camera_tags = [33434, 33437, 34855, 37377, 37378, 37386] 
            if any(tag in exif for tag in camera_tags):
                has_camera_exif = True
                    
            software = exif.get(305, "").lower()
            if any(ai in software for ai in ["midjourney", "dall-e", "stable diffusion", "ai generated"]):
                has_ai_signature = True
                
        info_str = str(img.info).lower()
        if "ai-generated" in info_str or "c2pa" in info_str:
             has_ai_signature = True
             
    except Exception:
        pass
        
    return has_camera_exif, has_ai_signature

def analyze_noise_prnu(img_array: np.ndarray) -> float:
    """
    Isola o ruído de alta frequência (PRNU) usando Transformada Wavelet (DWT).
    Ignora as estruturas da imagem para focar apenas no ruído do silício do sensor.
    """
    gray = np.mean(img_array, axis=2)
    
    try:
        # Decomposição em 1 nível usando filtro Daubechies 4
        coeffs = pywt.dwt2(gray, 'db4')
        cA, (cH, cV, cD) = coeffs
        
        # Zera a aproximação (cA) para destruir a estrutura da imagem
        cA_zero = np.zeros_like(cA)
        
        # Reconstrói a imagem apenas com os detalhes/ruídos
        noise_residual = pywt.idwt2((cA_zero, (cH, cV, cD)), 'db4')
        
        return float(np.var(noise_residual))
        
    except Exception:
        # Fallback de segurança usando filtro Gaussiano caso pywt falhe
        smoothed = gaussian_filter(gray, sigma=4)
        noise_residual = gray - smoothed
        return float(np.var(noise_residual))

def analyze_cfa_artifacts(img_array: np.ndarray) -> float:
    """Verifica a consistência da matriz do Filtro de Cor Bayer interpolado."""
    gray = np.mean(img_array, axis=2)
    diff_h = np.abs(gray[:, :-1] - gray[:, 1:])
    diff_v = np.abs(gray[:-1, :] - gray[1:, :])
    return float((np.mean(diff_h) + np.mean(diff_v)) / 2.0)

def detect_beauty_filter(hsv_array: np.ndarray) -> bool:
    """Detecta variância atipicamente baixa em áreas que correspondem a tons de pele."""
    try:
        H, S, V = hsv_array[:,:,0], hsv_array[:,:,1], hsv_array[:,:,2]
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

def analyze_image(image_data: bytes | str) -> dict:
    """Pipeline forense principal. Suporta Base64 (testes) e Bytes puros (API Multipart)."""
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
        
        # FASE 1: Metadados (Short-Circuit)
        has_camera_exif, has_ai_signature = extract_metadata_flags(img)
        
        if has_ai_signature:
            return {"fake_score": 0.99, "classification": "Provável IA", "message": "Assinatura de IA encontrada nos metadados."}
            
        ela_score, ela_base64 = simple_ela(img)
        
        # FASE 2: Análises Físicas em Resolução Original ou Crop de Segurança
        img_for_physics = img
        if max(width, height) > MAX_IMAGE_DIMENSION:
            left = (width - MAX_IMAGE_DIMENSION) / 2
            top = (height - MAX_IMAGE_DIMENSION) / 2
            img_for_physics = img.crop((left, top, left + MAX_IMAGE_DIMENSION, top + MAX_IMAGE_DIMENSION))
        
        img_array_original = np.array(img_for_physics.convert('RGB'))
        hsv_array = np.array(img_for_physics.convert('HSV'))
        
        prnu_noise_var = analyze_noise_prnu(img_array_original)
        cfa_gradient = analyze_cfa_artifacts(img_array_original)
        has_beauty_filter = detect_beauty_filter(hsv_array)

        # FFT
        gray_original = np.mean(img_array_original, axis=2).astype(float)
        f = fft.fft2(gray_original)
        fshift = fft.fftshift(f)
        magnitude_spectrum = 20 * np.log(np.abs(fshift) + 1e-10)
        
        h, w = magnitude_spectrum.shape
        center_region = magnitude_spectrum[h//2 - 50 : h//2 + 50, w//2 - 50 : w//2 + 50]
        border_region = magnitude_spectrum.mean()  
        fft_score = max(0.0, min(1.0, (np.mean(center_region) - border_region) / 100.0))
        
        brightness_var = float(np.var(img_array_original))
        entropia_approx = float(np.std(img_array_original))

        # FASE 3: Machine Learning (Passagem Direta)
        raw_ml_score, is_ml_loaded = predict_image_ai(img)
        # FASE 3: Machine Learning (Passagem Direta)
        raw_ml_score, is_ml_loaded = predict_image_ai(img)
        effective_ml = min(raw_ml_score, 0.85)

        # FASE 4: Fusão de Dados e Limiares (RECALIBRADO para evitar Falsos Positivos)
        avg_brightness = float(np.mean(img_array_original))
        is_low_light = avg_brightness < 70.0
        
        var_score = min(1.0, brightness_var / 12000.0)  
        ela_weight = min(1.0, ela_score / 2.0)  # Revertido para /2.0 (Equilíbrio melhor)
        entropy_score = min(1.0, entropia_approx / 110.0)  
        
        # Limiares de ruído físico
        SAFE_PRNU = 8.0 if is_low_light else 12.0 
        SAFE_CFA = 10.0 if is_low_light else 15.0
        
        # Porto Seguro EXTREMO (REFORÇADO)
        # Se tem EXIF ou ruído PRNU alto (típico de câmera real), é real.
        # REGRA CRÍTICA: ELA Alto (> 0.80) invalida o Porto Seguro (IA que tenta emular ruído)
        porto_seguro_real = False
        is_safe_ela = ela_score < 0.70
        
        if has_camera_exif and is_safe_ela:
            if prnu_noise_var > SAFE_PRNU or cfa_gradient > SAFE_CFA or ela_score < 0.55:
                porto_seguro_real = True
        elif prnu_noise_var > 16.0 and is_safe_ela: 
            # Sem EXIF, ruído PRNU alto só é seguro se a compressão for orgânica (ELA baixo)
            porto_seguro_real = True

        phase3_penalty = 0.0
        if prnu_noise_var < 1.1:  
            phase3_penalty += 0.20
        elif prnu_noise_var < 2.2:
            phase3_penalty += 0.10
            
        if ela_score > 0.80: # Muito sensível a IA
            phase3_penalty += 0.20
            
        if entropia_approx < 50.0 and effective_ml > 0.65 and not has_beauty_filter:
            phase3_penalty += 0.10
        
        # Bônus por evidência de mundo real
        real_evidence_bonus = 0.15 if has_beauty_filter else 0.0
        if prnu_noise_var > 22.0:  
            real_evidence_bonus += 0.15
        if has_camera_exif:
            real_evidence_bonus += 0.15 
            
        if ela_score < 0.40:
            real_evidence_bonus += 0.10

        # Cálculo da base estatística
        base_stat_score = (0.40 * ela_weight + 
                          0.20 * fft_score + 
                          0.15 * (1 - entropy_score) + 
                          0.10 * var_score + 
                          phase3_penalty - 
                          real_evidence_bonus)
        
        fake_score = base_stat_score
        
        if is_ml_loaded:
            is_high_conf_ml = raw_ml_score > 0.90
            is_suspicious_ela = ela_score > 0.80
            
            # REGRA DE PESO DINÂMICO: 
            # Se o ELA é suspeito, confiamos mais no ML (mesmo com ruído físico)
            if is_suspicious_ela and is_high_conf_ml:
                ml_weight = 0.50 if has_camera_exif else 0.80
            elif prnu_noise_var > 14.0:
                ml_weight = 0.25 # Proteção contra fotos granuladas reais
            elif has_camera_exif:
                ml_weight = 0.40
            elif is_high_conf_ml:
                ml_weight = 0.70
            else:
                ml_weight = 0.45

            fake_score = ml_weight * raw_ml_score + (1 - ml_weight) * base_stat_score

            # Caso especial: ML diz real, mas ELA diz IA gritante
            if raw_ml_score < 0.20 and ela_score >= 0.95:
                fake_score += 0.15

        # Aplicação final do Porto Seguro
        if porto_seguro_real:
            # CAP para fotos reais comprovadas pela física
            fake_score = min(fake_score, 0.45)
            if prnu_noise_var > 20.0:
                fake_score = min(fake_score, 0.35)
            
        fake_score = min(1.0, max(0.0, fake_score))
        
        # Classificação final equilibrada
        classification = "Provável IA" if fake_score > 0.55 else "Provável real" if fake_score < 0.42 else "Incerto"
        
        return {
            "received_size": f"{width}x{height}",
            "prnu_var": round(prnu_noise_var, 4), 
            "cfa_grad": round(cfa_gradient, 2), 
            "ela_score": round(ela_score, 2),
            "ml_score": round(raw_ml_score, 4) if is_ml_loaded else 0.0,
            "fake_score": round(fake_score, 4),
            "classification": classification,
            "ela_heatmap_full": f"data:image/jpeg;base64,{ela_base64}" if ela_base64 else "",
        }
    except Exception as e:
        raise ValueError("Erro no processamento forense da imagem.") from e