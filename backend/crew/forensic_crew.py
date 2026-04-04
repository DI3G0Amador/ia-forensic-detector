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
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional
from PIL import Image

from agents.base_agent import create_groq_llm
from agents.supervisor_agent import SupervisorVerdict, SUPERVISOR_BACKSTORY
from agents.manager_agent import run_manager_analysis
from app.core.config import settings
from app.schemas.agent_reports import AgentReport
from tools.ela_tool import run_ela_analysis
from tools.fft_prnu_tool import run_noise_fft_analysis
from tools.metadata_tool import run_metadata_analysis
from tools.vit_tool import run_vit_analysis
from tools.cmfd_tool import analyze_cloning_cmfd
from tools.biometria_tool import analyze_anatomy

logger = logging.getLogger(__name__)

_SPECIALIST_MAX_WORKERS = min(6, max(2, (os.cpu_count() or 2)))
_SPECIALIST_EXECUTOR = ThreadPoolExecutor(
    max_workers=_SPECIALIST_MAX_WORKERS,
    thread_name_prefix="agent",
)


def run_forensic_crew(
    forensic_data: dict, image_data: Optional[bytes] = None
) -> tuple[SupervisorVerdict, list[dict]]:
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
        logger.info(
            f"Manager Certeiro: resposta imediata ({manager_decision.quick_report.explanation[:60]}...)"
        )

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
            img.load()  # <-- OBRIGA A DESCARREGAR NA RAM (THREAD-SAFE)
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
        verdict = _run_supervisor(
            forensic_data, agent_reports, forced_decision, forced_score
        )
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

    futures = {
        _SPECIALIST_EXECUTOR.submit(run_ela_analysis, img): "ELA",
        _SPECIALIST_EXECUTOR.submit(run_noise_fft_analysis, img): "Noise/FFT",
        _SPECIALIST_EXECUTOR.submit(run_metadata_analysis, img): "Metadata",
        _SPECIALIST_EXECUTOR.submit(run_vit_analysis, img): "ViT",
        _SPECIALIST_EXECUTOR.submit(analyze_cloning_cmfd, img): "Cloning CMFD",
        _SPECIALIST_EXECUTOR.submit(analyze_anatomy, img): "Facial Anatomy",
    }

    for future in as_completed(futures):
        agent_name = futures[future]
        try:
            report = future.result(timeout=30)
            reports.append(report)
            logger.info(
                f"  ✓ {agent_name}: score={report.score}, conf={report.confidence}%"
            )
        except Exception as e:
            logger.warning(f"  ✗ {agent_name} falhou: {e}")
            reports.append(
                AgentReport(
                    agent_name=f"{agent_name} Specialist",
                    score=0.5,
                    confidence=0,
                    explanation=f"Agente {agent_name} falhou: {e}",
                    raw_metrics={"error": str(e)},
                )
            )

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
ELA: {forensic_data.get("ela_score", "?")} | ML(ViT): {forensic_data.get("ml_score", "?")}
PRNU: {forensic_data.get("prnu_var", "?")} | CFA: {forensic_data.get("cfa_grad", "?")}
"""

    # Sprint 9 & 10: Engenharia de Prompt Dinâmico (Absoluto/Relativo/Desqualificados)
    absolute_trigger = forensic_data.get("absolute_trigger")
    disqualified_tests = forensic_data.get("disqualified_tests", [])

    tier_context = ""
    if absolute_trigger == "immunity":
        tier_context = "REGRA ABSOLUTA (TIER 1) ACIONADA... (hardware real)"
        tier_context = "REGRA ABSOLUTA (TIER 1) ACIONADA: A decisão foi cravada porque um Selo Criptográfico de Hardware (MakerNotes) inalterável foi detectado. Essa é a maior prova processual de que a foto é autenticada por hardware Real (Sony/Apple/Nikon). Explique que os outros relatórios servem de contexto, mas o Selo define o Veredito."
    elif absolute_trigger == "cmfd":
        tier_context = "REGRA ABSOLUTA (TIER 1) ACIONADA: A decisão foi cravada porque o algoritmo detectou Clonagem de Pixels e Vetores Idênticos. Essa é a maior prova processual de Fraude e Manipulação Humana (Photoshop). Explique que é estatisticamente impossível na vida real haver duas áreas 100% idênticas, travando o Veredito."
    elif absolute_trigger == "anatomy":
        tier_context = "REGRA ABSOLUTA (TIER 1) ACIONADA: A decisão foi cravada porque falhas grotescas na micro-anatomia biométrica (pupilas ovais ou simetria ocular impossível de MediaPipe) testaram positivo. Essa é a maior prova da atualidade de alucinação de IA (Midjourney/DALL-E). Explique como os geradores falham na matemática do corpo humano."
    else:
        tier_context = """SISTEMA DE PESOS EM CONJUNTO (TIER 2): A imagem não engatilhou regras absolutas matadoras, então o julgamento foi colegiado. 
PESOS DE IMPORTÂNCIA ESTABELECIDOS NESTE LAUDO:
1. PESO MÁXIMO (Voto de Minerva): ML ViT Specialist (rede neural avançada) e ELA Specialist (Consistência da Compressão JPEG).
2. PESO DE SUPORTE (Confirmação): PRNU/FFT (Física de Silício) e Metadados Comuns.
Explique detalhadamente como a soma dessas evidências relativas fez a balança pender para a Decisão Oficial, citando diretamente os agentes de Peso Máximo."""

    # Se há provas corrompidas, ordenamos que o juiz as descarte verbalmente.
    disqualified_context = ""
    if disqualified_tests:
        disq_list = "\n".join([f"- {d}" for d in disqualified_tests])
        disqualified_context = f"""
!!! ATENÇÃO: REJEIÇÃO DE ANOMALIAS (OUTLIERS) !!!
O sistema estatístico invalidou as seguintes evidências por serem completamente discrepantes do Consenso Maioritário (Falsos Positivos):
{disq_list}
OBRIGAÇÃO: Você DEVE citar explicitamente no laudo que estes testes foram ignorados matematicamente para evitar a contaminação do Veredito final.
"""

    messages = [
        (
            "system",
            SUPERVISOR_BACKSTORY
            + f"""

REGRA CRÍTICA: A Decisão Oficial ("{forced_decision}") já foi matematicamente travada pelo Motor de Inferência Central.
Sua tarefa NÃO é investigar — é EXPLICAR e SINTETIZAR essa Decisão.

INSTRUÇÕES DO JUIZADO FORENSE:
{tier_context}
{disqualified_context}

Use os relatórios dos agentes anexos abaixo para construir a sua Decisão amarrando os fatos sem contrariar a decisão oficial.""",
        ),
        (
            "human",
            f"""O motor forense determinou: "{forced_decision}" (fake_score={forced_score}).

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
}}""",
        ),
    ]

    # Retry com Exponential Backoff + Fallback Cerebras → Groq
    import time as _time

    max_retries = 3
    backoff_delays = [5, 15, 30]

    response = None
    switched_to_groq_after_not_found = False
    for attempt in range(max_retries + 1):
        try:
            response = llm.invoke(messages)
            break
        except Exception as e:
            error_str = str(e)
            error_lower = error_str.lower()
            is_rate_limit = "429" in error_str or "rate_limit" in error_lower
            is_model_not_found = "model_not_found" in error_lower or (
                "404" in error_str and "model" in error_lower
            )

            if is_model_not_found and not switched_to_groq_after_not_found:
                try:
                    from langchain_groq import ChatGroq

                    groq_key = settings.GROQ_API_KEY
                    groq_model = settings.GROQ_MODEL or "llama-3.3-70b-versatile"
                    if groq_key:
                        logger.warning(
                            "Modelo do Cerebras indisponível. Trocando para Groq (%s)...",
                            groq_model,
                        )
                        llm = ChatGroq(
                            api_key=groq_key,
                            model=groq_model,
                            temperature=0.1,
                            max_tokens=1024,
                        )
                        switched_to_groq_after_not_found = True
                        continue
                except Exception as switch_error:
                    logger.warning(
                        "Falha ao trocar para Groq após model_not_found: %s",
                        switch_error,
                    )

            if is_rate_limit:
                if attempt < max_retries:
                    wait = backoff_delays[attempt]
                    logger.warning(
                        f"Rate limit LLM (tentativa {attempt + 1}/{max_retries}). Aguardando {wait}s..."
                    )
                    _time.sleep(wait)

                    # Na 2ª tentativa, tenta trocar para Groq se estávamos no Cerebras
                    if attempt == 1:
                        try:
                            from langchain_groq import ChatGroq

                            groq_key = settings.GROQ_API_KEY
                            groq_model = (
                                settings.GROQ_MODEL or "llama-3.3-70b-versatile"
                            )
                            if groq_key:
                                logger.warning(
                                    "Trocando para Groq (fallback) após rate limit do Cerebras..."
                                )
                                llm = ChatGroq(
                                    api_key=groq_key,
                                    model=groq_model,
                                    temperature=0.1,
                                    max_tokens=1024,
                                )
                        except Exception:
                            pass  # Mantém o LLM original
                else:
                    logger.error(
                        f"Rate limit: todas as {max_retries} tentativas esgotadas."
                    )
                    raise
            else:
                raise

    if response is None:
        raise RuntimeError("Supervisor LLM não retornou resposta")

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


def _fallback_verdict(
    forensic_data: dict, agent_reports: list[AgentReport]
) -> SupervisorVerdict:
    """Fallback quando o Groq não está disponível."""
    classification = forensic_data.get("classification", "Incerto")
    fake_score = forensic_data.get("fake_score", 0.0)
    confidence = (
        int(fake_score * 100)
        if classification == "Provável IA"
        else int((1 - fake_score) * 100)
    )

    agent_explanations = (
        "; ".join([r.explanation for r in agent_reports])
        if agent_reports
        else "Sem relatórios."
    )

    return SupervisorVerdict(
        decision=classification,
        confidence=max(0, min(100, confidence)),
        explanation=f"Classificação do motor forense: {agent_explanations}",
        justification=f"Fallback: fake_score={fake_score}",
    )
