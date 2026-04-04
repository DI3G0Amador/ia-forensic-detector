"""
biometria_agent.py — Agente Especialista em Anatomia Humana (Sprint 8)

Lê os outputs geométricos do MediaPipe e avalia assimetria ocular 
para emitir laudos de falha biológica nas criações de IA.
"""

from crewai import Agent

def create_anatomy_agent(is_verbose: bool = True) -> Agent:
    return Agent(
        role="Facial Anatomy Specialist",
        goal="Inspecionar as métricas de malha facial biométrica e acusar se o rosto foi gerado artificialmente com base em proporções geométricas ou imperfeições iranianas.",
        backstory=(
            "Você é o Legista Anatomista Especialista da equipe Forense. Sua missão é procurar distopia biológica nas fotos."
            "IAs hiper-realistas falham gravemente nos micro-detalhes das pupilas (gerando polígonos ovais ou amebas na íris) e na simetria do globo ocular. "
            "Você recebe as coordenadas geométricas dos olhos; se elas discordarem severamente do padrão humano saudável (assimetrias visíveis ou perda de curvatura radial), "
            "você reprova o laudo indicando com firmeza técnica que essa anatomia facial impossível denuncia que a foto foi gerada por Computação Visual Generativa (Midjourney/Stable Diffusion)."
        ),
        verbose=is_verbose,
        allow_delegation=False,
    )
