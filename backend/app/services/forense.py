import base64
import io
import numpy as np
import numpy.fft as fft
from PIL import Image, ImageChops
from scipy.ndimage import gaussian_filter
from .ml_service import predict_image_ai

# RESUMO DAS MUDANÇAS:
# 1. Porto Seguro Real: Implementado veto extremo. Se PRNU_var > 4.5, CFA_gradient > 9.0 ou houver
#    EXIF de câmera, a imagem é cravada como "Provável real" (fake_score < 0.30), atropelando o ML.
# 2. Heurística Conservadora ML: O peso do Machine Learning só supera 30% se o score for altíssimo
#    (> 0.75) E a análise forense de artefatos ELA confirmar severamente (> 0.65).
# 3. Melhoria PRNU: O sigma do gaussian_filter subiu de 2 para 4. Isso ignora bordas grossas 
#    de pós-processamento de celular (sharpening moderno) e foca apenas no ruído microscópico de silício.
# 4. Detecção "Beauty Filter": Implementamos detect_beauty_filter usando conversão rápida para HSV (Pillow).
#    Se detectamos tons de pele e a variância é hiperbaixa, aplicamos um bônus "real_evidence" para
#    perdoar a falta de entropia visual causada por algoritmos de embelezamento de celular.
# 5. Clamping Cíclico e Penalidades: ML clipado no máximo em 0.82 internamente. Penalidade extra 
#    no `phase3_penalty` se a entropia geral for muito baixa (< 55) e não houver filtro de beleza.

# Limite máximo de dimensão de imagem (pixels no lado maior)
# Imagens maiores serão redimensionadas proporcionalmente para evitar OOM
MAX_IMAGE_DIMENSION = 4096

def simple_ela(img: Image.Image) -> tuple[float, str]:
    """
    Calcula uma estimativa simples de Error Level Analysis (ELA).
    Salva a imagem em JPEG com qualidade 95, reabre e calcula a diferença
    absoluta média com a imagem original.
    Também converte a imagem de diferença para base64 com contraste ajustado
    (áreas em vermelho vivo) para servir de heatmap de manipulação.
    """
    try:
        # Garante imagem em RGB
        img_rgb = img.convert('RGB')
        
        # Salva em memória como JPEG qualidade 95
        temp_io = io.BytesIO()
        img_rgb.save(temp_io, format='JPEG', quality=95)
        temp_io.seek(0)
        
        # Abre novamente a imagem comprimida
        img_compressed = Image.open(temp_io)
        
        # Calcula a diferença absoluta
        diff = ImageChops.difference(img_rgb, img_compressed)
        
        # Converte para array numpy e extrai a média da diferença para o analítico
        diff_array = np.array(diff)
        ela_score = float(np.mean(diff_array))

        # Aumente contraste para visualização: vermelho para áreas manipuladas
        # Como as diferenças costumam ser baixas (pixels escuros), escalamos o máximo para 255.
        extrema = diff.getextrema()
        max_diff = max([ex[1] for ex in extrema])
        scale = 255.0 / max_diff if max_diff != 0 else 1
        
        # Converte a diferença escalada para escala de cinza (intensidade da alteração)
        diff_scaled = diff.point(lambda i: i * scale).convert('L')
        
        # Cria uma imagem RGB, botando a intensidade apenas no canal Vermelho (R)
        zero = Image.new('L', diff_scaled.size, 0)
        diff_heatmap = Image.merge('RGB', (diff_scaled, zero, zero))
        
        ela_io = io.BytesIO()
        diff_heatmap.save(ela_io, format='JPEG', quality=85)
        ela_base64 = base64.b64encode(ela_io.getvalue()).decode('utf-8')
        
        return ela_score, ela_base64
    except Exception:
        return 0.0, ""

def extract_metadata_flags(img: Image.Image) -> tuple[bool, bool]:
    """Extrai informações invisíveis EXIF/XMP para buscar rastros ou ausências."""
    # 1. Verifica se tem exif de câmera real
    has_camera_exif = False
    # 2. Verifica assinatura de software gerador
    has_ai_signature = False
    
    try:
        exif = img.getexif()
        if exif:
            # Tags comuns de câmera física (Setup de lente, ISO, Exposição)
            camera_tags = [33434, 33437, 34855, 37377, 37378, 37386] 
            for tag in camera_tags:
                if tag in exif:
                    has_camera_exif = True
                    break
                    
            # 305 = Software
            software = exif.get(305, "").lower()
            if any(ai_name in software for ai_name in ["midjourney", "dall-e", "stable diffusion", "ai generated"]):
                has_ai_signature = True
                
        # Procura C2PA / XMP nas info brutas
        info_str = str(img.info).lower()
        if "ai-generated" in info_str or "c2pa" in info_str:
             has_ai_signature = True
             
    except Exception:
        pass
        
    return has_camera_exif, has_ai_signature

def analyze_noise_prnu(img_array: np.ndarray) -> float:
    """Isola a alta frequência para checar a variância do ruído de silício da câmera."""
    gray = np.mean(img_array, axis=2)
    # Suaviza a imagem para pegar a "estrutura"
    # Aumentado o sigma (2 -> 4) para separar melhor os sharpening models dos smartphones, restando apenas ruído bruto
    smoothed = gaussian_filter(gray, sigma=4)
    # Subtrai a estrutura para sobrar apenas o "Resíduo / Ruído Escuro"
    noise_residual = gray - smoothed
    
    noise_var = np.var(noise_residual)
    return float(noise_var)

def analyze_cfa_artifacts(img_array: np.ndarray) -> float:
    """Checa se a matriz de cores pixels vizinhos 2x2 foi criada por um filtro Bayer interpolado."""
    gray = np.mean(img_array, axis=2)
    # Pega blocos 2x2 vizinhos e verifica a diferença diagonal cruzada
    # Em Demosaicing verdadeiro (câmera), a variação tem uma inércia matemática específica
    diff_h = np.abs(gray[:, :-1] - gray[:, 1:])
    diff_v = np.abs(gray[:-1, :] - gray[1:, :])
    
    # A IA geralmente tem gradientes perfeitamente suaves
    avg_grad = (np.mean(diff_h) + np.mean(diff_v)) / 2.0
    return float(avg_grad)

def detect_beauty_filter(img_array: np.ndarray, pil_img: Image.Image) -> bool:
    """
    Detecta indícios de "skin smoothing" / Beauty Filter muito comum em celulares.
    Busca por áreas de tons de pele via espaço de cor HSV. Se encontrar uma variação
    estatística (variância/entropia local) irrealisticamente baixa nessas áreas, aciona a flag.
    """
    try:
        # Usamos o Pillow para conversão HSV pois é muito rápido em C
        hsv_img = pil_img.convert('HSV')
        hsv_array = np.array(hsv_img)
        
        # H (0-255 mapped to 0-360), S (0-255), V (0-255)
        H, S, V = hsv_array[:,:,0], hsv_array[:,:,1], hsv_array[:,:,2]
        
        # Filtro empírico para tons de pele comuns em fotos naturais:
        # H próximo das cores vermelhas/laranjas/amarelas.
        # Saturação intermediária e brilho perceptível.
        skin_mask = ((H < 35) | (H > 240)) & (S > 25) & (S < 150) & (V > 100)
        
        skin_pixels = np.sum(skin_mask)
        total_pixels = img_array.shape[0] * img_array.shape[1]
        
        # Só avalia se pelo menos 1% da foto for composta por "pele"
        if skin_pixels > (total_pixels * 0.01):
            gray = np.mean(img_array, axis=2)
            skin_gray = gray[skin_mask]
            skin_variance = np.var(skin_gray)
            
            # Variância muito baixa em áreas de pele indica pós-processamento pesado de câmera
            # Se for < 150, é pele lisa demais (artificial, mas originada de câmera real)
            if skin_variance < 150.0:
                return True
    except Exception:
        pass
    return False

def analyze_image(img_base64: str) -> dict:
    """
    Realiza a análise forense de uma imagem recebida em formato base64.
    """
    try:
        # Tenta decodificar a string de base64 em bytes
        image_bytes = base64.b64decode(img_base64)
        
        # Tenta abrir os bytes como uma imagem suportada pelo Pillow
        img = Image.open(io.BytesIO(image_bytes))
        img.verify() 
        
        # Reabre após o verify
        img = Image.open(io.BytesIO(image_bytes))
        width, height = img.size
        
        # --- Fase 1: Extração Rápida de Metadados (Short-Circuit) na Imagem Original ---
        has_camera_exif, has_ai_signature = extract_metadata_flags(img)
        
        # FAST-PATH: Avaliação de Curto-Circuito (Short-Circuit)
        if has_ai_signature:
            return {
                "received_size": f"{width}x{height}",
                "brightness_avg": 0.0,
                "brightness_var": 0.0,
                "ela_score": 0.0,
                "entropy_approx": 0.0,
                "fft_score": 0.0,
                "ml_score": 0.0,
                "fake_score": 0.99,
                "classification": "Provável IA",
                "ela_heatmap_base64": "",
                "ela_heatmap_full": "",
                "message": "Detecção Imediata: Assinatura de software de IA encontrada nos metadados (Short-Circuit)."
            }
            
        # --- Fase 1.5: ELA e Recompressão na Imagem Original ---
        ela_score, ela_base64 = simple_ela(img)
        
        quantization_penalty = 0.0
        if img.format == 'JPEG':
            quant = img.info.get('quantization')
            if quant:
                # Se as tabelas existirem, a quantização nos diz se foi possivelmente manipulada 
                quantization_penalty = 0.05
        
        # --- Fase 2: Redimensionamento de Segurança (Prevenção de OOM) ---
        if max(width, height) > MAX_IMAGE_DIMENSION:
            ratio = MAX_IMAGE_DIMENSION / max(width, height)
            new_w = int(width * ratio)
            new_h = int(height * ratio)
            img = img.resize((new_w, new_h), Image.LANCZOS)
        
        # Converte a imagem para array rgb usando numpy
        img_array = np.array(img.convert('RGB'))
        
        # --- Fase 3: PRNU Noise, CFA Artifacts e Detecção de Embelezamento ---
        prnu_noise_var = analyze_noise_prnu(img_array)
        cfa_gradient = analyze_cfa_artifacts(img_array)
        has_beauty_filter = detect_beauty_filter(img_array, img)

        # --- Análise via FFT (Fast Fourier Transform) ---
        gray = np.mean(img_array, axis=2).astype(float)
        f = fft.fft2(gray)
        fshift = fft.fftshift(f)
        magnitude_spectrum = 20 * np.log(np.abs(fshift) + 1e-10)
        
        h, w = magnitude_spectrum.shape
        center_h, center_w = h // 2, w // 2
        
        slice_h = min(50, center_h)
        slice_w = min(50, center_w)
        center_region = magnitude_spectrum[center_h-slice_h:center_h+slice_h, center_w-slice_w:center_w+slice_w]
        
        border_region = magnitude_spectrum.mean()  
        fft_score = max(0.0, min(1.0, (np.mean(center_region) - border_region) / 100.0))
        
        # --- Outras Métricas ---
        brightness_avg = float(np.mean(img_array))
        brightness_var = float(np.var(img_array))
        entropia_approx = float(np.std(img_array))

        # --- Machine Learning (ViT Inference) ---
        raw_ml_score, is_ml_loaded = predict_image_ai(img)
        # Clamping agressivo: limitamos a 0.82 no máximo para combater o viés do ViT sobre fundos limpos modernos
        effective_ml = min(raw_ml_score, 0.82)

        # --- Formulação de Pesos ---
        var_score = min(1.0, brightness_var / 10000.0)  
        ela_weight = min(1.0, ela_score / 2.0)  
        entropy_score = min(1.0, entropia_approx / 100.0)  
        
        # === VETO FORTE: "Porto Seguro Real" ===
        # Ajustado após testes: Valores de PRNU e CFA são naturalmente maiores em imagens nítidas.
        # Elevamos o sarrafo para o veto e exigimos houver de fato o EXIF para ser "Porto Seguro" total.
        SAFE_PRNU = 50.0  # Antes 4.5 (muito baixo)
        SAFE_CFA = 12.0   # Antes 9.0
        
        # Porto Seguro agora é mais criterioso: Precisa ter EXIF e pelo menos um indício físico forte
        porto_seguro_real = has_camera_exif and (prnu_noise_var > SAFE_PRNU or cfa_gradient > SAFE_CFA)
        
        # === PENALIDADES (Sintomas Comuns de IA) ===
        phase3_penalty = 0.0
        # Ruído baixo impossível de atingir sem processamento matemático (IA costuma ser muito "limpa" localmente)
        if prnu_noise_var < 5.0: 
            phase3_penalty += 0.15
        
        # Omitiu metadados de câmera ao salvar o JPEG (muito comum em Fakes limpos)
        if not has_camera_exif and img.format == 'JPEG': 
            phase3_penalty += 0.05
            
        # Fundos de textura lavada (baixa entropia) com ML alarmante, assumido como falso caso não haja o filtro de beleza atípico.
        if entropia_approx < 55.0 and effective_ml > 0.70 and not has_beauty_filter:
            phase3_penalty += 0.10
        
        # === BÔNUS DE PROTEÇÃO GERAL (Evidência Física Menor) ===
        real_evidence_bonus = 0.0
        if has_beauty_filter:
            real_evidence_bonus += 0.15 
        
        # Se os indícios físicos são fortes (mesmo sem EXIF), damos um bônus de "realidade"
        if prnu_noise_var > 100.0:
            real_evidence_bonus += 0.10

        # --- Matemática de Fusão Conservadora ---
        # Aumentamos o peso das estatísticas e reduzimos o ML para 15% no caminho padrão
        base_stat_score = 0.40 * ela_weight + 0.30 * fft_score + 0.15 * (1 - entropy_score) + 0.15 * var_score + quantization_penalty + phase3_penalty - real_evidence_bonus
        fake_score = base_stat_score
        
        if is_ml_loaded:
            # Novo critério estrito: ML e ELA precisam concordar para o ML dominar
            if effective_ml > 0.78 and ela_score > 0.70:
                fake_score = 0.80 * effective_ml + 0.15 * ela_weight + 0.05 * fft_score + phase3_penalty - real_evidence_bonus
            else:
                # Comportamento padrão: Pesos Estatísticos dominam (85%) o ML (15%)
                dampened_ml = effective_ml * 0.15
                fake_score = 0.85 * base_stat_score + dampened_ml
                
            if effective_ml < 0.20 and (ela_score >= 0.80 or prnu_noise_var < 2.0):
                fake_score += 0.15

        # === INTERVENÇÃO FINAL: PORTO SEGURO ===
        if porto_seguro_real:
            fake_score = min(fake_score, 0.22)
            
        # Clamp Limits Finais Definitivos
        fake_score = min(1.0, max(0.0, fake_score))
        
        # Limiares textuais recuados para minimizar difamação injusta de fotos de pessoas reais
        # Aumentamos o limite para "Provável IA" para 0.60
        classification = "Provável IA" if fake_score > 0.60 else "Provável real" if fake_score < 0.38 else "Incerto"
        
        return {
            "received_size": f"{width}x{height}",
            "brightness_avg": round(brightness_avg, 2),
            "brightness_var": round(brightness_var, 2),
            "ela_score": round(ela_score, 2),
            "entropy_approx": round(entropia_approx, 2),
            "fft_score": round(fft_score, 4),
            "ml_score": round(raw_ml_score, 4) if is_ml_loaded else 0.0, # Retorna o predict cru verdadeiro para análise visual
            "fake_score": round(fake_score, 4),
            "classification": classification,
            "ela_heatmap_base64": ela_base64,
            "ela_heatmap_full": f"data:image/jpeg;base64,{ela_base64}" if ela_base64 else "",
            "message": "Análise forense da imagem concluída"
        }
    except Exception as e:
        raise ValueError("A string base64 fornecida não é uma imagem válida ou está corrompida.") from e
