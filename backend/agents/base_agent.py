"""
base_agent.py — Factory centralizada para o LLM usado por todos os agentes.

Decisão: Usamos Groq (Llama 3.3 70B) como LLM principal.
O Groq oferece inferência extremamente rápida (~300 tokens/s) e gratuita (com rate limit).
Centralizar aqui permite trocar o provider (OpenAI, Anthropic, Ollama) 
em um único ponto no futuro.
"""
import os
import logging
from langchain_groq import ChatGroq
from app.core.config import settings

logger = logging.getLogger(__name__)

# CrewAI exige OPENAI_API_KEY por padrão, mesmo que não usemos OpenAI.
# Setamos um dummy para evitar o erro de inicialização do framework.
if not os.environ.get("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = "sk-dummy-not-used"

# Garante que a GROQ_API_KEY esteja disponível como env var para o langchain-groq
if settings.GROQ_API_KEY and not os.environ.get("GROQ_API_KEY"):
    os.environ["GROQ_API_KEY"] = settings.GROQ_API_KEY


def create_groq_llm(
    model: str = "llama-3.3-70b-versatile",
    temperature: float = 0.1,
    max_tokens: int = 1024,
) -> ChatGroq:
    """
    Cria uma instância do ChatGroq configurada para análise forense.
    
    Args:
        model: Modelo do Groq a ser usado. Default: Llama 3.3 70B.
        temperature: Baixa para respostas mais determinísticas e analíticas.
        max_tokens: Limite de tokens da resposta.
        
    Returns:
        Instância do ChatGroq pronta para uso.
        
    Raises:
        ValueError: Se a GROQ_API_KEY não estiver configurada.
    """
    api_key = settings.GROQ_API_KEY or os.environ.get("GROQ_API_KEY", "")
    
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY não configurada. "
            "Obtenha sua key em https://console.groq.com e adicione ao .env"
        )
    
    logger.info(f"Inicializando LLM Groq: {model} (temp={temperature})")
    
    return ChatGroq(
        api_key=api_key,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
    )
