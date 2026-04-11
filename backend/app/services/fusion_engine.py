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
    # Novos campos estatísticos (Sprint 13 - Statistical Forensic)
    stat_kurtosis: float = 0.0
    stat_skewness: float = 0.0
    stat_entropy: float = 0.0
    lbp_variance: float = 0.0
    stat_signals: list = None  # Lista de sinais estatísticos detectados
    # Sprint 13 - Signature detection
    known_ai_signature: Optional[str] = (
        None  # Assinatura de IA detectada (Gemini, DALL-E, etc.)
    )
    # Sprint 14 - Deepfake detection
    deepfake_score: float = 0.0
    deepfake_signals: list = None  # Lista de sinais de deepfake

    def __post_init__(self):
        if self.stat_signals is None:
            self.stat_signals = []
        if self.deepfake_signals is None:
            self.deepfake_signals = []


@dataclass
class FusionResult:
    fake_score: float
    classification: str
    source_score: float
    tampering_score: float
    classificacao_origem: str
    classificacao_integridade: str
    combined_verdict: str
    combined_summary: str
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
        def build_combined_verdict(origem: str, integridade: str) -> tuple[str, str]:
            origem_real = origem in [
                "Foto Real (Ruído de Sensor Detectado)",
                "Origem Orgânica (Câmera)",
            ]
            origem_ia = origem == "Conteúdo Sintético (IA)"

            if origem_ia:
                if integridade == "Manipulada Digitalmente":
                    return (
                        "Origem IA + Manipulada",
                        "A imagem apresenta origem sintética e também carrega sinais técnicos de edição ou adulteração posterior.",
                    )
                if integridade == "Possível Edição Leve":
                    return (
                        "Origem IA + Edição Leve",
                        "A imagem aparenta ter origem sintética, com indícios leves de recompressão ou intervenção adicional.",
                    )
                return (
                    "Origem IA + Intacta",
                    "A imagem apresenta origem sintética e não exibe sinais fortes de adulteração posterior.",
                )

            if origem_real:
                if integridade == "Manipulada Digitalmente":
                    return (
                        "Foto Real + Manipulada",
                        "A imagem preserva sinais de câmera real, mas há evidências de edição ou adulteração digital.",
                    )
                if integridade == "Possível Edição Leve":
                    return (
                        "Foto Real + Edição Leve",
                        "A imagem parece ter origem real, com sinais leves de recompressão ou ajuste posterior.",
                    )
                return (
                    "Foto Real + Intacta",
                    "A imagem apresenta sinais consistentes de origem por câmera real e não mostra edição relevante.",
                )

            if integridade == "Manipulada Digitalmente":
                return (
                    "Origem Incerta + Manipulada",
                    "A origem da imagem permanece ambígua, mas há sinais técnicos claros de edição ou adulteração.",
                )
            if integridade == "Possível Edição Leve":
                return (
                    "Origem Incerta + Edição Leve",
                    "A origem da imagem permanece ambígua e existem indícios leves de recompressão ou intervenção.",
                )
            return (
                "Origem Incerta + Intacta",
                "A imagem não apresenta evidência suficiente para cravar a origem, mas também não mostra edição forte.",
            )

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

        # Check for conflict evidence (Sprint 13 - Surgical Veto Override)
        # If there are strong IA signals, we should NOT apply the hardware veto
        stat_signals = getattr(metrics, "stat_signals", []) or []
        has_stat_consensus = len(stat_signals) >= 2
        has_export_signature = metrics.export_like_score >= 1.0
        has_ai_signature = bool(metrics.known_ai_signature)

        # Base veto condition: real photos with high PRNU
        base_can_veto = not is_dirty and metrics.ml_score < 0.85

        # Override veto if there's conflict evidence (AI signatures)
        if has_stat_consensus or has_export_signature or has_ai_signature:
            base_can_veto = False
            if has_stat_consensus:
                suppressed_signals.append(
                    "PRNU Veto (Evidência de Conflito: DNA Estatístico)"
                )
            if has_export_signature:
                suppressed_signals.append(
                    "PRNU Veto (Evidência de Conflito: Export Sintética)"
                )
            if has_ai_signature:
                suppressed_signals.append(
                    f"PRNU Veto (Evidência de Conflito: Assinatura {metrics.known_ai_signature})"
                )

        can_veto = base_can_veto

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

        # Sprint 14: Add deepfake score to tampering analysis
        deepfake_score = getattr(metrics, "deepfake_score", 0.0)
        deepfake_signals = getattr(metrics, "deepfake_signals", []) or []

        # If deepfake detected (even at lower scores), show signals in dominant
        # to ensure visibility in frontend
        if deepfake_score > 0.3:
            for sig in deepfake_signals:
                if sig not in dominant_signals:
                    # Add prefix to ensure deepfake signals stand out in UI
                    dominant_signals.append(f"[DEEPFAKE] {sig}")

        # If deepfake detected, increase tampering score significantly
        if deepfake_score > 0.5:
            tampering_score = max(tampering_score, deepfake_score * 0.8)

        # SPRINT 14: Deepfake Absolute Trigger
        # If deepfake is very strong, lock the verdict to "Manipulada"
        if deepfake_score > 0.85:
            absolute_trigger = "deepfake"
            tampering_score = max(tampering_score, 0.95)
            dominant_signals.insert(0, "Face Swap Detectado (Deepfake)")
            logger.debug(f"Deepfake trigger locked: score={deepfake_score}")

        if tampering_score > 0.55:
            class_integridade = "Manipulada Digitalmente"
        elif tampering_score < 0.30:
            class_integridade = "Intacta"
        else:
            class_integridade = "Possível Edição Leve"

        # 4. Score agregado para compatibilidade / métricas auxiliares
        fake_score = max(source_score, tampering_score * 0.75)

        # 4.2 BOOSTER ESTATÍSTICO (Sprint 13 - Statistical Forensic)
        # ATENÇÃO: Implementação segura que NÃO pode criar falsos positivos
        # - Só atua em zona de incerteza: 0.4 < fake_score < 0.65
        # - Requer consenso de 2+ sinais estatísticos
        # - Impacto máximo: +0.10 no score final
        stat_signals = getattr(metrics, "stat_signals", []) or []
        stat_kurtosis = getattr(metrics, "stat_kurtosis", 0.0)
        stat_entropy = getattr(metrics, "stat_entropy", 0.0)
        lbp_variance = getattr(metrics, "lbp_variance", 0.0)

        signals_count = len(stat_signals)

        if 0.4 < fake_score < 0.65 and signals_count >= 2:
            # Calcular boost baseado em quantos sinais confirmam anomalia
            boost = min(0.10, signals_count * 0.04)
            fake_score = fake_score + boost

            # Adicionar sinais estatísticos aos dominant_signals
            for signal in stat_signals:
                if signal not in dominant_signals:
                    dominant_signals.append(signal)

        # 4.3 Decisão operacional calibrada.
        # A Matriz 2D é a verdade principal para UI e explicabilidade.
        # O label operacional abaixo preserva recall e comportamento histórico.
        if fake_score > 0.55:
            classification = "IA Detectada"
        elif fake_score > 0.35:
            classification = "Manipulação Suspeita"
        else:
            classification = "Proveniência Real"

        # 5. Gatilhos Absolutos (Sobrescrevem tudo e travam a classificação)
        if metrics.has_immunity_seal:
            classification = "Real (Autenticidade de Hardware)"
            absolute_trigger = "immunity"
            fake_score = 0.05
            class_origem = "Foto Real (Ruído de Sensor Detectado)"

        if metrics.cmfd_features > 10 and not is_dirty:
            classification = "Fraude Digital (Clonagem Detectada)"
            absolute_trigger = "cmfd"
            fake_score = max(fake_score, 0.85)
            class_origem = "Conteúdo Sintético (IA)"

        if metrics.iris_error > 35.0:
            classification = "IA (Anomalia Biológica)"
            absolute_trigger = "anatomy"
            fake_score = max(fake_score, 0.95)
            class_origem = "Conteúdo Sintético (IA)"

        if metrics.known_ai_signature:
            classification = f"IA Detectada ({metrics.known_ai_signature})"
            absolute_trigger = "signature"
            fake_score = max(fake_score, 0.99)
            class_origem = "Conteúdo Sintético (IA)"
            if f"Assinatura: {metrics.known_ai_signature}" not in dominant_signals:
                dominant_signals.insert(0, f"Assinatura: {metrics.known_ai_signature}")

        if deepfake_score > 0.85:
            absolute_trigger = "deepfake"
            classification = "Manipulação Facial (Deepfake)"
            fake_score = max(fake_score, 0.95)
            class_origem = "Conteúdo Sintético (IA)"

        # Registro de sinais suprimidos (para transparência no dashboard)
        for sig, val in m.items():
            if val < 0.5:
                suppressed_signals.append(f"{sig} (context-suppressed)")

        # Forçar Veredito Combinado a usar a classificação se for IA absoluta
        combined_verdict, combined_summary = build_combined_verdict(
            class_origem, class_integridade
        )

        # Refinamento final do Veredito para UI (Diego's request)
        if absolute_trigger and absolute_trigger != "immunity":
            combined_verdict = classification
            if absolute_trigger == "signature":
                combined_summary = f"A imagem contém assinaturas digitais explícitas de geração por {metrics.known_ai_signature}."
            elif absolute_trigger == "anatomy":
                combined_summary = "Anomalias biométricas detectadas (padrão de íris e geometria facial) são incompatíveis com fotos reais."
            elif absolute_trigger == "deepfake":
                combined_summary = "Evidências críticas de manipulação facial (Face Swap) detectadas via redes neurais forenses."

        return FusionResult(
            fake_score=round(float(fake_score), 4),
            classification=classification,
            source_score=round(float(source_score), 4),
            tampering_score=round(float(tampering_score), 4),
            classificacao_origem=class_origem,
            classificacao_integridade=class_integridade,
            combined_verdict=combined_verdict,
            combined_summary=combined_summary,
            absolute_trigger=absolute_trigger,
            dominant_signals=dominant_signals,
            suppressed_signals=suppressed_signals,
        )
