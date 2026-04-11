import argparse
import csv
import sys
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
DEFAULT_OUTPUT_CSV = Path(__file__).parent / "evaluation_results.csv"


# Mapeamento de decisão -> binário (1 = IA/manipulada, 0 = real/incerto)
CLASS_TO_LABEL = {
    # Positivos (IA/Manipulação/Fraude)
    "IA Detectada": 1,
    "Gerada por IA": 1,
    "Provável IA": 1,
    "IA (Anomalia Biológica)": 1,
    "IA (Grid de Frequência Detectado)": 1,
    "IA (Aberrações Biológicas)": 1,
    "Fraude Digital (Clonagem Detectada)": 1,
    "Manipulação Suspeita": 1,
    "Manipulação Humana (Photoshop)": 1,
    "IA (Com Edição de Photoshop)": 1,
    # Negativos (Real/Original)
    "Proveniência Real": 0,
    "Câmera Real": 0,
    "Real (Autenticidade de Hardware)": 0,
    "Real (Com Edição de Photoshop)": 0,
    "Provável real": 0,
    # Indefinidos
    "Incerto": 0,
    "Origem Incerta": 0,
}


def load_ground_truth() -> list[dict]:
    data: list[dict] = []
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
            label = row["label"].strip().lower()
            data.append(
                {
                    "path": path,
                    "true_label": label,
                    "true_binary": 1 if label in ["ia", "ai"] else 0,
                }
            )

    print(f"Carregadas {len(data)} imagens de teste.")
    return data


def to_binary_label(decision: str) -> int:
    if not decision:
        return 0

    if decision in CLASS_TO_LABEL:
        return CLASS_TO_LABEL[decision]

    # Fallback robusto para novos rótulos
    lowered = decision.lower()
    if lowered.startswith("real") or "proveni" in lowered or "câmera real" in lowered:
        return 0

    if "ia" in lowered or "fraude" in lowered or "manipula" in lowered:
        return 1

    return 0


def run_crew_analysis(forensic_result: dict, image_bytes: bytes | None = None) -> dict:
    """Passa os resultados forenses pelos especialistas + Supervisor."""
    from crew.forensic_crew import run_forensic_crew

    verdict, agent_reports = run_forensic_crew(forensic_result, image_bytes)
    return {
        "supervisor_decision": verdict.decision,
        "supervisor_confidence": verdict.confidence,
        "supervisor_explanation": verdict.explanation,
        "agent_reports": agent_reports,
    }


def analyze_simulating_front(
    image_bytes: bytes,
    use_crew: bool,
    auto_confirm_screenshot: bool,
) -> dict:
    """
    Simula o fluxo real do front SEM burocracias de auth/crédito:
    1) Primeira chamada: allow_screenshot=False
    2) Se vier pre-check, opcionalmente confirma e roda novamente com allow_screenshot=True
    3) Opcionalmente roda crew supervisor
    """
    first_pass = analyze_image(image_bytes, allow_screenshot=False)
    precheck_triggered = bool(first_pass.get("requires_confirmation", False))
    screenshot_auto_confirmed = False

    forensic_result = first_pass
    if precheck_triggered and auto_confirm_screenshot:
        forensic_result = analyze_image(image_bytes, allow_screenshot=True)
        screenshot_auto_confirmed = True

    final_decision = forensic_result.get("classification", "Incerto")
    supervisor_confidence = None
    supervisor_explanation = ""

    # Só roda crew quando temos resultado final (não pré-check pendente)
    if use_crew and not forensic_result.get("requires_confirmation", False):
        try:
            crew_result = run_crew_analysis(forensic_result, image_bytes)
            final_decision = crew_result["supervisor_decision"]
            supervisor_confidence = crew_result["supervisor_confidence"]
            supervisor_explanation = crew_result["supervisor_explanation"]
        except Exception as e:
            supervisor_explanation = f"Crew fallback: {e}"

    return {
        "forensic_result": forensic_result,
        "final_decision": final_decision,
        "supervisor_confidence": supervisor_confidence,
        "supervisor_explanation": supervisor_explanation,
        "precheck_triggered": precheck_triggered,
        "screenshot_auto_confirmed": screenshot_auto_confirmed,
    }


def analyze_direct(image_bytes: bytes, use_crew: bool, allow_screenshot: bool) -> dict:
    """Modo legado: chamada direta ao motor (sem simulação de pre-check do front)."""
    forensic_result = analyze_image(image_bytes, allow_screenshot=allow_screenshot)
    final_decision = forensic_result.get("classification", "Incerto")
    supervisor_confidence = None
    supervisor_explanation = ""

    if use_crew and not forensic_result.get("requires_confirmation", False):
        try:
            crew_result = run_crew_analysis(forensic_result, image_bytes)
            final_decision = crew_result["supervisor_decision"]
            supervisor_confidence = crew_result["supervisor_confidence"]
            supervisor_explanation = crew_result["supervisor_explanation"]
        except Exception as e:
            supervisor_explanation = f"Crew fallback: {e}"

    return {
        "forensic_result": forensic_result,
        "final_decision": final_decision,
        "supervisor_confidence": supervisor_confidence,
        "supervisor_explanation": supervisor_explanation,
        "precheck_triggered": bool(forensic_result.get("requires_confirmation", False)),
        "screenshot_auto_confirmed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Avaliação do detector forense (simulação próxima do frontend)"
    )
    parser.add_argument(
        "--mode",
        choices=["frontend", "direct"],
        default="frontend",
        help="frontend = simula fluxo do front (pre-check + confirmação); direct = chamada direta ao motor",
    )
    parser.add_argument(
        "--crew",
        action="store_true",
        help="Ativa o Supervisor Crew (default: desativado para evitar consumo externo)",
    )
    parser.add_argument(
        "--no-auto-confirm-screenshot",
        action="store_true",
        help="No modo frontend, não confirma screenshots automaticamente",
    )
    parser.add_argument(
        "--strict-screenshot-check",
        action="store_true",
        help="No modo direct, usa allow_screenshot=False (pode parar em pre-check)",
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT_CSV),
        help="Caminho do CSV de saída",
    )
    args = parser.parse_args()

    use_crew = args.crew
    auto_confirm_screenshot = not args.no_auto_confirm_screenshot
    allow_screenshot_direct = not args.strict_screenshot_check
    output_file = Path(args.output)

    from app.services.ml_service import init_ml_model

    init_ml_model()

    print("\n" + "=" * 70)
    print(f"MODO: {args.mode.upper()} | CREW: {'ON' if use_crew else 'OFF'}")
    if args.mode == "frontend":
        print(f"AUTO-CONFIRM SCREENSHOT: {'ON' if auto_confirm_screenshot else 'OFF'}")
    else:
        print(
            f"ALLOW_SCREENSHOT (direct): {'ON' if allow_screenshot_direct else 'OFF'}"
        )
    print("=" * 70 + "\n")

    test_cases = load_ground_truth()
    if not test_cases:
        return

    results: list[dict] = []
    tp = fp = tn = fn = 0

    for case in test_cases:
        print(f"ANALISANDO: {case['path'].name}")
        try:
            image_bytes = case["path"].read_bytes()

            if args.mode == "frontend":
                session = analyze_simulating_front(
                    image_bytes=image_bytes,
                    use_crew=use_crew,
                    auto_confirm_screenshot=auto_confirm_screenshot,
                )
            else:
                session = analyze_direct(
                    image_bytes=image_bytes,
                    use_crew=use_crew,
                    allow_screenshot=allow_screenshot_direct,
                )

            forensic_result = session["forensic_result"]
            final_decision = session["final_decision"]
            supervisor_confidence = session["supervisor_confidence"]

            if supervisor_confidence is not None:
                print(
                    f"  -> Motor: {forensic_result.get('classification', 'Incerto')} | Final: {final_decision} ({supervisor_confidence}% conf)"
                )
            else:
                print(
                    f"  -> Motor: {forensic_result.get('classification', 'Incerto')} | Final: {final_decision}"
                )

            pred_binary = to_binary_label(final_decision)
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
                "filename": str(case["path"].relative_to(TEST_IMAGES_DIR)),
                "true_label": case["true_label"],
                "true_binary": true_bin,
                "predicted_class": final_decision,
                "pred_binary": pred_binary,
                "mode": args.mode,
                "crew_enabled": use_crew,
                "precheck_triggered": session["precheck_triggered"],
                "screenshot_auto_confirmed": session["screenshot_auto_confirmed"],
                "classification_motor": forensic_result.get(
                    "classification", "Incerto"
                ),
                "fake_score": forensic_result.get("fake_score", 0),
                "source_score": forensic_result.get("source_score", ""),
                "tampering_score": forensic_result.get("tampering_score", ""),
                "ml_score": forensic_result.get("ml_score", 0),
                "prnu_var": forensic_result.get("prnu_var", 0),
                "stat_kurtosis": forensic_result.get("stat_kurtosis", ""),
                "stat_skewness": forensic_result.get("stat_skewness", ""),
                "stat_entropy": forensic_result.get("stat_entropy", ""),
                "lbp_variance": forensic_result.get("lbp_variance", ""),
                "laplace_var": forensic_result.get("laplace_var", ""),
                "rotation_stress_score": forensic_result.get(
                    "rotation_stress_score", ""
                ),
                "is_screenshot": forensic_result.get("is_screenshot", False),
                "known_ai_signature": forensic_result.get("known_ai_signature", ""),
                "absolute_trigger": forensic_result.get("absolute_trigger", ""),
                "dominant_signals": "|".join(
                    forensic_result.get("dominant_signals", []) or []
                ),
                "suppressed_signals": "|".join(
                    forensic_result.get("suppressed_signals", []) or []
                ),
                "supervisor_confidence": supervisor_confidence or "",
                "supervisor_explanation": session.get("supervisor_explanation", ""),
            }

            results.append(row)

        except Exception as e:
            print(f"Erro na imagem {case['path'].name}: {e}")
            continue

    # Salva resultados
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

    print("\n" + "=" * 70)
    print("RESULTADOS DA AVALIAÇÃO")
    print(f"Total imagens: {total}")
    print(f"TP={tp} | TN={tn} | FP={fp} | FN={fn}")
    print(f"Acurácia:  {accuracy:.3f}")
    print(f"Precisão: {precision:.3f}")
    print(f"Recall:   {recall:.3f}")
    print("=" * 70)
    print(f"Detalhes salvos em: {output_file}")


if __name__ == "__main__":
    main()
