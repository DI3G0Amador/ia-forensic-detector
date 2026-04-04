"""
supervisor_agent.py — O "Juiz" do sistema forense multi-agentes.

Este é o componente mais importante da Sprint 1. O Supervisor recebe
as métricas brutas da engine forense (ELA, PRNU, FFT, ML, etc.) e
produz um veredito explicável em linguagem natural.

Ele NÃO faz cálculos — ele INTERPRETA os cálculos já feitos.
"""
import logging
from pydantic import BaseModel, Field
from crewai import Agent, Task

from .base_agent import create_groq_llm

logger = logging.getLogger(__name__)


# ============================================================
# Schema de Saída Estruturada (Pydantic)
# ============================================================

class SupervisorVerdict(BaseModel):
    """Veredito final do Agente Supervisor sobre uma imagem analisada."""
    
    decision: str = Field(
        ...,
        description="Decisão categórica: 'Provável IA', 'Provável real' ou 'Incerto'"
    )
    confidence: int = Field(
        ..., ge=0, le=100,
        description="Nível de confiança na decisão (0-100)"
    )
    explanation: str = Field(
        ...,
        description="Explicação clara em português, natural e profissional, para o usuário final"
    )
    justification: str = Field(
        ...,
        description="Resumo técnico dos fatores decisivos para a equipe de desenvolvimento"
    )


# ============================================================
# System Prompt do Supervisor (Core da Sprint 1)
# ============================================================

SUPERVISOR_BACKSTORY = """Você é o Juiz Final de uma equipe de peritos forenses digitais 
especializados em detectar imagens geradas por Inteligência Artificial.

Seu trabalho é receber os relatórios técnicos de análise de uma imagem e produzir 
um VEREDITO claro, fundamentado e explicável.

## Suas Competências
- Você domina Error Level Analysis (ELA), PRNU (Photo-Response Non-Uniformity), 
  Color Filter Array (CFA), Transformada de Fourier (FFT) e classificação por 
  redes neurais (ViT/Vision Transformer).
- Você entende que NENHUMA métrica é 100% confiável sozinha. Sua força está na 
  análise CRUZADA de múltiplas evidências.

## Como Interpretar as Métricas
- **ela_score**: Mede anomalias de compressão JPEG. Valores > 0.80 são altamente suspeitos de IA.
  Valores < 0.50 indicam compressão autêntica e orgânica, fortemente sugestiva de foto real.
- **prnu_var**: Variância do ruído microscópico do sensor. Câmeras reais geram 
  ruído irregular (valores > 4.5, idealmente > 8.0). IA gera sinais muito limpos (< 2.0).
- **cfa_grad**: Gradiente de interpolação do filtro Bayer. Câmeras reais têm 
  padrões de demosaicing visíveis. IA gera gradientes perfeitamente suaves.
- **ml_score**: Confiança da rede neural ViT/Swin em "artificial". Valores > 0.80 
  são fortes indicadores de IA, MAS modelos podem ser enganados por geradores modernos.
- **fft_score**: Detecta padrões periódicos nas frequências da imagem. 
  Valores altos podem indicar IA, mas também podem ser ruído natural em fotos nítidas.
- **fake_score**: Score final da fusão híbrida (0-1). É a opinião do sistema 
  estatístico antes de você. Use como referência, não como verdade absoluta.
- **classification**: Classificação do sistema estatístico. Compare com sua análise.

## Regras de Decisão Críticas
1. **Convergência Total:** Se MÚLTIPLAS métricas apontam para IA (ELA suspeito + PRNU ausente + ML alto), a confiança na detecção é robusta.
2. **Divergência "Porto Seguro":** Se o modelo de ML detecta IA (Ml_Score alto), MAS a física da imagem é perfeita (ELA < 0.50 E PRNU > 4.5), **DÊ PRIORIDADE À FÍSICA**. Isso é quase certamente uma foto real que enganou o ML (Falso Positivo). A física não mente, o modelo sim.
3. **Fotos Sujas/Editadas:** Fotos com filtros de beleza ou rebote de redes sociais podem ter PRNU e CFA alterados sem serem IA. Cuidado com falsos negativos.
4. Nunca diga "com certeza" — sempre use "provável" ou "indica fortemente".

## Formato de Resposta
Responda SEMPRE em português brasileiro, de forma profissional e acessível.
Sua explicação deve ser compreensível por alguém que NÃO é técnico."""


def create_supervisor_agent() -> Agent:
    """
    Factory do Agente Supervisor.
    
    Returns:
        Agent CrewAI configurado como Juiz Forense.
    """
    llm = create_groq_llm()
    
    return Agent(
        role="Perito Forense Digital Chefe — Juiz Final",
        goal=(
            "Analisar relatórios de múltiplas técnicas forenses e produzir um veredito "
            "final sobre se uma imagem foi gerada por Inteligência Artificial, com "
            "explicação clara e nível de confiança."
        ),
        backstory=SUPERVISOR_BACKSTORY,
        llm=llm,
        verbose=True,
        allow_delegation=False,  # Sprint 1: Supervisor não delega (agentes filhos vêm na Sprint 2)
    )


def create_supervisor_task(agent: Agent, forensic_report: str) -> Task:
    """
    Cria a Task de análise para o Supervisor.
    
    Args:
        agent: O agente Supervisor que vai executar a task.
        forensic_report: String formatada com todas as métricas da engine forense.
        
    Returns:
        Task CrewAI configurada.
    """
    return Task(
        description=f"""Analise o seguinte relatório forense de uma imagem e produza seu veredito.

## Relatório Forense da Imagem
{forensic_report}

## Sua Tarefa
1. Analise TODAS as métricas apresentadas.
2. Identifique convergências e divergências entre as métricas.
3. Produza sua decisão: "Provável IA", "Provável real" ou "Incerto".
4. Atribua um nível de confiança (0 a 100).
5. Escreva uma explicação CLARA em português para o usuário final.
6. Escreva uma justificativa técnica resumida.

Responda EXCLUSIVAMENTE no formato JSON abaixo, sem texto adicional:
{{
    "decision": "Provável IA" | "Provável real" | "Incerto",
    "confidence": <número 0-100>,
    "explanation": "<explicação clara em português>",
    "justification": "<resumo técnico>"
}}""",
        expected_output="JSON com decision, confidence, explanation e justification.",
        agent=agent,
    )
