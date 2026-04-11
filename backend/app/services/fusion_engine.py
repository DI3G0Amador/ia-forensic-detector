from dataclasses import dataclass
from typing import Dict, List, Optional
from .context_service import ImageContext


@dataclass
class ForensicMetrics:
    ml_score: float
    prnu_var: float
    cfa_grad: float
    fft_origin: float
    fft_tampering: float
    ela_origin: float
    ela_tampering: float
    cmfd_features: int
    iris_error: float  # worst iris error
    laplace_anomaly: float
    rotation_stress: float
    export_like_score: float = 0.0
    has_immunity_seal: bool = False


@dataclass
class FusionResult:
    fake_score: float
    classification: str
    source_score: float
    tampering_score: float
    classificacao_origem: str
    classificacao_integridade: str
    absolute_trigger: Optional[str]
    dominant_signals: List[str]
    suppressed_signals: List[str]


class FusionEngine:
    """
    Motor central de fusão e decisão.
    Aplica a lógica de Matriz 2D e vetos baseada no contexto.
    """

    @staticmethod
    def evaluate(metrics: ForensicMetrics, context: ImageContext) -> FusionResult:
        m = context.weight_multipliers
        dominant_signals = []
        suppressed_signals = []
        absolute_trigger = None

        # 1. Ajuste Ponderado de Origem (IA vs Real)
        # Base calibrada:
        # 57% ML, 18% PRNU, 5% CFA, 5% FFT, 5% ELA, 5% Laplace, 5% Export prior

        # Invertemos PRNU e CFA (quanto menor a variância/gradiente, mais "limpa" = IA)
        # Calibrado para PRNU_VAR=5.5 e CFA_GRAD=5.0 como limites de câmera real
        orig_prnu = max(0.0, min(1.0, (5.5 - metrics.prnu_var) / 5.5))
        orig_cfa = max(0.0, min(1.0, (5.0 - metrics.cfa_grad) / 5.0))

        # Aplicamos os multiplicadores do contexto
        w_ml = 0.57 * m["ml"]
        w_prnu = 0.18 * m["prnu"]
        w_cfa = 0.05 * m["cfa"]
        w_fft = 0.05 * m["fft"]
        w_ela = 0.05 * m["ela"]
        w_laplace = 0.05
        w_export = 0.05

        total_weight_origin = (
            w_ml + w_prnu + w_cfa + w_fft + w_ela + w_laplace + w_export
        )

        source_score = (
            (metrics.ml_score * w_ml)
            + (orig_prnu * w_prnu)
            + (orig_cfa * w_cfa)
            + (metrics.fft_origin * w_fft)
            + (metrics.ela_origin * w_ela)
            + (metrics.laplace_anomaly * w_laplace)
            + (metrics.export_like_score * w_export)
        ) / total_weight_origin

        # 2. VETO DE HARDWARE (PROVA DE REALIDADE)
        # Se prnu_var é alto e não é screenshot/comprimida, perdoamos score IA alto.
        # REGRA NOVA: Só vetamos se o ML não estiver 100% certo e se a imagem não for 'dirty'.
        is_dirty = (
            context.is_screenshot or context.is_high_compression or context.is_low_res
        )

        # Limiar neural reduzido para 0.85 para capturar IAs ultra-realistas
        can_veto = not is_dirty and metrics.ml_score < 0.85

        if metrics.prnu_var > 7.0 and can_veto:
            source_score = min(source_score, 0.20)
            class_origem = "Foto Real (Ruído de Sensor Detectado)"
            dominant_signals.append("Hardware PRNU Variance (Veto)")
        elif source_score > 0.55:
            class_origem = "Conteúdo Sintético (IA)"
            dominant_signals.append("Padrões IA / Redes Neurais")
        elif source_score < 0.25:
            class_origem = "Origem Orgânica (Câmera)"
            dominant_signals.append("Física do Sensor")
        else:
            class_origem = "Origem Incerta"

        # 2.1 Prior fraco para export sintético limpo.
        # Não tenta provar IA sozinho; apenas impede que um canvas clássico de geração
        # seja declarado como "real" por falta de evidência de câmera.
        if (
            metrics.export_like_score >= 1.0
            and not context.is_screenshot
            and not metrics.has_immunity_seal
            and metrics.ml_score < 0.05
            and source_score < 0.35
        ):
            source_score = max(source_score, 0.38)
            class_origem = "Origem Incerta"
            dominant_signals.append("Canvas de Exportação Sintética")

        # 2.2 Guard-rail para ultra-realistas: se a imagem não apresenta sinais de câmera,
        # mas vários sinais físicos apontam artificialidade extrema, ela não deve cair em "real"
        # apenas porque o modelo neural falhou em detectar IA.
        if (
            not context.is_screenshot
            and not context.is_high_compression
            and not metrics.has_immunity_seal
            and metrics.ml_score < 0.05
            and metrics.prnu_var < 0.2
            and metrics.cfa_grad < 1.0
            and metrics.laplace_anomaly >= 0.9
            and source_score < 0.35
        ):
            source_score = max(source_score, 0.38)
            class_origem = "Origem Incerta"
            if "Sinais físicos sintéticos extremos" not in dominant_signals:
                dominant_signals.append("Sinais físicos sintéticos extremos")

        # 3. Métrica de Integridade (Edição Humana / Tampering)
        # CMFD precisa de calibração por contexto para evitar falsos positivos de UI.
        if context.is_screenshot:
            cmfd_denominator = 15.0
        elif context.is_high_compression:
            cmfd_denominator = 40.0
        elif context.is_low_res:
            cmfd_denominator = 25.0
        else:
            cmfd_denominator = 15.0

        cmfd_m_score = min(1.0, metrics.cmfd_features / cmfd_denominator)

        # Guard-rail: em screenshot de app, matches MUITO altos costumam vir da UI
        # (ícones, barras e textos repetitivos), não de clonagem na foto.
        if context.is_screenshot and metrics.cmfd_features >= 120:
            cmfd_m_score *= 0.12
            suppressed_signals.append("cmfd (ui-pattern-guard)")

        tampering_score = (
            (cmfd_m_score * 0.50 * m["cmfd"])
            + (metrics.ela_tampering * 0.30 * m["ela"])
            + (metrics.rotation_stress * 0.15)
            + (metrics.fft_tampering * 0.05 * m["fft"])
        )

        if tampering_score > 0.55:
            class_integridade = "Manipulada Digitalmente"
        elif tampering_score < 0.30:
            class_integridade = "Intacta"
        else:
            class_integridade = "Possível Edição Leve"

        # 4. Decisão Final (Fusão Master)
        fake_score = max(source_score, tampering_score * 0.75)

        if fake_score > 0.55:
            classification = "IA Detectada"
        elif fake_score > 0.35:
            classification = "Manipulação Suspeita"
        else:
            classification = "Proveniência Real"

        # 5. Gatilhos Absolutos (Sobrescrevem tudo)
        if metrics.has_immunity_seal:
            classification = "Real (Autenticidade de Hardware)"
            absolute_trigger = "immunity"
            fake_score = 0.05

        # REGRA NOVA: Só permitimos Gatilho de Clonagem Travado em imagens 'limpas' (Não prints)
        if metrics.cmfd_features > 10 and not is_dirty:
            classification = "Fraude Digital (Clonagem Detectada)"
            absolute_trigger = "cmfd"
            fake_score = max(fake_score, 0.85)

        if metrics.iris_error > 35.0:
            classification = "IA (Anomalia Biológica)"
            absolute_trigger = "anatomy"
            fake_score = max(fake_score, 0.95)

        # Registro de sinais suprimidos (para transparência no dashboard)
        for sig, val in m.items():
            if val < 0.5:
                suppressed_signals.append(f"{sig} (context-suppressed)")

        return FusionResult(
            fake_score=round(float(fake_score), 4),
            classification=classification,
            source_score=round(float(source_score), 4),
            tampering_score=round(float(tampering_score), 4),
            classificacao_origem=class_origem,
            classificacao_integridade=class_integridade,
            absolute_trigger=absolute_trigger,
            dominant_signals=dominant_signals,
            suppressed_signals=suppressed_signals,
        )
