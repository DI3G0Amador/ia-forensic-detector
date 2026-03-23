"""
forensic_crew.py — Orquestração do sistema multi-agentes (Sprint 3).

Fluxo de 3 fases:
1. MANAGER CERTEIRO: Análise rápida. Se convergência total → responta imediata.
2. ESPECIALISTAS (4 em paralelo): ELA, Noise/FFT, Metadata, ViT.
3. SUPERVISOR LLM (Groq): Sintetiza todos os relatórios em explicação rica.

A DECISÃO FINAL sempre vem do forense.py (nunca é sobrescrita).
"""
import io
import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image

from agents.base_agent import create_groq_llm
from agents.supervisor_agent import SupervisorVerdict, SUPERVISOR_BACKSTORY
from agents.manager_agent import run_manager_analysis
from app.schemas.agent_reports import AgentReport
from tools.ela_tool import run_ela_analysis
from tools.fft_prnu_tool import run_noise_fft_analysis
from tools.metadata_tool import run_metadata_analysis
from tools.vit_tool import run_vit_analysis

logger = logging.getLogger(__name__)


def run_forensic_crew(forensic_data: dict, image_data: bytes = None) -> tuple[SupervisorVerdict, list[dict]]:
    """
    Executa o pipeline completo de 3 fases.
    
    Args:
        forensic_data: Output de analyze_image().
        image_data: Bytes da imagem original.
        
    Returns:
        Tupla (SupervisorVerdict, lista de AgentReports serializados).
    """
    agent_reports: list[AgentReport] = []
    
    # ===== FASE 1: MANAGER CERTEIRO =====
    manager_decision = run_manager_analysis(forensic_data)
    agent_reports.append(manager_decision.quick_report)
    
    if not manager_decision.should_delegate:
        # Caso óbvio — responde direto sem gastar Groq
        logger.info(f"Manager Certeiro: resposta imediata ({manager_decision.quick_report.explanation[:60]}...)")
        
        forced_decision = forensic_data.get("classification", "Incerto")
        verdict = SupervisorVerdict(
            decision=forced_decision,
            confidence=manager_decision.quick_report.confidence,
            explanation=manager_decision.quick_report.explanation,
            justification=f"Resposta imediata do Manager: {manager_decision.quick_report.raw_metrics.get('shortcut', 'unknown')}",
        )
        return verdict, [r.model_dump() for r in agent_reports]
    
    # ===== FASE 2: ESPECIALISTAS EM PARALELO =====
    logger.info("Manager delegou → rodando 4 especialistas em paralelo...")
    
    img = None
    if image_data:
        try:
            img = Image.open(io.BytesIO(image_data))
            img = Image.open(io.BytesIO(image_data))  # Reopen after verify
        except Exception as e:
            logger.warning(f"Falha ao abrir imagem: {e}")
    
    if img:
        specialist_reports = _run_specialists_parallel(img)
        agent_reports.extend(specialist_reports)
    
    # ===== FASE 3: SUPERVISOR LLM =====
    forced_decision = forensic_data.get("classification", "Incerto")
    forced_score = forensic_data.get("fake_score", 0.0)
    
    reports_dicts = [r.model_dump() for r in agent_reports]
    
    try:
        verdict = _run_supervisor(forensic_data, agent_reports, forced_decision, forced_score)
    except Exception as e:
        logger.warning(f"Supervisor falhou: {e}")
        verdict = _fallback_verdict(forensic_data, agent_reports)
    
    return verdict, reports_dicts


def _run_specialists_parallel(img: Image.Image) -> list[AgentReport]:
    """
    Roda os 4 agentes especialistas em paralelo usando ThreadPoolExecutor.
    Cada agente é independente e não depende do resultado dos outros.
    """
    reports = []
    
    with ThreadPoolExecutor(max_workers=4, thread_name_prefix="agent") as executor:
        futures = {
            executor.submit(run_ela_analysis, img): "ELA",
            executor.submit(run_noise_fft_analysis, img): "Noise/FFT",
            executor.submit(run_metadata_analysis, img): "Metadata",
            executor.submit(run_vit_analysis, img): "ViT",
        }
        
        for future in as_completed(futures):
            agent_name = futures[future]
            try:
                report = future.result(timeout=30)
                reports.append(report)
                logger.info(f"  ✓ {agent_name}: score={report.score}, conf={report.confidence}%")
            except Exception as e:
                logger.warning(f"  ✗ {agent_name} falhou: {e}")
                reports.append(AgentReport(
                    agent_name=f"{agent_name} Specialist",
                    score=0.5,
                    confidence=0,
                    explanation=f"Agente {agent_name} falhou: {e}",
                    raw_metrics={"error": str(e)},
                ))
    
    return reports


def _run_supervisor(
    forensic_data: dict, 
    agent_reports: list[AgentReport],
    forced_decision: str,
    forced_score: float,
) -> SupervisorVerdict:
    """Chama o Groq LLM para sintetizar todos os relatórios."""
    
    llm = create_groq_llm()
    
    # Formata os relatórios
    reports_text = ""
    for r in agent_reports:
        reports_text += f"""
--- Relatório: {r.agent_name} ---
Score de suspeita IA: {r.score} (0=real, 1=IA)
Confiança: {r.confidence}%
Análise: {r.explanation}
Métricas: {r.raw_metrics}
"""
    
    forense_text = f"""
--- Motor Forense Calibrado (analyze_image) ---
Decisão OFICIAL: {forced_decision}
Fake Score: {forced_score}
ELA: {forensic_data.get('ela_score', '?')} | ML(ViT): {forensic_data.get('ml_score', '?')}
PRNU: {forensic_data.get('prnu_var', '?')} | CFA: {forensic_data.get('cfa_grad', '?')}
"""
    
    messages = [
        ("system", SUPERVISOR_BACKSTORY + """

REGRA CRÍTICA: A decisão "{forced_decision}" já foi determinada pelo motor forense calibrado.
Sua tarefa NÃO é decidir — é EXPLICAR a decisão.
Use os relatórios dos agentes para construir uma explicação rica e detalhada.
Quando agentes discordam, explique as nuances sem mudar a decisão.
PESOS DE IMPORTÂNCIA (do mais para o menos relevante):
1. Convergência entre agentes (se todos concordam, alta confiança)
2. ML ViT (rede neural treinada especificamente)
3. ELA (análise de compressão — forte indicador)
4. PRNU/CFA (física do sensor — evidência de câmera real)
5. Metadados (EXIF/C2PA — forte se presente, neutro se ausente)""".replace("{forced_decision}", forced_decision)),
        ("human", f"""O motor forense determinou: "{forced_decision}" (fake_score={forced_score}).

Relatórios dos agentes:
{reports_text}

Dados do motor:
{forense_text}

Responda EXCLUSIVAMENTE em JSON:
{{
    "decision": "{forced_decision}",
    "confidence": <0-100>,
    "explanation": "<explicação rica em português>",
    "justification": "<resumo técnico>"
}}"""),
    ]
    
    response = llm.invoke(messages)
    raw = response.content
    
    # Parse JSON
    cleaned = raw.strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}") + 1
    if start >= 0 and end > start:
        cleaned = cleaned[start:end]
    
    data = json.loads(cleaned)
    
    return SupervisorVerdict(
        decision=forced_decision,
        confidence=max(0, min(100, int(data.get("confidence", 50)))),
        explanation=data.get("explanation", "Análise inconclusiva."),
        justification=data.get("justification", ""),
    )


def _fallback_verdict(forensic_data: dict, agent_reports: list[AgentReport]) -> SupervisorVerdict:
    """Fallback quando o Groq não está disponível."""
    classification = forensic_data.get("classification", "Incerto")
    fake_score = forensic_data.get("fake_score", 0.0)
    confidence = int(fake_score * 100) if classification == "Provável IA" else int((1 - fake_score) * 100)
    
    agent_explanations = "; ".join([r.explanation for r in agent_reports]) if agent_reports else "Sem relatórios."
    
    return SupervisorVerdict(
        decision=classification,
        confidence=max(0, min(100, confidence)),
        explanation=f"Classificação do motor forense: {agent_explanations}",
        justification=f"Fallback: fake_score={fake_score}",
    )
