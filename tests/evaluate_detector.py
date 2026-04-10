import os
import csv
import sys
import argparse
from pathlib import Path

# Adiciona o diretório raiz do backend ao PYTHONPATH
backend_path = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_path.resolve()))

# Carrega o .env do backend ANTES de qualquer import que use settings
from dotenv import load_dotenv
env_path = backend_path / ".env"
load_dotenv(env_path)

from app.services.forense import analyze_image

# Configurações
TEST_IMAGES_DIR = Path(__file__).parent / "images"
GROUND_TRUTH_FILE = Path(__file__).parent / "ground_truth.csv"
OUTPUT_CSV = Path(__file__).parent / "evaluation_results.csv"

# Mapeamento do Motor Forense V2 (ConvNeXtV2 LoRA)
# O Motor V2 agora usa classificações mais diretas baseadas na Matriz 2D
CLASS_TO_LABEL = {
    # Positivos (IA/Manipulação / Fraude)
    "IA Detectada": 1,
    "Gerada por IA": 1,
    "IA (Anomalia Biológica)": 1,
    "IA (Grid de Frequência Detectado)": 1,
    "Fraude Digital (Clonagem Detectada)": 1,
    "Manipulação Suspeita": 1,
    "Manipulação Humana (Photoshop)": 1,
    "IA (Com Edição de Photoshop)": 1,
    
    # Negativos (Real / Original)
    "Proveniência Real": 0,
    "Câmera Real": 0,
    "Real (Autenticidade de Hardware)": 0,
    "Real (Com Edição de Photoshop)": 0,
    "Provável real": 0,
    
    # Indefinidos
    "Incerto": 0,
    "Origem Incerta": 0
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
                "true_binary": 1 if row["label"].strip().lower() in ["ia", "ai"] else 0
            })
    print(f"Carregadas {len(data)} imagens de teste.")
    return data

def analyze_local_image(image_path: Path):
    """Simula o que o endpoint faz: recebe os bytes do arquivo e analisa."""
    with open(image_path, "rb") as f:
        img_bytes = f.read()
    
    # Passamos allow_screenshot=True para que o teste prossiga sem travar no Pre-Check
    result = analyze_image(img_bytes, allow_screenshot=True)
    return result

def run_crew_analysis(forensic_result: dict, image_bytes: bytes = None) -> dict:
    """Passa os resultados forenses + imagem pelos agentes especialistas e Supervisor."""
    from crew.forensic_crew import run_forensic_crew
    
    verdict, agent_reports = run_forensic_crew(forensic_result, image_bytes)
    return {
        "supervisor_decision": verdict.decision,
        "supervisor_confidence": verdict.confidence,
        "supervisor_explanation": verdict.explanation,
        "agent_reports": agent_reports,
    }

def main():
    parser = argparse.ArgumentParser(description="Avaliação do detector forense ConvNeXt V2")
    parser.add_argument(
        "--no-crew", 
        action="store_true", 
        help="Desativa o Supervisor CrewAI (default: Ativado)"
    )
    args = parser.parse_args()
    
    # Ativado por padrão agora
    use_crew = not args.no_crew
    
    from app.services.ml_service import init_ml_model
    init_ml_model()
    
    if use_crew:
        print("\nMODO CREWAI ATIVADO - Supervisor analisará cada evidência final\n")
    else:
        print("\nMODO APENAS MOTOR - Sem análise do Supervisor\n")
    
    test_cases = load_ground_truth()
    if not test_cases:
        return

    results = []
    tp = fp = tn = fn = 0

    for case in test_cases:
        print(f"ANALISANDO: {case['path'].name}")
        try:
            api_result = analyze_local_image(case["path"])
            
            # Se Crew estiver ativo, a decisão final vem do Supervisor
            if use_crew:
                with open(case["path"], "rb") as img_file:
                    img_bytes_for_crew = img_file.read()
                crew_result = run_crew_analysis(api_result, img_bytes_for_crew)
                
                final_decision = crew_result["supervisor_decision"]
                final_confidence = crew_result["supervisor_confidence"]
                print(f"  -> Veredito: {final_decision} ({final_confidence}% conf)")
            else:
                final_decision = api_result.get("classification", "Incerto")
                print(f"  -> Motor: {final_decision}")

            pred_binary = CLASS_TO_LABEL.get(final_decision, 0) 
            true_bin = case["true_binary"]
            
            if pred_binary == 1 and true_bin == 1: tp += 1
            elif pred_binary == 1 and true_bin == 0: fp += 1
            elif pred_binary == 0 and true_bin == 0: tn += 1
            elif pred_binary == 0 and true_bin == 1: fn += 1
            
            row = {
                "filename": case["path"].relative_to(TEST_IMAGES_DIR),
                "true_label": case["true_label"],
                "predicted_class": final_decision,
                "fake_score": api_result.get("fake_score", 0),
                "ml_score": api_result.get("ml_score", 0),
                "prnu_var": api_result.get("prnu_var", 0),
                "is_screenshot": api_result.get("is_screenshot", False),
                "absolute_trigger": api_result.get("absolute_trigger", ""),
            }
            
            if use_crew:
                row["supervisor_explanation"] = crew_result["supervisor_explanation"]
                
            results.append(row)
            
        except Exception as e:
            print(f"Erro na imagem {case['path'].name}: {e}")
            continue

    # Salva resultados
    output_file = OUTPUT_CSV
    if results:
        with open(output_file, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=results[0].keys())
            writer.writeheader()
            writer.writerows(results)

    total = tp + tn + fp + fn
    if total == 0:
        print("Nenhuma imagem processada.")
        return

    accuracy = (tp + tn) / total
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0

    print("\n" + "="*60)
    print(f"RESULTADOS DA AVALIAÇÃO [CONVNEXT V2]")
    print(f"Total imagens: {total}")
    print(f"Acurácia:     {accuracy:.3f}")
    print(f"Precisão:    {precision:.3f}")
    print(f"Recall:       {recall:.3f}")
    print("="*60)
    print(f"Detalhes salvos em: {output_file.name}")

if __name__ == "__main__":
    main()

if __name__ == "__main__":
    main()