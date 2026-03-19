import os
import torch
import evaluate
import numpy as np
from PIL import Image  # Adicionado para o redimensionamento de segurança
from datasets import load_dataset
from torchvision.transforms import RandomHorizontalFlip, ColorJitter, RandomRotation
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
DATASET_DIR = "./dataset_treino"

device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Iniciando treinamento da Fase 4 usando: {device.upper()}")

# 2. Carrega o Processador
print(f"Carregando {MODEL_NAME}...")
processor = AutoImageProcessor.from_pretrained(MODEL_NAME)

# 3. Prepara o Dataset
print("Construindo e lendo o Dataset de Treinamento...")
try:
    dataset = load_dataset("imagefolder", data_dir=DATASET_DIR)
except Exception as e:
    print(f"\n[ERRO CRÍTICO] Falha ao carregar a pasta {DATASET_DIR}.\n{e}")
    exit(1)

labels = dataset["train"].features["label"].names
id2label = {str(i): label for i, label in enumerate(labels)}
label2id = {label: str(i) for i, label in enumerate(labels)}
print(f"Classes detectadas: {labels}")

# --- MELHORIA 1: DATA AUGMENTATION ---
augmentations = torch.nn.Sequential(
    RandomHorizontalFlip(p=0.5),
    RandomRotation(degrees=10),
    ColorJitter(brightness=0.1, contrast=0.1)
)

def train_transforms(examples):
    """Aplica Data Augmentation nas imagens de TREINO para evitar Overfitting."""
    augmented_images = []
    
    for img in examples["image"]:
        img_rgb = img.convert("RGB")
        
        # O PULO DO GATO: Reduz a imagem para no máximo 512x512 ANTES de aplicar efeitos pesados.
        # Evita o estouro de memória RAM com imagens em 4K/8K.
        img_rgb.thumbnail((512, 512), Image.Resampling.LANCZOS)
        
        # Agora aplicamos o ColorJitter e Rotação em uma imagem leve
        img_augmented = augmentations(img_rgb)
        augmented_images.append(img_augmented)
        
    # Passa pelo processador rigoroso do ViT (Resize final, Normalize)
    examples["pixel_values"] = processor(images=augmented_images, return_tensors="pt")["pixel_values"]
    del examples["image"]
    return examples

def eval_transforms(examples):
    """Apenas processa as imagens de VALIDAÇÃO (NÃO aplicar augmentation aqui!)."""
    images_rgb = []
    for img in examples["image"]:
        img_rgb = img.convert("RGB")
        # Aplica a mesma redução de segurança para a validação
        img_rgb.thumbnail((512, 512), Image.Resampling.LANCZOS)
        images_rgb.append(img_rgb)
        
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

# --- MELHORIA 4: CONGELAMENTO PARCIAL (SWIN TRANSFORMER FREEZE) ---
for param in model.swin.embeddings.parameters():
    param.requires_grad = False

# Congela os 2 primeiros estágios para preservar a visão espacial do modelo original.
for stage in model.swin.encoder.layers[:2]:
    for param in stage.parameters():
        param.requires_grad = False
        
print("Camadas iniciais do Swin Transformer congeladas para evitar esquecimento catastrófico.")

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
    per_device_train_batch_size=8, 
    per_device_eval_batch_size=8,
    num_train_epochs=5,          
    weight_decay=0.01,
    load_best_model_at_end=True,
    metric_for_best_model="accuracy",
    report_to="none",
    
    # --- MELHORIA 2: OTIMIZAÇÃO DE HARDWARE ---
    fp16=True if torch.cuda.is_available() else False, 
    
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