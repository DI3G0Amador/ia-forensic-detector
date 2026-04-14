import os
import csv
import shutil
from datasets import load_dataset
from PIL import Image

# Configurações
DATASET_NAME = "Rajarshi-Roy-research/Defactify_Image_Dataset"
IA_DIR = "tests/images/hf_temp/ia"
CSV_PATH = "tests/ground_truth.csv"
SAMPLES_PER_MODEL = 20

# Modelos alvo (Baseado na pesquisa)
# 2: SDXL, 3: SD3, 4: DALL-E 3, 5: Midjourney v6
TARGET_MODELS = {
    2: "sdxl",
    3: "sd3",
    4: "dalle3",
    5: "midjourney_v6"
}

def upgrade_ia():
    print("--- INICIANDO UPGRADE PARA IA HIGH-FIDELITY ---")
    
    # 1. Limpeza do Diretório IA existente
    if os.path.exists(IA_DIR):
        print(f"Limpando diretório antigo: {IA_DIR}")
        shutil.rmtree(IA_DIR)
    os.makedirs(IA_DIR, exist_ok=True)
    
    # 2. Limpeza do CSV (remove entradas hf_temp/ia/)
    print(f"Limpando entradas antigas no {CSV_PATH}...")
    temp_rows = []
    if os.path.exists(CSV_PATH):
        with open(CSV_PATH, "r", newline="") as f:
            reader = csv.reader(f)
            for row in reader:
                if not row:
                    continue
                # Mantém tudo o que NÃO é hf_temp/ia
                if not row[0].startswith("hf_temp/ia/"):
                    temp_rows.append(row)
                    
    # 3. Download do novo dataset Defactify
    print(f"Conectando ao dataset {DATASET_NAME} (Streaming)...")
    ds = load_dataset(DATASET_NAME, split="train", streaming=True)
    
    counts = {m_id: 0 for m_id in TARGET_MODELS}
    new_entries = []
    
    print(f"Baixando {SAMPLES_PER_MODEL} amostras de cada modelo moderno...")
    
    for item in ds:
        label_a = item["Label_A"] # 1 = IA
        label_b = item["Label_B"] # Modelo
        
        if label_a == 1 and label_b in TARGET_MODELS:
            m_name = TARGET_MODELS[label_b]
            if counts[label_b] < SAMPLES_PER_MODEL:
                img = item["Image"]
                filename = f"modern_{m_name}_{counts[label_b]}.png"
                filepath = os.path.join(IA_DIR, filename)
                
                # Salva imagem
                img.save(filepath)
                
                # Registra para o CSV
                csv_rel_path = f"hf_temp/ia/{filename}"
                new_entries.append([csv_rel_path, "ia"])
                
                counts[label_b] += 1
                total = sum(counts.values())
                if total % 10 == 0:
                    print(f"Progresso: {total}/{len(TARGET_MODELS)*SAMPLES_PER_MODEL}")
                
                # Verifica se terminou
                if all(c >= SAMPLES_PER_MODEL for c in counts.values()):
                    break
    
    # 4. Atualiza o CSV final
    print(f"Salvando {CSV_PATH} com as novas imagens realistas...")
    with open(CSV_PATH, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerows(temp_rows) # Escreve os mantidos (Reais + Locais)
        writer.writerows(new_entries) # Escreve as novas IAs Modernas
        
    print("\n--- UPGRADE CONCLUÍDO ---")
    print(f"Modelos baixados: {TARGET_MODELS}")
    print(f"Total de novas imagens IA: {len(new_entries)}")

if __name__ == "__main__":
    upgrade_ia()
