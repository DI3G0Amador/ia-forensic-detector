import os
import torch
import numpy as np
import evaluate
from datasets import load_dataset, concatenate_datasets, Features, ClassLabel, Image as ImageFeature
from transformers import (
    AutoImageProcessor,
    AutoModelForImageClassification,
    TrainingArguments,
    Trainer,
    DefaultDataCollator,
    EarlyStoppingCallback
)
from peft import LoraConfig, get_peft_model
from PIL import Image, ImageFile

# Garante que imagens truncadas não quebrem o treino
ImageFile.LOAD_TRUNCATED_IMAGES = True

# ==========================================
# CONFIGURAÇÕES
# ==========================================
MODEL_NAME = "facebook/convnextv2-large-22k-384"
DATASET_PATH = "tests/images"
OUTPUT_DIR = "./meu_modelo_forense_convnext_v2"
BATCH_SIZE = 2  # Reduzido para garantir estabilidade sem gradient checkpointing
EPOCHS = 20     # Aumentado para durar até as 05:00
LEARNING_RATE = 5e-5

def train():
    print(f"--- Iniciando Treinamento Forense (ConvNeXtV2 + LoRA) ---")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    
    # 1. Carregar Processador e Modelo
    processor = AutoImageProcessor.from_pretrained(MODEL_NAME)
    model = AutoModelForImageClassification.from_pretrained(
        MODEL_NAME,
        num_labels=2,
        ignore_mismatched_sizes=True
    ).to(device)

    # 2. Configurar LoRA
    config = LoraConfig(
        r=16,
        lora_alpha=16,
        target_modules=["pwconv1", "pwconv2"], 
        lora_dropout=0.1,
        bias="none",
        modules_to_save=["classifier"]
    )
    model = get_peft_model(model, config)
    model.print_trainable_parameters()

    # 3. Preparação dos Datasets
    print("--- PREPARANDO BASES DE DADOS (HÍBRIDO) ---")
    common_features = Features({
        'image': ImageFeature(),
        'label': ClassLabel(names=['AI/Manipulated', 'Real'])
    })
    
    datasets_to_merge = []

    # A: Dataset Local (tests/images)
    if os.path.exists(DATASET_PATH):
        print(f"-> Carregando dataset local de: {DATASET_PATH}")
        local_ds = load_dataset("imagefolder", data_dir=DATASET_PATH)["train"]
        # Assume-se que 'ia' (0) e 'real' (1) estão corretos no ImageFolder
        local_ds = local_ds.cast(common_features)
        datasets_to_merge.append(local_ds)

    # B: Parveshiiii/AI-vs-Real
    print("-> Carregando Parveshiiii/AI-vs-Real...")
    try:
        hf_ds1 = load_dataset("Parveshiiii/AI-vs-Real", split="train", verification_mode="no_checks")
        if "binary_label" in hf_ds1.column_names:
            hf_ds1 = hf_ds1.rename_column("binary_label", "label")
        hf_ds1 = hf_ds1.cast(common_features)
        datasets_to_merge.append(hf_ds1)
    except Exception as e:
        print(f"Aviso: Falha no Dataset 1: {e}")

    # C: prithivMLmods/AI-vs-Deepfake-vs-Real
    print("-> Carregando prithivMLmods/AI-vs-Deepfake-vs-Real...")
    try:
        hf_ds2 = load_dataset("prithivMLmods/AI-vs-Deepfake-vs-Real", split="train")
        # prithivMLmods usa 0=Artificial, 1=Deepfake, 2=Real
        # Mapeamos 0 e 1 para 0 (IA), 2 para 1 (Real)
        def map_prithiv(example):
            example['label'] = 1 if example['label'] == 2 else 0
            return example
        
        hf_ds2 = hf_ds2.map(map_prithiv, desc="Mapeando labels prithivMLmods")
        hf_ds2 = hf_ds2.cast(common_features)
        datasets_to_merge.append(hf_ds2)
    except Exception as e:
        print(f"Aviso: Falha no Dataset 2: {e}")

    # Fusão e Split
    full_dataset = concatenate_datasets(datasets_to_merge)
    print(f"Total de imagens fundidas: {len(full_dataset)}")
    
    ds_split = full_dataset.train_test_split(test_size=0.1, seed=42)
    
    # Pre-processamento
    def transform(example_batch):
        # Converte imagens para RGB e processa
        pixel_values = [processor(x.convert("RGB"), return_tensors='pt').pixel_values.squeeze() for x in example_batch['image']]
        return {"pixel_values": pixel_values, "labels": example_batch['label']}

    prepared_ds = ds_split.with_transform(transform)

    # 4. Métrica
    accuracy = evaluate.load("accuracy")
    def compute_metrics(eval_pred):
        predictions, labels = eval_pred
        predictions = np.argmax(predictions, axis=1)
        return accuracy.compute(predictions=predictions, references=labels)

    # 5. Argumentos de Treino Otimizados para 3050 (Especial para Madrugada)
    training_args = TrainingArguments(
        output_dir=OUTPUT_DIR,
        per_device_train_batch_size=BATCH_SIZE,
        gradient_accumulation_steps=8, # Mantém o Batch Size EFETIVO em 16
        save_total_limit=3,
        eval_strategy="steps",
        eval_steps=500,
        save_strategy="steps",
        save_steps=500,
        learning_rate=LEARNING_RATE,
        fp16=True,
        num_train_epochs=EPOCHS,
        logging_steps=50,
        load_best_model_at_end=True,
        metric_for_best_model="accuracy",
        gradient_checkpointing=False, # ConvNeXtV2 não suporta nativamente no transformers v4
        remove_unused_columns=False,
        dataloader_num_workers=0, # Mais estável no Windows
        warmup_steps=500,
    )

    # 6. Trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=prepared_ds["train"],
        eval_dataset=prepared_ds["test"],
        compute_metrics=compute_metrics,
        data_collator=DefaultDataCollator(),
        callbacks=[EarlyStoppingCallback(early_stopping_patience=3)]
    )

    # 7. Execução
    print(f"\nINICIANDO TREINO OVERNIGHT ÀS {torch.cuda.get_device_name(0)}")
    print(f"Pressione CTRL+C se precisar parar. O melhor modelo será salvo em {OUTPUT_DIR}\n")
    
    trainer.train()
    
    # Salvar Final
    trainer.save_model(OUTPUT_DIR)
    processor.save_pretrained(OUTPUT_DIR)
    print(f"Treinamento concluído! Modelo salvo em: {OUTPUT_DIR}")

if __name__ == "__main__":
    train()
