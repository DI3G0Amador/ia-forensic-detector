import os
import torch
import evaluate
import numpy as np
from datasets import load_dataset
from transformers import (
    AutoImageProcessor, 
    AutoModelForImageClassification, 
    TrainingArguments, 
    Trainer,
    DefaultDataCollator
)

# 1. Configurações Básicas
MODEL_NAME = "umm-maybe/AI-image-detector" # Nosso modelo base seguro
OUTPUT_DIR = "./meu_modelo_forense_v1"
DATASET_DIR = "./dataset_treino" # A pasta raiz onde ficarão as 20GB de fotos

# Verifica se o CUDA (NVIDIA) está disponível para treinar rápido
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Iniciando treinamento da Fase 4 usando: {device.upper()}")

# 2. Carrega o processador de imagem (que corta a imagem para 224x224 pro Transformer)
print(f"Carregando {MODEL_NAME}...")
processor = AutoImageProcessor.from_pretrained(MODEL_NAME)

# 3. Prepara o Dataset usando as pastas que o usuário criou (train e test)
# A biblioteca Datasets do HuggingFace automaticamente infere as 'labels' pelos nomes das pastas (REAL ou FAKE)
print("Construindo e lendo o Dataset de Treinamento...")
try:
    dataset = load_dataset("imagefolder", data_dir=DATASET_DIR)
except Exception as e:
    print(f"\n[ERRO CRÍTICO] Falha ao carregar a pasta {DATASET_DIR}. "
          f"Você já extraiu as imagens e criou a estrutura train e test?\n{e}")
    exit(1)

labels = dataset["train"].features["label"].names
id2label = {str(i): label for i, label in enumerate(labels)}
label2id = {label: str(i) for i, label in enumerate(labels)}
print(f"Classes detectadas: {labels}")

# 4. Função para preparar cada lote de imagens (Normalização e Tensors)
def transforms(examples):
    # O image processor do Hugging Face padroniza todas as imagens
    examples["pixel_values"] = [
        processor(image.convert("RGB"), return_tensors="pt")["pixel_values"].squeeze(0) 
        for image in examples["image"]
    ]
    del examples["image"]
    return examples

# Aplica a transformação sob demanda nos datasets
train_dataset = dataset["train"].with_transform(transforms)
test_dataset = dataset["test"].with_transform(transforms)

# 5. Carrega o Cérebro do Modelo para ser congelado/treinado
model = AutoModelForImageClassification.from_pretrained(
    MODEL_NAME,
    num_labels=len(labels),
    id2label=id2label,
    label2id=label2id,
    ignore_mismatched_sizes=True # Se o número de classes mudar entre as pastas
).to(device)

# 6. Métrica de Avaliação (Acurácia)
accuracy = evaluate.load("accuracy")
def compute_metrics(eval_pred):
    predictions, labels = eval_pred
    predicted_labels = np.argmax(predictions, axis=1)
    return accuracy.compute(predictions=predicted_labels, references=labels)

# 7. Configurações de Treinamento (Hyperparametros - PyTorch 2.x Best Practices)
training_args = TrainingArguments(
    output_dir=OUTPUT_DIR,
    remove_unused_columns=False,
    eval_strategy="epoch", # Avalia a precisão a cada "rodada"
    save_strategy="epoch",
    learning_rate=2e-5,          # Taxa de aprendizado baixa para não destruir o modelo original (Fine-tuning)
    per_device_train_batch_size=16, # Ajuste para 8 se a sua Placa de Vídeo acusar "Out of Memory"
    per_device_eval_batch_size=16,
    num_train_epochs=3,          # 3 rodadas completas sobre os 20GB de imagem costuma ser ideal
    weight_decay=0.01,
    load_best_model_at_end=True,
    metric_for_best_model="accuracy",
    logging_dir='./logs',
    report_to="none"             # Desativa envio de logs para nuvem
)

# 8. Monta o Orquestrador (Trainer)
trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
    eval_dataset=test_dataset,
    processing_class=processor,
    compute_metrics=compute_metrics,
    data_collator=DefaultDataCollator(),
)

# 9. ENGAGE!
if __name__ == "__main__":
    print("\nIniciando o Treinamento do Motor Forense V2...")
    print("Isso vai forçar bastante a máquina e pode levar de 2 a 10 horas dependendo das imagens.")
    print("Pressione CTRL+C se quiser cancelar a qualquer momento.\n")
    
    trainer.train()
    
    # 10. Salva o campeão na raiz
    print("\nTREINAMENTO CONCLUIDO! Salvando os pesos novos do seu AI Forense...")
    trainer.save_model(OUTPUT_DIR)
    print(f"🚀 Sucesso! O novo modelo está na pasta: {OUTPUT_DIR}")
    print("Para usá-lo na API, vá no arquivo 'backend/app/services/ml_service.py' e mude o 'MODEL_NAME' para './meu_modelo_forense_v1'")
