import logging
import os
from pathlib import Path
import torch
from transformers import AutoImageProcessor, AutoModelForImageClassification
from peft import PeftModel
from PIL import Image

logger = logging.getLogger(__name__)

# Instâncias globais para evitar recarregamento
ml_model = None
ml_processor = None


def _resolve_model_dir() -> str | None:
    """Resolve o diretório do adapter fine-tuned de forma robusta."""
    env_dir = os.getenv("FORENSIC_MODEL_DIR")
    candidates = [
        env_dir,
        "./meu_modelo_forense_convnext_v2",
        str(Path(__file__).resolve().parents[3] / "meu_modelo_forense_convnext_v2"),
    ]

    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return candidate
    return None


def get_optimal_device() -> str | int:
    """Detecta o melhor hardware para inferência."""
    if torch.cuda.is_available():
        return 0
    return -1


def init_ml_model():
    """
    Inicializa o motor ConvNeXt V2 (Fase Final).
    Lógica de carregamento:
    1. Base: ConvNeXt V2 Large (22k)
    2. Adapter: LoRA Fine-tuned durante a madrugada
    """
    global ml_model, ml_processor

    logger.info("Carregando o Motor ConvNeXt V2 High-Fidelity...")

    try:
        device = get_optimal_device()
        local_adapter_dir = _resolve_model_dir()
        base_model_id = "facebook/convnextv2-large-22k-384"

        # 1. Carregar Processador
        # Tenta carregar do local, se não existir, vai pro HF
        proc_source = local_adapter_dir if local_adapter_dir else base_model_id
        ml_processor = AutoImageProcessor.from_pretrained(proc_source)

        # 2. Carregar o Modelo Base (Sempre necessário para o LoRA)
        logger.info(f"Carregando backbone base: {base_model_id}")
        base_model = AutoModelForImageClassification.from_pretrained(
            base_model_id,
            num_labels=2,
            ignore_mismatched_sizes=True,
            torch_dtype=torch.float16 if device != -1 else torch.float32,
        )

        # 3. Aplicar Adaptadores LoRA se existirem
        if local_adapter_dir and os.path.exists(
            os.path.join(local_adapter_dir, "adapter_config.json")
        ):
            logger.info("Injetando Adaptadores LoRA (Cérebro Fine-Tuned)...")
            ml_model = PeftModel.from_pretrained(base_model, local_adapter_dir)
        else:
            logger.warning(
                "Modelo local não encontrado. FORENSIC_MODEL_DIR=%s. Usando modelo base puro.",
                os.getenv("FORENSIC_MODEL_DIR", "<unset>"),
            )
            ml_model = base_model

        # 4. OTIMIZAÇÃO PARA VPS (CPU)
        if device == -1:
            logger.info("Ambiente CPU detectado. Otimizando pesos para inferência...")
            # Para PEFT models em CPU, podemos mesclar antes de quantizar ou usar como está
            # Vamos manter simples para estabilidade no Windows
            ml_model = ml_model.to(torch.float32)
        else:
            ml_model.to(device)
            logger.info(f"Modelo carregado na GPU: {device}")

        ml_model.eval()
        logger.info("Motor Forense V2 (ConvNeXt-LoRA) carregado com sucesso!")

    except Exception as e:
        logger.error(f"Erro ao carregar o modelo ConvNeXt: {e}")
        ml_model = None
        ml_processor = None


def predict_image_ai(image: Image.Image) -> tuple[float, bool]:
    """
    Realiza a inferência usando o backbone ConvNeXt V2 + Adaptador LoRA.
    """
    if ml_model is None or ml_processor is None:
        logger.warning("Modelo de ML não carregado.")
        return 0.0, False

    try:
        # 1. Pre-processamento
        image_rgb = image.convert("RGB")
        inputs = ml_processor(images=image_rgb, return_tensors="pt")

        device = get_optimal_device()
        if device != -1:
            inputs = {k: v.to(device).to(ml_model.dtype) for k, v in inputs.items()}
        else:
            inputs = {k: v.to(ml_model.dtype) for k, v in inputs.items()}

        # 2. Inferência
        with torch.no_grad():
            outputs = ml_model(**inputs)
            # Aplicar Softmax para converter logits em probabilidades
            probs = torch.softmax(outputs.logits, dim=-1)

            # Convenção do nosso treino: 0 = IA/Manipulada, 1 = Real
            # Para o fake_score externo, queremos probabilidade de ser IA (Label 0)
            ai_prob = probs[0][0].item()

        return float(ai_prob), True

    except Exception as e:
        logger.error(f"Erro durante a predição ConvNeXt: {e}")
        return 0.0, False
