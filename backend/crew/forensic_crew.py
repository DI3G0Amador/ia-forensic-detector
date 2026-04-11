"""
forensic_crew.py — Orquestração otimizada do sistema forense (Sprint refatorado).

APÓS REFATORAÇÃO:
- O forense.py já executa TODOS os cálculos pesados (ELA, PRNU, ML, CMFD, Anatomia)
- Este arquivo agora apenas FORMATA os resultados usando as câmaras
- Única chamada LLM: o Supervisor que sintetiza o laudo final

Fluxo otimizado:
1. Recebe forensic_data (dados já calculados pelo forense.py)
2. Executa câmaras (instantâneo - apenas formatação)
3. Chama LLM Supervisor uma única vez
"""

import json
import logging
from typing import Optional

from agents.base_agent import create_groq_llm
from agents.supervisor_agent import SupervisorVerdict
from app.core.config import settings
from app.schemas.agent_reports import AgentReport
from crew.chambers import format_chambers_for_llm, run_all_chambers
from tools.ela_tool import run_ela_analysis
from tools.cmfd_tool import analyze_cloning_cmfd
from tools.fft_prnu_tool import run_noise_fft_analysis
from tools.metadata_tool import run_metadata_analysis
from tools.vit_tool import run_vit_analysis
from tools.biometria_tool import analyze_anatomy
from tools.laplace_tool import run_laplace_analysis
from tools.rotation_tool import run_rotation_analysis
from tools.statistical_tool import run_statistical_analysis

logger = logging.getLogger(__name__)


def run_forensic_crew(
    forensic_data: dict, image_data: Optional[bytes] = None
) -> tuple[SupervisorVerdict, list[dict]]:
    """
    Orquestração otimizada do pipeline forense.

    Agora usando o padrão Bypass: as ferramentas recebem os dados
    pré-computados do forense.py e apenas formatam a interpretação.

    Args:
        forensic_data: Output de analyze_image() do forense.py (já contém todas as métricas)
        image_data: Bytes da imagem original (não usado anymore - mantido para compatibilidade)

    Returns:
        Tupla (SupervisorVerdict, lista de AgentReports serializados).
    """
    agent_reports: list[AgentReport] = []

    # ===== FASE 1: Executar as ferramentas com Bypass (apenas formatação) =====
    logger.info("Executando ferramentas com bypass (dados pré-computados)...")

    # Todas as tools recebem img=None e precomputed=forensic_data
    # Elas pulam o cálculo pesado e apenas formatam a interpretação
    # Fase 4: Adicionadas Laplace e Rotation
    # Fase 6 (Sprint 13): Adicionada análise estatística
    reports = [
        run_ela_analysis(img=None, precomputed=forensic_data),
        run_noise_fft_analysis(img=None, precomputed=forensic_data),
        run_metadata_analysis(img=None, precomputed=forensic_data),
        run_vit_analysis(img=None, precomputed=forensic_data),
        analyze_cloning_cmfd(img=None, precomputed=forensic_data),
        analyze_anatomy(img=None, precomputed=forensic_data),
        run_laplace_analysis(img=None, precomputed=forensic_data),
        run_rotation_analysis(img=None, precomputed=forensic_data),
        run_statistical_analysis(img=None, precomputed=forensic_data),
    ]

    agent_reports.extend(reports)

    for r in agent_reports:
        logger.info(f"  ✓ {r.agent_name}: score={r.score}, conf={r.confidence}%")

    # ===== FASE 2: Supervisor LLM =====
    forced_decision = forensic_data.get("classification", "Incerto")
    forced_score = forensic_data.get("fake_score", 0.0)

    reports_dicts = [r.model_dump() for r in agent_reports]

    if _should_skip_llm(forensic_data):
        logger.info("Pulando chamada ao LLM Supervisor por alta confiança do motor.")
        verdict = _fast_supervisor_verdict(forensic_data, agent_reports)
        return verdict, reports_dicts

    try:
        verdict = _run_supervisor(
            forensic_data, agent_reports, forced_decision, forced_score
        )
    except Exception as e:
        logger.warning(f"Supervisor falhou: {e}")
        verdict = _fallback_verdict(forensic_data, agent_reports)

    return verdict, reports_dicts


def _should_skip_llm(forensic_data: dict) -> bool:
    absolute_trigger = forensic_data.get("absolute_trigger")
    if absolute_trigger in {"immunity", "cmfd", "anatomy", "signature"}:
        return True

    # Skip if we have a known AI signature (instant detection)
    if forensic_data.get("known_ai_signature"):
        return True

    source_score = float(forensic_data.get("source_score", 0.0) or 0.0)
    tampering_score = float(forensic_data.get("tampering_score", 0.0) or 0.0)
    classification = forensic_data.get("classification", "")
    fake_score = float(forensic_data.get("fake_score", 0.0) or 0.0)
    ml_score = float(forensic_data.get("ml_score", 0.0) or 0.0)

    # High confidence IA detection - skip LLM
    if (
        classification in {"IA Detectada", "Manipulação Suspeita"}
        and source_score >= 0.60
    ):
        return True

    # High confidence Real detection - skip LLM
    if (
        classification == "Proveniência Real"
        and source_score <= 0.25
        and tampering_score <= 0.35
    ):
        return True

    # Clear fraud detection - skip LLM
    if (
        classification == "Fraude Digital (Clonagem Detectada)"
        and tampering_score >= 0.60
    ):
        return True

    # Very high ML confidence (either direction) - skip LLM
    if ml_score >= 0.90 or ml_score <= 0.05:
        return True

    # Very clear fake score (either extreme) - skip LLM
    if fake_score >= 0.75 or fake_score <= 0.15:
        return True

    return False


def _fast_supervisor_verdict(
    forensic_data: dict, agent_reports: list[AgentReport]
) -> SupervisorVerdict:
    classification = forensic_data.get("classification", "Incerto")
    source_score = float(forensic_data.get("source_score", 0.0) or 0.0)
    tampering_score = float(forensic_data.get("tampering_score", 0.0) or 0.0)
    combined_summary = forensic_data.get("combined_summary", "")
    combined_verdict = forensic_data.get("combined_verdict", classification)
    dominant = ", ".join(forensic_data.get("dominant_signals", []) or [])
    suppressed = ", ".join(forensic_data.get("suppressed_signals", []) or [])

    confidence_base = max(source_score, tampering_score)
    confidence = int(max(60, min(98, confidence_base * 100)))

    explanation = (
        combined_summary or f"A leitura matricial do motor indica: {combined_verdict}."
    )
    if dominant:
        explanation += f" Sinais dominantes: {dominant}."
    if suppressed:
        explanation += f" Sinais suprimidos: {suppressed}."

    justification = (
        f"Fast-path supervisor: classification={classification}, "
        f"source_score={source_score:.4f}, tampering_score={tampering_score:.4f}"
    )

    return SupervisorVerdict(
        decision=classification,
        confidence=confidence,
        explanation=explanation,
        justification=justification,
    )


def _run_supervisor(
    forensic_data: dict,
    agent_reports: list[AgentReport],
    forced_decision: str,
    forced_score: float,
) -> SupervisorVerdict:
    """Chama o LLM para sintetizar os relatórios das câmaras."""

    llm = create_groq_llm()

    # Formatamos os relatórios das câmaras para o LLM
    chambers_text = format_chambers_for_llm(forensic_data)

    # Formata os relatórios individuais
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
ELA Origem: {forensic_data.get("ela_origin", "?")} | ELA Edição: {forensic_data.get("ela_tampering", "?")}
FFT Origem: {forensic_data.get("fft_origin", "?")} | FFT Edição: {forensic_data.get("fft_tampering", "?")}
"""

    absolute_trigger = forensic_data.get("absolute_trigger")
    disqualified_tests = forensic_data.get("disqualified_tests", [])

    tier_context = ""
    if absolute_trigger == "immunity":
        tier_context = "REGRA ABSOLUTA (TIER 1) ACIONADA: A decisão foi cravada porque um Selo Criptográfico de Hardware (MakerNotes) inalterável foi detectado. Essa é a maior prova processual de que a foto é autenticada por hardware Real (Sony/Apple/Nikon). Explique que os outros relatórios servem de contexto, mas o Selo define o Veredito."
    elif absolute_trigger == "cmfd":
        tier_context = "REGRA ABSOLUTA (TIER 1) ACIONADA: A decisão foi cravada porque o algoritmo detectou Clonagem de Pixels e Vetores Idênticos. Essa é a maior prova processual de Fraude e Manipulação Humana (Photoshop). Explique que é estatisticamente impossível na vida real haver duas áreas 100% idênticas, travando o Veredito."
    elif absolute_trigger == "anatomy":
        tier_context = "REGRA ABSOLUTA (TIER 1) ACIONADA: A decisão foi cravada porque falhas grotescas na micro-anatomia biométrica (pupilas ovais ou simetria ocular impossível de MediaPipe) testaram positivo. Essa é a maior prova da atualidade de alucinação de IA (Midjourney/DALL-E). Explique como os geradores falham na matemática do corpo humano."
    else:
        tier_context = """SISTEMA DE PESOS DA MATRIZ 2D (TIER 2): A imagem é julgada pelo equilíbrio entre ORIGEM (de onde os pixels vieram) e INTEGRIDADE (o que foi feito com eles).
PESOS DE IMPORTÂNCIA DO CONJUNTO:
1. ORIGEM e INTEGRIDADE são eixos diferentes. Edição não prova IA; ausência de edição também não prova câmera real.
2. PRNU/CFA/FFT/ELA ajudam a medir física e consistência, mas um único sinal favorável a câmera não basta para declarar 'Real' em casos limítrofes.
3. ViT ML é evidência importante, porém falhas do modelo não devem ser reescritas como prova de autenticidade.
4. DNA ESTATÍSTICO (Kurtosis, LBP, Entropia): Este é um 'booster' ortogonal que analisa a distribuição matemática dos pixels. Se 2+ sinais estatísticos convergirem numa zona de incerteza (score 0.4-0.65), você DEVE enfatizar que houve uma 'convergência matemática de anomalias' - isso é evidência forte de padrões sintéticos.
OBRIGAÇÃO: Se a Matriz 2D indicar ambiguidade ou sinais conflitantes, descreva explicitamente a imagem como limítrofe/inconclusiva em origem técnica, mesmo respeitando o veredito oficial travado pelo motor."""

    # Add statistical signals context if present
    stat_signals = forensic_data.get("stat_signals", [])
    stat_context = ""
    if stat_signals:
        stat_context = f"""
!!! ATENÇÃO: SINAIS ESTATÍSTICOS DETECTADOS !!!
O sistema detectou {len(stat_signals)} sinais estatísticos anômalos: {", ".join(stat_signals)}.
Se o 'Booster Estatístico' foi ativado (indicado nos dominant_signals), você DEVE mencionar no laudo que 
'houve convergência matemática de anomalias' na distribuição dos pixels - isso é evidência adicional de padrões sintéticos.
"""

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
            """Você é o Perito Chefe de um laboratório forense digital especializado em detectar imagens geradas por Inteligência Artificial.

Sua tarefa é receber os relatórios técnicos das Câmaras de Análise e produzir um laudo forense claro, fundamentado e explicável.

REGRA DE OURO: Você deve separar 'ORIGEM' (IA vs Câmera) de 'INTEGRIDADE' (Original vs Editada). Uma foto de câmera real muito editada continua sendo uma foto 'Real' (não IA). Da mesma forma, falta de prova de IA não é prova automática de câmera real.

INSTRUÇÕES DO JUIZADO FORENSE:
{tier_context}
{disqualified_context}
{stat_context}

Use os relatórios das câmaras e a Matriz 2D abaixo para construir a sua Decisão amarrando os fatos sem contrariar o veredito oficial travado pelo motor.
Placar de Origem IA (source_score): {source_score}
Placar de Integridade (tampering_score): {tampering_score}
""".format(
                forced_decision=forced_decision,
                tier_context=tier_context,
                disqualified_context=disqualified_context,
                stat_context=stat_context,
                source_score=forensic_data.get("source_score", 0),
                tampering_score=forensic_data.get("tampering_score", 0),
            ),
        ),
        (
            "human",
            f"""O motor forense determinhou: "{forced_decision}" (fake_score={forced_score}).

{chambers_text}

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
                            pass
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
    # Remove caracteres de controle (0-31) que quebram o json.loads
    import re as _re

    cleaned = _re.sub(r"[\x00-\x1f\x7f-\x9f]", "", cleaned)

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
    """Fallback quando o LLM não está disponível."""
    classification = forensic_data.get("classification", "Incerto")
    fake_score = forensic_data.get("fake_score", 0.0)
    positive_labels = {
        "IA Detectada",
        "Manipulação Suspeita",
        "Fraude Digital (Clonagem Detectada)",
        "IA (Anomalia Biológica)",
    }
    confidence = (
        int(fake_score * 100)
        if classification in positive_labels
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
