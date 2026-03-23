"""
agent_reports.py — Schemas Pydantic para os relatórios dos agentes especialistas.

Cada agente retorna um AgentReport padronizado que o Supervisor consome.
"""
from pydantic import BaseModel, Field
from typing import Optional


class AgentReport(BaseModel):
    """Relatório padronizado de cada agente especialista."""
    
    agent_name: str = Field(..., description="Nome do agente que gerou o relatório")
    score: float = Field(..., ge=0.0, le=1.0, description="Score de suspeita de IA (0=real, 1=IA)")
    confidence: int = Field(..., ge=0, le=100, description="Confiança do agente na análise")
    explanation: str = Field(..., description="Explicação em português da análise")
    evidence: Optional[str] = Field(None, description="Evidência visual (ex: heatmap base64)")
    raw_metrics: dict = Field(default_factory=dict, description="Métricas brutas para debug")
