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

CLASS_TO_LABEL = {
    # Classificações da Matriz 2D e Motor Calibrado
    "Provável IA": 1,
    "Gerada por IA": 1,
    "IA (Aberrações Biológicas)": 1,
    "IA (Com Edição de Photoshop)": 1,
    "IA (Grid de Frequência Detectado)": 1,
    
    "Provável real": 0,
    "Câmera Real": 0,
    "Real (Autenticidade de Hardware)": 0,
    "Real (Com Edição de Photoshop)": 0,
    "Provável real (Possível Edição Leve)": 0,
    "Manipulação Humana (Photoshop)": 0,
    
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
                "true_binary": 1 if row["label"].strip().lower() == "ia" else 0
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
    parser = argparse.ArgumentParser(description="Avaliação do detector forense de IA")
    parser.add_argument(
        "--crew", 
        action="store_true", 
        help="Ativa o Supervisor CrewAI para análise complementar"
    )
    args = parser.parse_args()
    
    from app.services.ml_service import init_ml_model
    init_ml_model()
    
    if args.crew:
        print("\nMODO CREWAI ATIVADO - Supervisor analisara cada imagem\n")
    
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
            
            row = {
                "filename": case["path"].relative_to(TEST_IMAGES_DIR),
                "true_label": case["true_label"],
                "predicted_class": pred_class,
                "fake_score": api_result.get("fake_score", 0),
                "source_score": api_result.get("source_score", 0),
                "tampering_score": api_result.get("tampering_score", 0),
                "ml_score": api_result.get("ml_score", 0),
                "ela_score": api_result.get("ela_score", 0),
                "prnu_var": api_result.get("prnu_var", 0),
                "cfa_grad": api_result.get("cfa_grad", 0),
                "laplace_var": api_result.get("laplace_var", 0),
                "rotation_stress": api_result.get("rotation_stress_score", 0),
                "cmfd_features": api_result.get("cmfd_features", 0),
                "anatomy_score": api_result.get("anatomy_score", 0),
                "is_screenshot": api_result.get("is_screenshot", False),
                "absolute_trigger": api_result.get("absolute_trigger", ""),
                "disqualified_tests": " | ".join(api_result.get("disqualified_tests", []) or []),
            }
            
            # Modo CrewAI: adiciona colunas do Supervisor + Agentes
            if args.crew:
                # Lê os bytes da imagem para os agentes especialistas
                with open(case["path"], "rb") as img_file:
                    img_bytes_for_crew = img_file.read()
                crew_result = run_crew_analysis(api_result, img_bytes_for_crew)
                row["supervisor_decision"] = crew_result["supervisor_decision"]
                row["supervisor_confidence"] = crew_result["supervisor_confidence"]
                row["supervisor_explanation"] = crew_result["supervisor_explanation"]
                print(f"  → Supervisor: {crew_result['supervisor_decision']} "
                      f"({crew_result['supervisor_confidence']}% confiança)")
                
            results.append(row)
            
        except Exception as e:
            print(f"Erro na imagem {case['path'].name}: {e}")
            continue

    # Salva resultados detalhados
    output_file = OUTPUT_CSV
    if args.crew:
        output_file = Path(__file__).parent / "evaluation_results_crew.csv"
        
    if results:
        with open(output_file, "w", encoding="utf-8", newline="") as f:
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
    mode_label = "CREWAI + FORENSE" if args.crew else "FORENSE (LEGADO)"
    print(f"RESULTADOS DA AVALIAÇÃO [{mode_label}]")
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
    print(f"Resultados detalhados salvos em: {output_file.name}")

if __name__ == "__main__":
    main()