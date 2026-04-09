"""
vit_tool.py — Ferramenta de classificação por Vision Transformer.

Reusa o pipeline global de ml_service.py (já carregado no lifespan do FastAPI)
e retorna um AgentReport com interpretação do resultado.

Suporta padrão Bypass: se precomputed for fornecido, pula o cálculo.
"""

from PIL import Image

from app.schemas.agent_reports import AgentReport
from app.services import ml_service


def run_vit_analysis(img: Image.Image = None, precomputed: dict = None) -> AgentReport:
    """
    Executa o modelo ViT (custom ou fallback Hugging Face) na imagem.

    Se 'precomputed' for fornecido com 'ml_score', retorna apenas a interpretação
    formatada sem recalcular (padrão Bypass para performance).

    O ViT é uma rede neural treinada especificamente para distinguir
    imagens reais de imagens geradas por IA (Midjourney, DALL-E, SD, etc.).
    """
    # ===== Bypass: Usar dados pré-computados =====
    if precomputed and "ml_score" in precomputed:
        fake_prob = precomputed["ml_score"]
        human_prob = precomputed.get("ml_human_prob", 0.0)

        # Interpretação multi-faixa
        if fake_prob > 0.85:
            confidence = 90
            explanation = (
                f"O modelo de visão computacional ViT detectou padrões típicos de geração por IA "
                f"com alta confiança ({fake_prob:.1%}). O modelo identifica artefatos microscópicos "
                f"de difusão, padrões de atenção e texturas que são invisíveis ao olho humano "
                f"mas característicos de geradores como Midjourney, DALL-E ou Stable Diffusion."
            )
        elif fake_prob > 0.50:
            confidence = 60
            explanation = (
                f"O modelo ViT encontrou alguns indícios de geração por IA ({fake_prob:.1%}), "
                f"mas não com confiança suficiente para uma classificação clara. "
                f"Isso pode ocorrer com imagens fortemente editadas, filtros pesados, "
                f"ou geradores de IA mais recentes que o modelo não conhece bem."
            )
        elif fake_prob > 0.20:
            confidence = 50
            explanation = (
                f"O modelo ViT não encontrou evidências claras de geração por IA ({fake_prob:.1%}). "
                f"O resultado é ambíguo e requer análise cruzada com outras técnicas."
            )
        else:
            confidence = 85
            explanation = (
                f"O modelo ViT classificou a imagem como provavelmente real ({1 - fake_prob:.1%} confiança). "
                f"Não foram detectados padrões típicos de geradores de IA nos pixels da imagem."
            )

        return AgentReport(
            agent_name="ML ViT Specialist",
            score=round(min(1.0, max(0.0, fake_prob)), 4),
            confidence=confidence,
            explanation=explanation,
            raw_metrics={
                "fake_prob": round(fake_prob, 4),
                "human_prob": round(human_prob, 4),
                "model_loaded": True,
                "from_precomputed": True,
            },
        )

    # ===== Caminho Lento: Calcular do zero =====
    try:
        pipeline_instance = ml_service.ml_pipeline
        if pipeline_instance is None:
            return AgentReport(
                agent_name="ML ViT Specialist",
                score=0.5,
                confidence=0,
                explanation="Modelo ViT não está carregado. Não foi possível realizar a análise de ML.",
                raw_metrics={"error": "pipeline not loaded"},
            )

        if img is None:
            return AgentReport(
                agent_name="ML ViT Specialist",
                score=0.5,
                confidence=0,
                explanation="Imagem não fornecida e dados pré-computados ausentes.",
                raw_metrics={"error": "no image or precomputed data"},
            )

        img_rgb = img.convert("RGB")
        results = pipeline_instance(img_rgb)

        fake_prob = 0.0
        human_prob = 0.0

        for res in results:
            label = res.get("label", "").lower()
            score = res.get("score", 0.0)

            if "artificial" in label or "fake" in label:
                fake_prob = score
            elif "human" in label or "real" in label:
                human_prob = score

        if fake_prob == 0.0 and human_prob > 0.0:
            fake_prob = max(0.0, 1.0 - human_prob)

        # Interpretação multi-faixa
        if fake_prob > 0.85:
            confidence = 90
            explanation = (
                f"O modelo de visão computacional ViT detectou padrões típicos de geração por IA "
                f"com alta confiança ({fake_prob:.1%}). O modelo identifica artefatos microscópicos "
                f"de difusão, padrões de atenção e texturas que são invisíveis ao olho humano "
                f"mas característicos de geradores como Midjourney, DALL-E ou Stable Diffusion."
            )
        elif fake_prob > 0.50:
            confidence = 60
            explanation = (
                f"O modelo ViT encontrou alguns indícios de geração por IA ({fake_prob:.1%}), "
                f"mas não com confiança suficiente para uma classificação clara. "
                f"Isso pode ocorrer com imagens fortemente editadas, filtros pesados, "
                f"ou geradores de IA mais recentes que o modelo não conhece bem."
            )
        elif fake_prob > 0.20:
            confidence = 50
            explanation = (
                f"O modelo ViT não encontrou evidências claras de geração por IA ({fake_prob:.1%}). "
                f"O resultado é ambíguo e requer análise cruzada com outras técnicas."
            )
        else:
            confidence = 85
            explanation = (
                f"O modelo ViT classificou a imagem como provavelmente real ({1 - fake_prob:.1%} confiança). "
                f"Não foram detectados padrões típicos de geradores de IA nos pixels da imagem."
            )

        return AgentReport(
            agent_name="ML ViT Specialist",
            score=round(min(1.0, max(0.0, fake_prob)), 4),
            confidence=confidence,
            explanation=explanation,
            raw_metrics={
                "fake_prob": round(fake_prob, 4),
                "human_prob": round(human_prob, 4),
                "model_loaded": True,
            },
        )

    except Exception as e:
        import traceback

        with open("vit_error.log", "a") as f:
            f.write(f"VITERRO: {e}\n{traceback.format_exc()}\n")
        return AgentReport(
            agent_name="ML ViT Specialist",
            score=0.5,
            confidence=0,
            explanation=f"Erro na análise ML ViT: {e}",
            raw_metrics={"error": str(e)},
        )
