import os
import torch
import evaluate
import numpy as np
from PIL import Image, ImageFile  # Adicionado ImageFile para lidar com truncamento
from datasets import load_dataset, concatenate_datasets, Features, ClassLabel, Image as ImageFeature

# Permite que o treinamento continue mesmo se encontrar imagens corrompidas/truncadas
ImageFile.LOAD_TRUNCATED_IMAGES = True

from torchvision.transforms import RandomHorizontalFlip, RandomCrop, CenterCrop
from transformers import (
    AutoImageProcessor, 
    AutoModelForImageClassification, 
    TrainingArguments, 
    Trainer,
    DefaultDataCollator,
    EarlyStoppingCallback
)

# 1. Configurações Básicas
MODEL_NAME = "umm-maybe/AI-image-detector"
OUTPUT_DIR = "./meu_modelo_forense_v1"
DATASET_LOCAL_DIR = "./backend/dataset_treino" # Caminho corrigido para sua pasta

device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Iniciando treinamento híbrido usando: {device.upper()}")

# 2. Carrega o Processador
processor = AutoImageProcessor.from_pretrained(MODEL_NAME)

# 3. Prepara o Dataset Híbrido (HF + Local)
print("--- PREPARANDO BASES DE DADOS ---")
datasets_to_merge = []

# Definimos o esquema padrão para unificação (0=AI, 1=Real)
common_features = Features({
    'image': ImageFeature(),
    'label': ClassLabel(names=['AI Generated', 'Real Image'])
})

# Fluxo A: Hugging Face Hub
print("1/2: Carregando Parveshiiii/AI-vs-Real da Nuvem...")
try:
    hf_ds = load_dataset("Parveshiiii/AI-vs-Real", verification_mode="no_checks")["train"]
    hf_ds = hf_ds.rename_column("binary_label", "label")
    # Forçamos o esquema do HF para o padrão
    hf_ds = hf_ds.cast(common_features)
    datasets_to_merge.append(hf_ds)
except Exception as e:
    print(f"Aviso: Falha ao carregar dataset do HF. {e}")

# Fluxo B: Dataset Local
if os.path.exists(DATASET_LOCAL_DIR):
    print(f"2/2: Carregando imagens locais de: {DATASET_LOCAL_DIR}...")
    try:
        local_raw = load_dataset("imagefolder", data_dir=DATASET_LOCAL_DIR)
        
        if len(local_raw.keys()) > 1:
            local_ds = concatenate_datasets([local_raw[k] for k in local_raw.keys()])
        else:
            local_ds = local_raw["train"]
            
        # Forçamos o esquema Local para o mesmo padrão do HF
        print("  -> Equalizando metadados (Features) entre Nuvem e Local...")
        local_ds = local_ds.cast(common_features)
        datasets_to_merge.append(local_ds)
    except Exception as e:
        print(f"Aviso: Falha ao carregar dataset local. {e}")
else:
    print(f"Nota: Pasta local '{DATASET_LOCAL_DIR}' não encontrada. Usando apenas a nuvem.")

# Fusão final e Split
if not datasets_to_merge:
    print("[ERRO FATAL] Nenhum dataset encontrado para treinar.")
    exit(1)

# Remove duplicatas se houver
unique_datasets = []
seen_ids = set()
for d in datasets_to_merge:
    if id(d) not in seen_ids:
        unique_datasets.append(d)
        seen_ids.add(id(d))

full_dataset = concatenate_datasets(unique_datasets)
print(f"Fusão concluída! Total de imagens: {len(full_dataset)}")

dataset_split = full_dataset.train_test_split(test_size=0.2, seed=42)
dataset = {"train": dataset_split["train"], "test": dataset_split["test"]}

# Mapeamento fixo para compatibilidade
labels = ["AI Generated", "Real Image"] 
id2label = {str(i): label for i, label in enumerate(labels)}
label2id = {label: str(i) for i, label in enumerate(labels)}

print(f"Pronto! Treino={len(dataset['train'])} | Teste={len(dataset['test'])}")
print(f"Convenção: 0=IA, 1=Real")

# --- MELHORIA 1: DATA AUGMENTATION MÍNIMA ---
train_transforms_seq = torch.nn.Sequential(
    RandomHorizontalFlip(p=0.5)
)

def train_transforms(examples):
    """Aplica Data Augmentation nas imagens de TREINO para evitar Overfitting. (Regra: Mínima)"""
    augmented_images = []
    
    for img in examples["image"]:
        try:
            img_rgb = img.convert("RGB")
            
            # O PULO DO GATO: Remoção do Lanczos (thumbnail) que destrói alta frequência.
            # Crop direto preserva ruídos microscópicos e texturas anômalas da IA
            crop = RandomCrop(512) if min(img_rgb.size) >= 512 else CenterCrop(512)
            img_cropped = crop(img_rgb)
            
            # Aug mínima
            img_aug = train_transforms_seq(img_cropped)
            augmented_images.append(img_aug)
        except Exception as e:
            # Fallback para imagens corrompidas: Imagem preta 512x512
            # Isso evita que o treinamento pare por cause de arquivos 'sujos' no meio do lote
            augmented_images.append(Image.new('RGB', (512, 512), (0, 0, 0)))
        
    # Passa pelo processador rigoroso do ViT
    examples["pixel_values"] = processor(images=augmented_images, return_tensors="pt")["pixel_values"]
    del examples["image"]
    return examples

def eval_transforms(examples):
    """Apenas processa as imagens de VALIDAÇÃO (Sem Data Augmentation)."""
    images_rgb = []
    for img in examples["image"]:
        try:
            img_rgb = img.convert("RGB")
            # CenterCrop fixo para consistência na validação (512x512)
            img_cropped = CenterCrop(512)(img_rgb)
            images_rgb.append(img_cropped)
        except Exception:
            # Fallback preventivo
            images_rgb.append(Image.new('RGB', (512, 512), (0, 0, 0)))
        
    examples["pixel_values"] = processor(images=images_rgb, return_tensors="pt")["pixel_values"]
    del examples["image"]
    return examples

# Aplica as transformações sob demanda nos datasets
train_dataset = dataset["train"].with_transform(train_transforms)
test_dataset = dataset["test"].with_transform(eval_transforms)

# 5. Carrega o Cérebro do Modelo
model = AutoModelForImageClassification.from_pretrained(
    MODEL_NAME,
    num_labels=len(labels),
    id2label=id2label,
    label2id=label2id,
    ignore_mismatched_sizes=True
).to(device)

# --- MELHORIA 4: FINE-TUNING COMPLETO ---
# As camadas iniciais do Swin Transformer foram DESCONGELADAS.
# Isso garante que o modelo consiga reaprender a extrair texturas de baixo nível,
# ruídos de difusão microscópicos e as impressões digitais da IA invisíveis a olho nu.
print("Modo de Treinamento: FULL FINE-TUNING (Rede completamente aberta para aprender anomalias).")

# 6. Métrica de Avaliação (Acurácia)
accuracy = evaluate.load("accuracy")
def compute_metrics(eval_pred):
    predictions, labels = eval_pred
    predicted_labels = np.argmax(predictions, axis=1)
    return accuracy.compute(predictions=predicted_labels, references=labels)

# 7. Configurações de Treinamento (Otimizadas e Corrigidas)
training_args = TrainingArguments(
    output_dir=OUTPUT_DIR,
    remove_unused_columns=False,
    eval_strategy="epoch", 
    save_strategy="epoch",
    learning_rate=3e-5,          
    per_device_train_batch_size=4,   # Reduzido de 8 para evitar OOM na 3060 (6GB)
    per_device_eval_batch_size=4,    
    gradient_accumulation_steps=2,   # Mantém o Batch Size EFETIVO em 8
    num_train_epochs=5,          
    weight_decay=0.01,
    load_best_model_at_end=True,
    metric_for_best_model="accuracy",
    report_to="none",
    
    # --- OTIMIZAÇÃO DE HARDWARE RTX 3000 ---
    fp16=True,                       # Exclusivo para GPUs NVIDIA modernas
    gradient_checkpointing=True,     # [CRITICAL] Economiza MUITA VRAM (recalcula activations)
    optim="adamw_torch_fused",       # Otimizador fundido (mais rápido na 3060)
    
    # GARANTIA: 0 trabalhadores para não duplicar o uso de RAM no Windows
    dataloader_num_workers=0, 
    
    # RESOLVENDO OS AVISOS (DEPRECATION WARNINGS):
    lr_scheduler_type="cosine",
    warmup_steps=500
)

# 8. Monta o Orquestrador (Trainer) com Early Stopping
trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
    eval_dataset=test_dataset,
    processing_class=processor,
    compute_metrics=compute_metrics,
    data_collator=DefaultDataCollator(),
    # --- MELHORIA 3: EARLY STOPPING ---
    callbacks=[EarlyStoppingCallback(early_stopping_patience=2)] 
)

# 9. ENGAGE!
if __name__ == "__main__":
    print("\nIniciando o Treinamento do Motor Forense V2 Otimizado...")
    print("Isso vai forçar bastante a máquina e pode levar de 2 a 10 horas dependendo das imagens.")
    print("Pressione CTRL+C se quiser cancelar a qualquer momento.\n")
    
    trainer.train()
    
    # 10. Salva o campeão na raiz
    print("\nTREINAMENTO CONCLUIDO! Salvando os pesos novos do seu AI Forense...")
    trainer.save_model(OUTPUT_DIR)
    
    # Salva também o processador na mesma pasta para facilitar o carregamento depois
    processor.save_pretrained(OUTPUT_DIR)
    
    print(f"🚀 Sucesso! O novo modelo está na pasta: {OUTPUT_DIR}")