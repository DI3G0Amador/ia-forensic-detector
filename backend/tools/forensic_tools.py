"""
forensic_tools.py — Ferramentas que conectam o CrewAI à engine forense existente.

Na Sprint 1, a ferramenta principal é um wrapper que formata os resultados
de analyze_image() em um relatório legível para o Supervisor.

Nas sprints futuras, cada agente especialista terá suas próprias ferramentas
(ELA Tool, FFT Tool, PRNU Tool, etc.).
"""


def format_forensic_report(forensic_data: dict) -> str:
    """
    Converte o dicionário de métricas do forense.py em um relatório 
    textual estruturado que o LLM do Supervisor consegue interpretar.
    
    Args:
        forensic_data: Output direto de analyze_image().
        
    Returns:
        String formatada com todas as métricas e seus significados.
    """
    ela = forensic_data.get("ela_score", 0.0)
    prnu = forensic_data.get("prnu_var", 0.0)
    cfa = forensic_data.get("cfa_grad", 0.0)
    ml = forensic_data.get("ml_score", 0.0)
    fake = forensic_data.get("fake_score", 0.0)
    classification = forensic_data.get("classification", "Desconhecido")
    size = forensic_data.get("received_size", "?x?")
    
    report = f"""=== RELATÓRIO FORENSE DIGITAL ===
Dimensões da Imagem: {size}

--- Métricas de Análise ---
• ELA Score (Error Level Analysis): {ela}
  → Mede anomalias de compressão. Acima de 0.80 = muito suspeito.

• PRNU Variance (Ruído do Sensor): {prnu}
  → Câmeras reais: > 10.0 | IA genera: < 2.0

• CFA Gradient (Filtro Bayer): {cfa}
  → Câmeras reais: gradientes irregulares | IA: perfeitos

• ML Score (Rede Neural ViT): {ml}
  → Confiança da IA que é artificial. Acima de 0.80 = forte indício.

• Fake Score (Fusão Híbrida): {fake}
  → Score final do sistema estatístico (0-1).

• Classificação do Sistema: {classification}

--- Fim do Relatório ---"""
    
    return report
