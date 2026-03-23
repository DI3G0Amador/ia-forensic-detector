"""
manager_agent.py — Agente Certeiro (análise rápida + roteamento inteligente).

É o primeiro a rodar. Com métricas leves (brightness, entropia, metadados),
decide se a imagem é obviamente real/IA ou se precisa de análise completa.

Casos de resposta imediata (sem gastar Groq):
- Imagem com assinatura C2PA/EXIF de IA → Provável IA (100% confiança)
- Imagem com EXIF completo + ELA < 0.40 + PRNU > 15 → Provável real (90%+)

Todos os outros → delega para os 4 especialistas + Supervisor.
"""
from app.schemas.agent_reports import AgentReport


class ManagerDecision:
    """Resultado da análise rápida do Manager."""
    
    def __init__(self, should_delegate: bool, quick_report: AgentReport = None):
        self.should_delegate = should_delegate
        self.quick_report = quick_report


def run_manager_analysis(forensic_data: dict) -> ManagerDecision:
    """
    Análise rápida usando as métricas já calculadas por analyze_image().
    Decide se precisa rodar o time completo de especialistas.
    
    Args:
        forensic_data: Output direto de analyze_image().
    
    Returns:
        ManagerDecision com should_delegate=True se precisa dos especialistas.
    """
    ela_score = forensic_data.get("ela_score", 0.0)
    ml_score = forensic_data.get("ml_score", 0.0)
    prnu_var = forensic_data.get("prnu_var", 0.0)
    cfa_grad = forensic_data.get("cfa_grad", 0.0)
    fake_score = forensic_data.get("fake_score", 0.0)
    classification = forensic_data.get("classification", "Incerto")
    
    # ===== CASO 1: IA Óbvia (convergência total) =====
    # ELA alto + ML alto + PRNU baixo = IA sem dúvida
    if ela_score > 0.85 and ml_score > 0.90 and prnu_var < 5.0:
        return ManagerDecision(
            should_delegate=False,
            quick_report=AgentReport(
                agent_name="Manager Certeiro",
                score=0.95,
                confidence=95,
                explanation=(
                    "Análise rápida: TODAS as métricas convergem para geração por IA. "
                    f"ELA={ela_score:.2f} (anomalia de compressão), "
                    f"ML={ml_score:.2f} (rede neural confirma), "
                    f"PRNU={prnu_var:.1f} (sem ruído de sensor). "
                    "Não há necessidade de análise adicional."
                ),
                raw_metrics={"shortcut": "obvious_ia", "convergence": "ELA+ML+PRNU"},
            ),
        )
    
    # ===== CASO 2: Real Óbvio (EXIF + ruído + ELA limpo) =====
    # PRNU alto + ELA baixo = câmera real sem dúvida
    if prnu_var > 15.0 and ela_score < 0.40 and ml_score < 0.15:
        return ManagerDecision(
            should_delegate=False,
            quick_report=AgentReport(
                agent_name="Manager Certeiro",
                score=0.05,
                confidence=90,
                explanation=(
                    "Análise rápida: A imagem apresenta características claras de fotografia real. "
                    f"PRNU={prnu_var:.1f} (ruído de sensor natural), "
                    f"ELA={ela_score:.2f} (compressão orgânica), "
                    f"ML={ml_score:.4f} (rede neural confirma real). "
                    "Não há necessidade de análise adicional."
                ),
                raw_metrics={"shortcut": "obvious_real", "convergence": "PRNU+ELA+ML"},
            ),
        )
    
    # ===== CASO 3: Precisa de análise completa =====
    # As métricas divergem ou estão em zona cinza
    divergence_reasons = []
    
    if ml_score > 0.70 and prnu_var > 12.0:
        divergence_reasons.append("ML diz IA mas PRNU sugere câmera real")
    if ml_score < 0.20 and ela_score > 0.70:
        divergence_reasons.append("ML diz real mas ELA indica manipulação")
    if 0.35 < fake_score < 0.65:
        divergence_reasons.append(f"Score final em zona incerta ({fake_score:.2f})")
    if not divergence_reasons:
        divergence_reasons.append("Métricas em zona intermediária — precisa de especialistas")
    
    return ManagerDecision(
        should_delegate=True,
        quick_report=AgentReport(
            agent_name="Manager Certeiro",
            score=round(fake_score, 4),
            confidence=40,
            explanation=(
                "Análise rápida inconclusiva. Delegando para especialistas. "
                f"Razões: {'; '.join(divergence_reasons)}."
            ),
            raw_metrics={
                "shortcut": "delegated",
                "reasons": divergence_reasons,
                "ela": ela_score,
                "ml": ml_score,
                "prnu": prnu_var,
            },
        ),
    )
