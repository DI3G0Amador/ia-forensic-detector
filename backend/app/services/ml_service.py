import logging
import torch
from transformers import pipeline
from PIL import Image

logger = logging.getLogger(__name__)

# Instância global do pipeline para carregar o modelo 1 única vez na memória
ml_pipeline = None

def init_ml_model():
    """
    Inicializa o modelo ViT para detecção de AI.
    Deve ser chamado no evento `lifespan` do FastAPI para carregar as 
    pesos do modelo apenas uma vez na inicialização.
    """
    global ml_pipeline
    logger.info("Carregando o modelo de Machine Learning (ViT)... ISSO PODE DEMORAR ALGUNS MINUTOS NO 1º BOOT")
    try:
        # Tenta usar a GPU (CUDA) se disponível, senão usa a CPU
        device = 0 if torch.cuda.is_available() else -1
        
        import os
        custom_model_dir = "./meu_modelo_forense_v1"
        
        if os.path.exists(custom_model_dir):
            model_path_to_load = custom_model_dir
            logger.info("OBA! Carregando o Motor ViT treinado localmente (Fase 4)...")
        else:
            model_path_to_load = "umm-maybe/AI-image-detector"
            logger.info(f"Modelo local não encontrado ainda. Usando o original da nuvem: {model_path_to_load}")

        # Modelo especializado em detecção de deepfake/artefatos de geração
        ml_pipeline = pipeline(
            "image-classification", 
            model=model_path_to_load, 
            device=device
        )
        logger.info("Modelo de Machine Learning ViT carregado com sucesso!")
    except Exception as e:
        logger.error(f"Erro ao carregar o modelo ML: {e}")
        ml_pipeline = None

def predict_image_ai(image: Image.Image) -> tuple[float, bool]:
    """
    Realiza a inferência da imagem usando o modelo pré-treinado carregado.
    Retorna (probability_of_fake, model_loaded).
    Se o modelo não estiver carregado, retorna (0.0, False).
    """
    if ml_pipeline is None:
        return 0.0, False
        
    try:
        # O modelo já lida com o redimensionamento interno para 224x224 do ViT
        # Garantindo que a imagem seja RGB
        image_rgb = image.convert('RGB')
        
        # O retorno é uma lista de dicionários ex: 
        # [{'label': 'artificial', 'score': 0.95}, {'label': 'human', 'score': 0.05}]
        results = ml_pipeline(image_rgb)
        
        # Procuramos o score referente a imagens geradas por IA ("artificial")
        fake_prob = 0.0
        for res in results:
            label = res.get('label', '').lower()
            if 'artificial' in label or 'fake' in label:
                fake_prob = res.get('score', 0.0)
                break
                
        return fake_prob, True
    except Exception as e:
        logger.error(f"Erro durante a predição ML: {e}")
        return 0.0, False
