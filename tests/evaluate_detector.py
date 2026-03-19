import os
import csv
import sys
from pathlib import Path

# Removido: import base64 (Não precisamos mais disso para a imagem!)

# Adiciona o diretório raiz do backend ao PYTHONPATH
backend_path = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_path.resolve()))

# Importa a função do backend
from app.services.forense import analyze_image

# Configurações
TEST_IMAGES_DIR = Path(__file__).parent / "images"
GROUND_TRUTH_FILE = Path(__file__).parent / "ground_truth.csv"
OUTPUT_CSV = Path(__file__).parent / "evaluation_results.csv"

CLASS_TO_LABEL = {
    "Provável IA": 1,
    "Provável real": 0,
    "Incerto": 0   # Conservador: tratamos Incerto como negativo 
}

def load_ground_truth():
    data = []
    if not GROUND_TRUTH_FILE.exists():
        print(f"Erro: Arquivo {GROUND_TRUTH_FILE.name} não encontrado!")
        return data

    with open(GROUND_TRUTH_FILE, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            path = TEST_IMAGES_DIR / row["filename"]
            if not path.exists():
                print(f"Aviso: Imagem não encontrada: {path}")
                continue
            data.append({
                "path": path,
                "true_label": row["label"].strip().lower(),
                "true_binary": 1 if row["label"].strip().lower() == "ia" else 0
            })
    print(f"Carregadas {len(data)} imagens de teste.")
    return data

def analyze_local_image(image_path: Path):
    """Simula o que o endpoint faz: recebe os bytes do arquivo e analisa."""
    with open(image_path, "rb") as f:
        img_bytes = f.read()
    
    # --- MÁGICA AQUI: O motor forense calibrado aceita os bytes crus diretamente ---
    result = analyze_image(img_bytes)
    
    return result

def main():
    from app.services.ml_service import init_ml_model
    # Inicializa o modelo (já carregando os novos pesos do Swin Transformer se existirem)
    init_ml_model()
    
    test_cases = load_ground_truth()
    if not test_cases:
        return

    results = []
    tp = fp = tn = fn = 0

    for case in test_cases:
        print(f"Analisando: {case['path'].name} (verdade: {case['true_label']})")
        try:
            api_result = analyze_local_image(case["path"])
            
            pred_class = api_result.get("classification", "Desconhecido")
            pred_binary = CLASS_TO_LABEL.get(pred_class, 0) 
            
            true_bin = case["true_binary"]
            
            if pred_binary == 1 and true_bin == 1:
                tp += 1
            elif pred_binary == 1 and true_bin == 0:
                fp += 1
            elif pred_binary == 0 and true_bin == 0:
                tn += 1
            elif pred_binary == 0 and true_bin == 1:
                fn += 1
            
            # --- ATUALIZADO: Extraindo as novas métricas físicas e ML ---
            row = {
                "filename": case["path"].relative_to(TEST_IMAGES_DIR),
                "true_label": case["true_label"],
                "predicted_class": pred_class,
                "fake_score": api_result.get("fake_score", 0),
                "ml_score": api_result.get("ml_score", 0),
                "ela_score": api_result.get("ela_score", 0),
                "prnu_var": api_result.get("prnu_var", 0), # A chave da calibração
                "cfa_grad": api_result.get("cfa_grad", 0)  # Verificador de bordas do sensor
            }
            results.append(row)
            
        except Exception as e:
            print(f"Erro na imagem {case['path'].name}: {e}")
            continue

    if results:
        with open(OUTPUT_CSV, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=results[0].keys())
            writer.writeheader()
            writer.writerows(results)

    total = tp + tn + fp + fn
    if total == 0:
        print("Nenhuma imagem processada com sucesso.")
        return

    accuracy = (tp + tn) / total
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

    print("\n" + "="*60)
    print("RESULTADOS DA AVALIAÇÃO")
    print(f"Total imagens válidas: {total}")
    print(f"Matriz de confusão:")
    print(f"          Pred IA    Pred Não-IA")
    print(f"Real IA     {tp:3d}           {fn:3d}")
    print(f"Real real   {fp:3d}           {tn:3d}")
    print("-"*40)
    print(f"Accuracy:  {accuracy:.3f}")
    print(f"Precision: {precision:.3f}  (De tudo que eu chamei de IA, quanto era mesmo IA?)")
    print(f"Recall:    {recall:.3f}  (De todas as IAs reais do dataset, quantas eu capturei?)")
    print(f"F1-score:  {f1:.3f}")
    print("="*60)
    print(f"Resultados detalhados salvos em: {OUTPUT_CSV.name}")

if __name__ == "__main__":
    main()