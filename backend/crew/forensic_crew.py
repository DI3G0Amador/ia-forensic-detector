"""
forensic_crew.py — Orquestração otimizada do sistema forense.

APÓS REFATORAÇÃO (Sprint Performance):
- O forense.py já executa TODOS os cálculos pesados (ELA, PRNU, ML, CMFD)
- Este arquivo agora APENAS FORMATA os dados existentes (SEM re-execução de tools)
- Única chamada LLM: o Supervisor que sintetiza o laudo final
- Fast-Path pula o LLM para casos de alta confiança
"""

import json
import logging
from typing import Optional

from agents.base_agent import create_groq_llm
from agents.supervisor_agent import SupervisorVerdict
from app.core.config import settings
from app.schemas.agent_reports import AgentReport
from crew.chambers import format_chambers_for_llm, run_all_chambers

logger = logging.getLogger(__name__)


def run_forensic_crew(
    forensic_data: dict, image_data: Optional[bytes] = None
) -> tuple[SupervisorVerdict, list[dict]]:
    """
    Orquestração ultra-otimizada do pipeline forense (Sprint Performance).

    NÃO executa mais tools - apenas formata os dados pré-computados do forense.py.
    Cria AgentReports diretamente do dicionário (sem chamada de funções).

    Args:
        forensic_data: Output de analyze_image() do forense.py (já contém todas as métricas)
        image_data: Bytes da imagem (não usado - mantido para compatibilidade)

    Returns:
        Tupla (SupervisorVerdict, lista de AgentReports serializados).
    """
    # ===== FASE 1: Criar AgentReports leve a partir de dados pré-computados =====
    # NÃO executa mais as tools - apenas formata os dados existentes
    logger.info("Criando relatórios a partir de dados pré-computados...")

    # Criar AgentReports diretamente do forensic_data (muito mais rápido)
    from app.schemas.agent_reports import AgentReport

    agent_reports = [
        # ELA Report
        AgentReport(
            agent_name="ELA Analyst",
            score=forensic_data.get("ela_tampering", 0.0),
            confidence=70,
            explanation=_format_ela_explanation(forensic_data),
            raw_metrics={
                "ela_tampering": forensic_data.get("ela_tampering", 0),
                "ela_origin": forensic_data.get("ela_origin", 0),
            },
        ),
        # FFT/Noise Report
        AgentReport(
            agent_name="FFT/Noise Analyst",
            score=forensic_data.get("fft_tampering", 0.0),
            confidence=75,
            explanation=_format_fft_explanation(forensic_data),
            raw_metrics={
                "prnu_var": forensic_data.get("prnu_var", 0),
                "cfa_grad": forensic_data.get("cfa_grad", 0),
            },
        ),
        # Metadata Report
        AgentReport(
            agent_name="Metadata Analyst",
            score=0.99 if forensic_data.get("known_ai_signature") else 0.0,
            confidence=95 if forensic_data.get("known_ai_signature") else 30,
            explanation=_format_metadata_explanation(forensic_data),
            raw_metrics={"known_ai_signature": forensic_data.get("known_ai_signature")},
        ),
        # ML Report
        AgentReport(
            agent_name="ML ViT Analyst",
            score=forensic_data.get("ml_score", 0.0),
            confidence=80,
            explanation=_format_ml_explanation(forensic_data),
            raw_metrics={"ml_score": forensic_data.get("ml_score", 0)},
        ),
        # CMFD Report
        AgentReport(
            agent_name="CMFD Analyst",
            score=min(1.0, forensic_data.get("cmfd_features", 0) / 30),
            confidence=70,
            explanation=_format_cmfd_explanation(forensic_data),
            raw_metrics={"cloned_features": forensic_data.get("cmfd_features", 0)},
        ),
        # Laplace Report
        AgentReport(
            agent_name="Laplace Analyst",
            score=forensic_data.get("laplace_anomaly_score", 0.0),
            confidence=65,
            explanation=_format_laplace_explanation(forensic_data),
            raw_metrics={
                "laplace_anomaly_score": forensic_data.get("laplace_anomaly_score", 0)
            },
        ),
        # Biometria Report
        AgentReport(
            agent_name="Biometria Analyst",
            score=1.0 if forensic_data.get("iris_error", 0) > 25 else 0.0,
            confidence=80 if forensic_data.get("iris_error", 0) > 25 else 40,
            explanation=_format_biometria_explanation(forensic_data),
            raw_metrics={
                "iris_error": forensic_data.get("iris_error", 0),
                "anatomy_score": forensic_data.get("anatomy_score", 0),
            },
        ),
        # DNA Estatístico Report
        AgentReport(
            agent_name="DNA Estatístico Analyst",
            score=1.0 if len(forensic_data.get("stat_signals", [])) >= 2 else 0.0,
            confidence=75 if len(forensic_data.get("stat_signals", [])) >= 2 else 30,
            explanation=_format_statistical_explanation(forensic_data),
            raw_metrics={
                "stat_kurtosis": forensic_data.get("stat_kurtosis", 0),
                "lbp_variance": forensic_data.get("lbp_variance", 0),
                "stat_signals": forensic_data.get("stat_signals", []),
            },
        ),
        # Deepfake Analyst (Sprint 14)
        AgentReport(
            agent_name="Deepfake Analyst",
            score=forensic_data.get("deepfake_score", 0.0),
            confidence=90 if forensic_data.get("deepfake_face_detected", False) else 0,
            explanation=_format_deepfake_explanation(forensic_data),
            raw_metrics={
                "deepfake_score": forensic_data.get("deepfake_score", 0),
                "deepfake_signals": forensic_data.get("deepfake_signals", []),
                "face_detected": forensic_data.get("deepfake_face_detected", False),
            },
        ),
    ]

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
    """
    Fast-Path: Decide se devemos pular a chamada ao LLM Supervisor (Groq/Cerebras).
    Otimizado para economia de tokens e latência ultra-baixa em casos claros.
    """
    # 1. Gatilhos Absolutos (Tier 1 - Incontestável)
    absolute_trigger = forensic_data.get("absolute_trigger")
    if absolute_trigger in {"immunity", "cmfd", "anatomy", "signature", "deepfake"}:
        return True

    # 2. Assinatura de IA Conhecida
    if forensic_data.get("known_ai_signature"):
        return True

    # 3. Métricas Técnicas de Alta Confiança
    source_score = float(forensic_data.get("source_score", 0.0) or 0.0)
    tampering_score = float(forensic_data.get("tampering_score", 0.0) or 0.0)
    fake_score = float(forensic_data.get("fake_score", 0.0) or 0.0)
    ml_score = float(forensic_data.get("ml_score", 0.0) or 0.0)
    deepfake_score = float(forensic_data.get("deepfake_score", 0.0) or 0.0)

    classification = forensic_data.get("classification", "")
    verdict = forensic_data.get("combined_verdict", "")

    # Skip para Manipulação Facial Clara (Deepfake)
    if deepfake_score >= 0.60:
        return True

    # Skip para Edição/Falsificação Digital Pesada (ELA/FFT/CMFD)
    if tampering_score >= 0.70:
        return True

    # Skip Agressivo: Se o Veredito Matricial já cravou IA/Manipulada com score alto
    if ("IA" in verdict or "Manipulada" in verdict) and fake_score >= 0.65:
        return True

    # Skip para Classificação IA Conclusiva
    if classification in {"IA Detectada", "Manipulação Suspeita"} and (
        source_score >= 0.60 or tampering_score >= 0.50
    ):
        return True

    # 4. Proveniência Real Clara (Ruído de Sensor Intacto)
    if (
        classification == "Proveniência Real"
        and source_score <= 0.25
        and tampering_score <= 0.35
    ):
        return True

    # 5. Extremidades do Vision Transformer (ML)
    if ml_score >= 0.95 or ml_score <= 0.03:
        return True

    # 6. Score Global em Zonas de Certeza
    if fake_score >= 0.80 or fake_score <= 0.12:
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

    explanation = "Conclusão pericial: " + (
        combined_summary or f"A leitura matricial do motor indica: {combined_verdict}."
    )
    if dominant:
        explanation += f" Fundamentação técnica principal: {dominant}."
    if suppressed:
        explanation += f" Salvaguardas aplicadas contra falso positivo: {suppressed}."

    explanation += (
        " Em linguagem simples: o sistema comparou sinais de origem da imagem"
        " com sinais de integridade e manteve o veredito oficial sem contradição relevante."
    )

    justification = (
        f"Fast-path supervisor. Veredito oficial={classification}; "
        f"source_score={source_score:.4f}; tampering_score={tampering_score:.4f}; "
        f"combined_verdict={combined_verdict}."
    )

    return SupervisorVerdict(
        decision=classification,
        confidence=confidence,
        explanation=_ensure_report_sections(explanation, justification),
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
Tipo de imagem: {forensic_data.get("image_type", "?")}
Trigger absoluto: {forensic_data.get("absolute_trigger", "nenhum")}
ELA: {forensic_data.get("ela_score", "?")} | ML(ViT): {forensic_data.get("ml_score", "?")}
PRNU: {forensic_data.get("prnu_var", "?")} | CFA: {forensic_data.get("cfa_grad", "?")}
ELA Origem: {forensic_data.get("ela_origin", "?")} | ELA Edição: {forensic_data.get("ela_tampering", "?")}
FFT Origem: {forensic_data.get("fft_origin", "?")} | FFT Edição: {forensic_data.get("fft_tampering", "?")}
Sinais dominantes: {forensic_data.get("dominant_signals", [])}
Sinais suprimidos: {forensic_data.get("suppressed_signals", [])}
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
2. MANIPULAÇÃO FACIAL (DEEPFAKE): Esta é uma das formas mais graves de manipulação. Se o Deepfake Analyst apontar score > 0.5, você DEVE priorizar isso no laudo, mesmo que outros sinais físicos sejam ambíguos.
3. PRNU/CFA/FFT/ELA ajudam a medir física e consistência.
4. ViT ML é evidência importante.
5. DNA ESTATÍSTICO: Booster de anomalias estatísticas."""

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

ESTILO OBRIGATÓRIO DO LAUDO:
1. JURÍDICO: use linguagem de parecer técnico, evitando afirmações absolutas quando o motor não travou um gatilho absoluto.
2. TÉCNICO: cite explicitamente os eixos Origem/Integridade, métricas relevantes e limites da evidência.
3. DIDÁTICO: ao final da explicação, traduza o achado para linguagem simples para um usuário leigo.
4. FIDELIDADE: nunca contradiga a decisão oficial do motor nem invente sinais que não estão presentes no payload.
5. CAUTELA: PRNU, CFA, FFT, ELA e estatística são indícios complementares; trate-os como conclusivos apenas quando o motor já os consolidou como evidência dominante.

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
    "explanation": "<texto obrigatório com estes 3 marcadores literais nesta ordem: 'Conclusão Pericial: ...' 'Fundamentação Técnica: ...' 'Em Linguagem Simples: ...'>",
    "justification": "<resumo técnico objetivo, com scores e sinais decisivos>"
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
        explanation=_ensure_report_sections(
            data.get("explanation", "Análise inconclusiva."),
            data.get("justification", ""),
        ),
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
        explanation=_ensure_report_sections(
            (
                f"Conclusão pericial: o motor forense classificou o caso como {classification}. "
                f"Fundamentação técnica: {agent_explanations} "
                "Em linguagem simples: o sistema reuniu sinais físicos, neurais e estatísticos e manteve o veredito automático por ausência de divergência suficiente para revisão."
            ),
            f"Fallback supervisor: fake_score={fake_score}; decision={classification}.",
        ),
        justification=f"Fallback supervisor: fake_score={fake_score}; decision={classification}.",
    )


def _ensure_report_sections(explanation: str, justification: str) -> str:
    text = (explanation or "").strip()
    lower = text.lower()

    has_conclusion = "conclusão pericial:" in lower
    has_technical = "fundamentação técnica:" in lower
    has_simple = "em linguagem simples:" in lower

    if has_conclusion and has_technical and has_simple:
        return text

    stripped = text
    if has_conclusion:
        stripped = stripped.split(":", 1)[1].strip() if ":" in stripped else stripped

    technical = (
        (justification or "").strip()
        or "Os sinais técnicos foram consolidados pelo motor forense sem contradição relevante."
    )
    simple = "O sistema comparou sinais de origem da imagem com sinais de integridade e manteve o veredito final com base no conjunto das evidências."

    return (
        f"Conclusão Pericial: {stripped or 'Análise inconclusiva.'} "
        f"Fundamentação Técnica: {technical} "
        f"Em Linguagem Simples: {simple}"
    )


# === Helper Functions for Rich Explanations (Performance Optimized) ===


def _format_ela_explanation(data: dict) -> str:
    tamper = data.get("ela_tampering", 0)
    origin = data.get("ela_origin", 0)
    if tamper > 0.60:
        return f"Análise ELA detectou inconsistências significativas de compressão em áreas localmente distintas (score={tamper:.2f}). Isso é altamente sugestivo de edição digital via Photoshop ou ferramentas de manipulação."
    elif tamper > 0.30:
        return f"Análise ELA mostrou anomalias moderadas de compressão (tamper={tamper:.2f}). Possível edição leve ou recompressão."
    else:
        return f"Perfil de compressão uniforme (tamper={tamper:.2f}, origin={origin:.2f}). Compatível com exportação direta de câmera ou IA com compressão natural."


def _format_fft_explanation(data: dict) -> str:
    prnu = data.get("prnu_var", 0)
    cfa = data.get("cfa_grad", 0)
    lines = data.get("fft_lines_count", 0)
    is_screenshot = data.get("is_screenshot", False)

    if is_screenshot:
        return f"Imagem em contexto de screenshot. Sinais físicos como PRNU/CFA foram parcialmente degradados ou suprimidos pelo contexto (PRNU={prnu:.2f}, CFA={cfa:.2f}, grade={lines})."
    if prnu > 4.5:
        return f"PRNU relativamente alto (PRNU={prnu:.2f}) e CFA={cfa:.2f}. Isso é compatível com física de câmera, mas deve ser lido em conjunto com os demais sinais porque não é prova isolada de autenticidade. Grade: {lines} linhas."
    elif prnu < 2.0:
        return f"PRNU muito baixo (PRNU={prnu:.2f}), sugerindo baixa evidência de ruído de sensor. Esse sinal pode favorecer origem sintética, mas não é conclusivo sozinho."
    else:
        return f"Zona intermediária de ruído (PRNU={prnu:.2f}, CFA={cfa:.2f}, grade={lines}). É um sinal auxiliar e precisa de validação cruzada com ML, ELA, FFT e contexto."


def _format_metadata_explanation(data: dict) -> str:
    sig = data.get("known_ai_signature")
    seal = data.get("has_immunity_seal", False)
    export = data.get("export_like_score", 0)

    if sig:
        return f"ASSINATURA DE IA IDENTIFICADA: {sig}. Esta imagem foi gerada por {sig} e contém metadados ou padrões binários característicos."
    if seal:
        return f"SELO DE IMUNIDADE DE HARDWARE detectado. Esta imagem foi capturada por câmera com proteção criptográfica (Apple/Sony/Nikon)."
    if export >= 1.0:
        return f"Perfil de export sintético detectado (score={export:.2f}). A imagem foi salva com características de Canvas de IA."
    return "Nenhuma assinatura de IA ou selo de câmera detectado nos metadados."


def _format_ml_explanation(data: dict) -> str:
    ml = data.get("ml_score", 0)
    if ml > 0.85:
        return f"O modelo Vision Transformer detectou padrões característicos de geração por IA com alta confiança (score={ml:.4f}). Artefatos de difusão identificados."
    elif ml > 0.50:
        return f"Sinal neural moderado de IA (score={ml:.4f}). Requer validação cruzada com análise física."
    elif ml < 0.15:
        return f"Modelo neural classifica como real (score={ml:.4f}). Baixa probabilidade de geração sintética segundo o ML."
    return f"Resultado ambíguo do modelo neural (score={ml:.4f}). Nenhuma evidência conclusiva."


def _format_cmfd_explanation(data: dict) -> str:
    features = data.get("cmfd_features", 0)
    if features > 30:
        return f"DETECÇÃO CRÍTICA DE CLONAGEM: {features} blocos de pixels idênticos encontrados. Fraude digital Confirmada - estatisticamente impossível em foto natural."
    elif features > 18:
        return f"Alto índice de similaridade espacial ({features} regiões). Forte indicativo de Copy-Move Forgery."
    elif features > 12:
        return f"Detectadas {features} regiões com alta similaridade. Pode indicar Carimbo de clonagem ou artefato de compressão."
    return f"Nenhuma clonagem detectada ({features} regiões). Padrão consistente com imagem natural."


def _format_laplace_explanation(data: dict) -> str:
    score = data.get("laplace_anomaly_score", 0)
    if score > 0.70:
        return f"Variância de bordas anormal ({score:.2f}). Padrão de over-sharpening ou fundo excessivamente liso detectado - típico de IA."
    elif score > 0.40:
        return f"Alguns artefatos de borda detectados (score={score:.2f}). Possível edição leve ou redimensionamento por IA."
    return f"Variância de bordas natural ({score:.2f}). Padrão consistente com fotografia real."


def _format_biometria_explanation(data: dict) -> str:
    iris_err = data.get("iris_error", 0)

    if iris_err > 25:
        return f"ANOMALIA BIOMÉTRICA CRÍTICA: Erro de {iris_err:.1f}% na circularidade da íris. Isso é matematicamente impossível em rosto real e é assinatura clássica de geradores de IA."
    elif iris_err > 15:
        return f"Assimetria biométrica detectada ({iris_err:.1f}%). Estrutura facial ligeiramente inconsistente - pode ser artefato de IA."
    elif data.get("anatomy_score", 0) > 0.5:
        return f"Anomalia biométrica moderada detectada (score={data.get('anatomy_score', 0):.2f}). Há inconsistências faciais, mas sem gatilho biométrico absoluto."
    return f"Biometria facial dentro dos parâmetros normais (erro={iris_err:.1f}%). Rosto consistente com anatomia humana real."


def _format_statistical_explanation(data: dict) -> str:
    signals = data.get("stat_signals", [])
    kurt = data.get("stat_kurtosis", 0)
    lbp = data.get("lbp_variance", 0)
    ent = data.get("stat_entropy", 0)

    if len(signals) >= 2:
        return f"CONVERGÊNCIA MATEMÁTICA DE ANOMALIAS: {len(signals)} sinais estatísticos confirmam padrão sintético. Curtose={kurt:.2f}, LBP={lbp:.2f}, Entropia={ent:.2f}."
    elif len(signals) == 1:
        return f"Um sinal estatístico anômalo detectado: {signals[0] if signals else 'Nenhum'}. Requer validação cruzada."
    return f"Sem convergência estatística relevante. Curtose={kurt:.2f}, LBP={lbp:.2f}, Entropia={ent:.2f}. O bloco estatístico, isoladamente, não trouxe evidência forte de sinteticidade."


def _format_deepfake_explanation(data: dict) -> str:
    score = data.get("deepfake_score", 0.0)
    signals = data.get("deepfake_signals", [])
    face_detected = data.get("deepfake_face_detected", False)

    if not face_detected:
        return "Nenhuma face detectada para análise de deepfake. Análise de manipulação facial não aplicável."

    if score > 0.7:
        return f"ALTA PROBABILIDADE DE FACE SWAP: Score={score:.2f}. Manipulação facial detectada com alta confiança. Sinais: {', '.join(signals) if signals else 'Análise de fronteira, crominância e textura'}."
    elif score > 0.5:
        return f"ALERTA DE DEEPFAKE: Score={score:.2f}. Probabilidade moderada de manipulação facial. Requer validação cruzada."
    elif score > 0.3:
        return f"Sinais leves de deepfake detectados (score={score:.2f}). Pode ser variação natural de iluminação."
    return f"Sem evidências de manipulação facial (score={score:.2f}). Face consistente com fotografia natural."
