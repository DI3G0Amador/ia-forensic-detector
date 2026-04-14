import os
import csv
from datasets import load_dataset
from PIL import Image
import io

# Configurações
DATASET_NAME = "Parveshiiii/AI-vs-Real"
OUTPUT_DIR = "tests/images/hf_temp"
CSV_PATH = "tests/ground_truth.csv"
SAMPLES_PER_CLASS = 75

def download_subset():
    print(f"Lendo dataset {DATASET_NAME} do Hugging Face...")
    # Usamos streaming=True para não baixar o dataset inteiro (GBs)
    ds = load_dataset(DATASET_NAME, split="train", streaming=True)
    
    os.makedirs(os.path.join(OUTPUT_DIR, "real"), exist_ok=True)
    os.makedirs(os.path.join(OUTPUT_DIR, "ia"), exist_ok=True)
    
    counts = {"real": 0, "ia": 0}
    new_entries = []
    
    print(f"Baixando {SAMPLES_PER_CLASS} amostras por classe...")
    
    for item in ds:
        label_idx = item["binary_label"] # 0 = AI, 1 = Real
        label = "real" if label_idx == 1 else "ia"
        
        if counts[label] < SAMPLES_PER_CLASS:
            img = item["image"]
            filename = f"hf_{label}_{counts[label]}.png"
            filepath = os.path.join(OUTPUT_DIR, label, filename)
            
            # Salva imagem
            img.save(filepath)
            
            # Registra para o CSV (path relativo à pasta tests/images se possível, 
            # ou ajustamos o evaluate_detector para ler hf_temp)
            # O evaluate_detector lê os paths do CSV relativos a tests/images
            csv_rel_path = f"hf_temp/{label}/{filename}"
            new_entries.append([csv_rel_path, label])
            
            counts[label] += 1
            if counts["real"] >= SAMPLES_PER_CLASS and counts["ia"] >= SAMPLES_PER_CLASS:
                break
                
            if (counts["real"] + counts["ia"]) % 10 == 0:
                print(f"Progresso: {counts['real'] + counts['ia']}/150")

    # Atualiza o ground_truth.csv
    print(f"Atualizando {CSV_PATH}...")
    with open(CSV_PATH, "a", newline="") as f:
        writer = csv.writer(f)
        for entry in new_entries:
            writer.writerow(entry)
            
    print("Download concluído com sucesso!")

if __name__ == "__main__":
    download_subset()
