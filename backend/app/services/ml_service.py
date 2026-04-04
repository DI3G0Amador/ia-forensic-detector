import logging
import os
import torch
from transformers import pipeline
from PIL import Image

logger = logging.getLogger(__name__)

# Instância global do pipeline para carregar o modelo 1 única vez na memória
ml_pipeline = None

def get_optimal_device() -> str | int:
    """Detecta o melhor hardware acelerador disponível (CUDA, MPS ou CPU)."""
    if torch.cuda.is_available():
        return 0  # GPU Nvidia principal
    elif torch.backends.mps.is_available():
        return "mps"  # Apple Silicon GPU
    return -1  # CPU Fallback

def init_ml_model():
    """
    Inicializa o modelo ViT para detecção de AI.
    Deve ser chamado no evento `lifespan` do FastAPI.
    """
    global ml_pipeline
    with open("ml_init.log", "a") as f:
        f.write("INICIANDO INIT_ML_MODEL\n")
    logger.info("Carregando o modelo de Machine Learning (ViT)... ISSO PODE DEMORAR ALGUNS MINUTOS NO 1º BOOT")
    
    try:
        device = get_optimal_device()
        custom_model_dir = "./meu_modelo_forense_v1"
        
        if os.path.exists(custom_model_dir):
            model_path_to_load = custom_model_dir
            logger.info("OBA! Carregando o Motor ViT treinado localmente (Fase 4)...")
        else:
            model_path_to_load = "umm-maybe/AI-image-detector"
            logger.info(f"Modelo local não encontrado ainda. Usando o original da nuvem: {model_path_to_load}")

        # Configurações de otimização de pipeline
        pipeline_kwargs = {
            "task": "image-classification",
            "model": model_path_to_load,
            "device": device
        }

        # Se estiver usando CUDA ou MPS, carrega em float16 para economizar VRAM sem perder precisão
        if device != -1:
            pipeline_kwargs["torch_dtype"] = torch.float16
            logger.info(f"Otimização ativada: Carregando modelo em float16 no dispositivo {device}")

        ml_pipeline = pipeline(**pipeline_kwargs)
        with open("ml_init.log", "a") as f:
            f.write("MODELO CARREGADO COM SUCESSO\n")
        logger.info("Modelo de Machine Learning ViT carregado com sucesso!")
        
    except Exception as e:
        import traceback
        with open("ml_init.log", "a") as f:
            f.write(f"ERRO DE STARTUP ML: {e}\n{traceback.format_exc()}\n")
        logger.error(f"Erro crítico ao carregar o modelo ML: {e}")
        ml_pipeline = None

def predict_image_ai(image: Image.Image) -> tuple[float, bool]:
    """
    Realiza a inferência da imagem usando o modelo pré-treinado carregado.
    Retorna (probability_of_fake, model_loaded).
    """
    if ml_pipeline is None:
        logger.warning("Pipeline de ML não está carregado. Retornando score 0.0.")
        return 0.0, False
        
    try:
        # A conversão RGB garante que imagens RGBA (PNGs transparentes) não quebrem o ViT
        image_rgb = image.convert('RGB')
        
        # O pipeline do Transformers cuida do resize, center crop e normalização (Feature Extraction)
        results = ml_pipeline(image_rgb)
        
        fake_prob = 0.0
        human_prob = 0.0
        
        # Parser robusto para garantir a captura correta da probabilidade
        for res in results:
            label = res.get('label', '').lower()
            score = res.get('score', 0.0)
            
            if 'artificial' in label or 'fake' in label:
                fake_prob = score
            elif 'human' in label or 'real' in label:
                human_prob = score
                
        # Se por acaso o pipeline retornar apenas a classe dominante e ela for "human"
        if fake_prob == 0.0 and human_prob > 0.0:
            fake_prob = max(0.0, 1.0 - human_prob)
                
        return float(fake_prob), True
        
    except Exception as e:
        logger.error(f"Erro durante a predição ML: {e}")
        return 0.0, False