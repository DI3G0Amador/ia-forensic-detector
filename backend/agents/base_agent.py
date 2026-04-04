"""Factory centralizada para LLM dos agentes.

Arquitetura dual:
1) Primario: Cerebras
2) Fallback: Groq
"""

import os
import logging
from app.core.config import settings

logger = logging.getLogger(__name__)

# CrewAI exige OPENAI_API_KEY por padrão, mesmo que não usemos OpenAI.
if not os.environ.get("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = "sk-dummy-not-used"

# Garante que as API keys estejam disponíveis como env vars
if settings.GROQ_API_KEY and not os.environ.get("GROQ_API_KEY"):
    os.environ["GROQ_API_KEY"] = settings.GROQ_API_KEY

if settings.CEREBRAS_API_KEY and not os.environ.get("CEREBRAS_API_KEY"):
    os.environ["CEREBRAS_API_KEY"] = settings.CEREBRAS_API_KEY


def create_groq_llm(
    model: str = "",
    temperature: float = 0.1,
    max_tokens: int = 1024,
):
    """
    Cria o LLM com sistema dual: Cerebras (primário) → Groq (fallback).

    Se CEREBRAS_API_KEY estiver configurada, usa Cerebras.
    Caso contrário, ou se Cerebras falhar, usa Groq.

    Returns:
        Instância do ChatCerebras ou ChatGroq pronta para uso.
    """
    cerebras_key = settings.CEREBRAS_API_KEY or os.environ.get("CEREBRAS_API_KEY", "")
    groq_key = settings.GROQ_API_KEY or os.environ.get("GROQ_API_KEY", "")

    cerebras_model = settings.CEREBRAS_MODEL or "llama-3.1-8b"
    groq_model = model or settings.GROQ_MODEL or "llama-3.3-70b-versatile"

    # Tenta Cerebras primeiro
    if cerebras_key:
        try:
            from langchain_cerebras import ChatCerebras

            logger.info(
                f"Inicializando LLM Cerebras (primário): {cerebras_model} (temp={temperature})"
            )
            return ChatCerebras(
                api_key=cerebras_key,
                model=cerebras_model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as e:
            logger.warning(
                f"Cerebras falhou na inicialização: {e}. Caindo para Groq..."
            )

    # Fallback: Groq
    if groq_key:
        from langchain_groq import ChatGroq

        logger.info(
            f"Inicializando LLM Groq (fallback): {groq_model} (temp={temperature})"
        )
        return ChatGroq(
            api_key=groq_key,
            model=groq_model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    raise ValueError(
        "Nenhuma API Key de LLM configurada. "
        "Defina CEREBRAS_API_KEY ou GROQ_API_KEY no .env. "
        "Cerebras: https://cloud.cerebras.ai | Groq: https://console.groq.com"
    )
