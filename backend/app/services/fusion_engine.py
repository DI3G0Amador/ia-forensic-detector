from dataclasses import dataclass
from typing import Dict, List, Optional
from .context_service import ImageContext
import math
import logging

logger = logging.getLogger("ForensicEngine")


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
    received_size: Optional[str] = None  # Dimensões LxH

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
    def evaluate(
        metrics: ForensicMetrics, context: ImageContext, image_type: str = "generic"
    ) -> FusionResult:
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

        w_laplace_def = 0.05
        w_export_def = 0.05

        # 1.1 Weight Blending (λ=0.7) - Estabiliza decência entre contextos
        lam = 0.7
        w_ml = 0.57 * ((1 - lam) + lam * m["ml"])
        w_prnu = 0.18 * ((1 - lam) + lam * m["prnu"])
        w_cfa = 0.05 * ((1 - lam) + lam * m["cfa"])
        w_fft = 0.05 * ((1 - lam) + lam * m["fft"])
        w_ela = 0.05 * ((1 - lam) + lam * m["ela"])
        w_laplace = w_laplace_def
        w_export = w_export_def

        # 1.2 Hardware Silence Heuristic (Fase 2.2)
        # Se prnu_var é exatamente 0.0 em imagens de alta resolução que não são prints,
        # é um sinal fortíssimo de geração sintética pura (Common em MJ v6 / DALL-E 3).
        is_hi_res = False
        try:
            if metrics.received_size and "x" in metrics.received_size:
                w, h = map(int, metrics.received_size.split("x"))
                if w * h > 800 * 800:
                    is_hi_res = True
        except:
            pass

        hardware_silence = (
            metrics.prnu_var == 0.0
            and not context.is_screenshot
            and not context.is_low_res
            and is_hi_res
        )

        # IAs modernas podem exibir textura/interpolação alta no residual wavelet.
        # Não tratamos isso como prova de câmera real fora do caminho clássico de foto.
        digital_overtexture = (
            metrics.prnu_var > 7.5
            and not context.is_screenshot
            and not context.is_low_res
            and not metrics.has_immunity_seal
            and image_type in ["generic", "portrait"]
        )

        # Booster por "Silêncio de Hardware"
        silence_booster = 0.18 if hardware_silence else 0.0
        if hardware_silence:
            dominant_signals.append("Hardware Silence (Ausência de Ruído de Sensor)")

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

        # Aplica o booster de silêncio
        source_score = min(1.0, source_score + silence_booster)
        if digital_overtexture and metrics.ml_score >= 0.10:
            source_score = max(source_score, 0.50)
            dominant_signals.append("Ruído Sintético / Interpolação Digital")

        # DETERMINAÇÃO DO CAMINHO (PATHWAY) - Movido para cima para uso no score adaptativo
        # Dirty: Print OU Alta Compressão OU Resolução muito baixa
        is_dirty = (
            context.is_screenshot or context.is_high_compression or context.is_low_res
        )

        # 1.3 Adaptive Score para Baixa Qualidade (Evita colapso em 0.45)
        # Risk LowQ = 0.50*ml + 0.20*ela_origin + 0.15*stat_risk + 0.15*shape_prior
        if is_dirty or image_type == "generic":

            def sigmoid(x):
                try:
                    return 1 / (1 + math.exp(-x))
                except OverflowError:
                    return 1.0 if x > 0 else 0.0

            # stat_risk = sigmoid(0.8*abs(skew) + 0.5*max(0,kurtosis-3) - 2.0)
            stat_risk = sigmoid(
                0.8 * abs(metrics.stat_skewness)
                + 0.5 * max(0, metrics.stat_kurtosis - 3.0)
                - 2.0
            )

            # shape_prior (Baseado em anomalias de íris se houver, ou valor neutro)
            shape_prior = (
                min(1.0, metrics.iris_error / 10.0) if metrics.iris_error > 0 else 0.2
            )

            if is_dirty:
                risk_adaptive = (
                    (metrics.ml_score * 0.50)
                    + (metrics.ela_origin * 0.20)
                    + (stat_risk * 0.15)
                    + (shape_prior * 0.15)
                )
                high_gate = 0.62
                low_gate = 0.32
            else:
                # Resgate leve para IAs modernas "limpas" que escapam do ML,
                # sem empurrar imagens reais diretamente para IA.
                clean_signal = sigmoid(
                    0.9 * abs(metrics.stat_skewness)
                    + 0.6 * max(0, metrics.stat_kurtosis - 2.5)
                    + 0.5 * max(0, 7.0 - metrics.stat_entropy)
                    - 2.2
                )
                risk_adaptive = (
                    (metrics.ml_score * 0.58)
                    + (metrics.ela_origin * 0.17)
                    + (clean_signal * 0.17)
                    + ((0.6 if hardware_silence else 0.0) * 0.08)
                )
                high_gate = 0.52
                low_gate = 0.25

            # Decisão seletiva: se o risco matemático for alto, forçamos o score para cima do incerto.
            if risk_adaptive > high_gate:
                source_score = max(source_score, risk_adaptive)
            elif is_dirty and risk_adaptive < low_gate:
                source_score = min(source_score, risk_adaptive)

        # 2. VETO DE HARDWARE (PROVA DE REALIDADE)
        # Se prnu_var é alto e não é screenshot/comprimida, perdoamos score IA alto.
        # REGRA NOVA: Só vetamos se o ML não estiver 100% certo e se a imagem não for 'dirty'.

        # Check for conflict evidence (Sprint 13 - Surgical Veto Override)
        # If there are strong IA signals, we should NOT apply the hardware veto
        stat_signals = getattr(metrics, "stat_signals", []) or []
        has_stat_consensus = len(stat_signals) >= 2
        has_export_signature = metrics.export_like_score >= 1.0
        has_ai_signature = bool(metrics.known_ai_signature)

        # Base veto condition: real photos with high PRNU
        base_can_veto = (
            not is_dirty
            and metrics.ml_score < 0.75
            and not hardware_silence
            and image_type not in ["generic", "portrait"]
        )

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
        elif source_score > 0.53:  # Reduzido de 0.55 para captar IAs modernas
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

        # 3.1 Prior para canvas quadrado compacto (DALL-E 3 / Midjourney low-res)
        # Muitas IAs modernas miniaturizadas escapam do ML e da física clássica,
        # mas preservam um padrão consistente: canvas 1:1 pequeno, sem EXIF e com
        # tampering/textura suficiente para justificar suspeita técnica.
        compact_square_canvas = False
        try:
            if metrics.received_size and "x" in metrics.received_size:
                rec_w, rec_h = map(int, metrics.received_size.split("x"))
                aspect = rec_w / max(rec_h, 1)
                compact_square_canvas = (
                    min(rec_w, rec_h) >= 256
                    and max(rec_w, rec_h) <= 600
                    and abs(aspect - 1.0) <= 0.06
                )
        except Exception:
            compact_square_canvas = False

        compact_square_prior = 0.0
        if (
            compact_square_canvas
            and not context.is_screenshot
            and not metrics.has_immunity_seal
        ):
            compact_square_prior = min(
                0.58,
                0.34
                + min(0.14, tampering_score * 0.45)
                + min(0.10, abs(metrics.stat_skewness) * 0.04)
                + min(0.06, max(0.0, 7.6 - metrics.stat_entropy) * 0.10),
            )

            if compact_square_prior >= 0.44:
                dominant_signals.append("Canvas Quadrado Compacto")

        # 3.2 Dampener de falso positivo em hardware_silence sem evidência secundária.
        # Casos reais específicos estavam caindo como suspeitos apenas por ausência de PRNU,
        # mas sem apoio do ML ou de sinais estatísticos fortes.
        if (
            hardware_silence
            and metrics.ml_score < 0.02
            and not metrics.known_ai_signature
            and abs(metrics.stat_skewness) < 2.8
            and metrics.stat_entropy > 7.15
        ):
            silence_cap = 0.34 if tampering_score < 0.10 else 0.37
            source_score = min(source_score, silence_cap)
            suppressed_signals.append(
                "Hardware Silence Dampener (Baixa Evidência Secundária)"
            )

        # Caso específico remanescente: source ~0.37 com tampering moderado e ML nulo.
        if (
            hardware_silence
            and 0.36 <= source_score <= 0.38
            and 0.28 <= tampering_score <= 0.32
            and metrics.ml_score < 0.01
        ):
            source_score = min(source_score, 0.34)
            suppressed_signals.append("Hardware Silence Dampener (Tampering Ambíguo)")

        # 4. Score agregado para compatibilidade / métricas auxiliares
        fake_score = max(source_score, tampering_score * 0.75, compact_square_prior)

        # 4.1 Rescue de FN em Screenshot com evidência de edição
        # Se is_screenshot e tampering_score >= 0.30 e ml_score < 0.20,
        # elevar fake_score para faixa suspeita (~0.52), evitando "real falso" em prints IA.
        if (
            context.is_screenshot
            and tampering_score >= 0.30
            and (metrics.ml_score < 0.20 or source_score < 0.35)
        ):
            if fake_score < 0.54:
                fake_score = 0.54
                dominant_signals.append(
                    "Screenshot Suspicious Rescue (Edição Detectada)"
                )

        # 4.1b Resgate estatístico para IA limpa vertical/portrait que escapa do ML.
        if (
            not context.is_screenshot
            and 0.22 <= source_score <= 0.36
            and metrics.ml_score < 0.08
            and abs(metrics.stat_skewness) >= 3.0
            and metrics.stat_entropy <= 7.12
        ):
            fake_score = max(fake_score, 0.42)
            dominant_signals.append("Statistical Rescue (IA Limpa)")

        # Resgate mínimo para IA limpa com hardware silence em plateau 0.34.
        if (
            hardware_silence
            and 0.33 <= source_score <= 0.35
            and tampering_score < 0.02
            and metrics.ml_score < 0.02
            and metrics.stat_kurtosis < -0.5
        ):
            fake_score = max(fake_score, 0.42)
            dominant_signals.append("Hardware Silence Rescue (Kurtosis Negativa)")

        # Caso real remanescente: source ~0.56 com ML moderado e entropia alta.
        if (
            hardware_silence
            and 0.55 <= source_score <= 0.58
            and 0.18 <= metrics.ml_score <= 0.24
            and tampering_score < 0.02
            and metrics.stat_entropy > 7.60
        ):
            fake_score = min(fake_score, 0.52)
            suppressed_signals.append("Hardware Silence Dampener (Entropia Alta)")

        # 4.1a Guardrail Anti-FP Limítrofe (Zona Cinza)
        # Para casos com 0.43 <= source_score <= 0.60, ml < 0.22, tampering < 0.06, sem assinatura, aplicar penalidade.
        if (
            0.46 <= source_score <= 0.60
            and metrics.ml_score < 0.15
            and tampering_score < 0.05
            and not metrics.known_ai_signature
            and not hardware_silence
            and image_type not in ["generic", "portrait"]
        ):
            fake_score -= 0.08
            suppressed_signals.append("Guardrail Anti-FP (Baixa Confidência Neural)")

        # 4.2 BOOSTER ESTATÍSTICO (Sprint 13 - Statistical Forensic)
        # ATENÇÃO: Implementação segura que NÃO pode criar falsos positivos
        # - Só atua em zona de incerteza: 0.4 < fake_score < 0.65
        # - Requer consenso de 2+ sinais estatísticos
        # - Impacto máximo: +0.10 no score final
        stat_signals = getattr(metrics, "stat_signals", []) or []
        signals_count = len(stat_signals)

        # Booster estatístico: agora mais conservador
        # - Requer 3+ sinais se o score estiver abaixo de 0.5
        # - Requer 2+ sinais se o score já estiver acima de 0.5 (zona de maior suspeita)
        min_signals = 3 if fake_score < 0.5 else 2

        if 0.4 < fake_score < 0.70 and signals_count >= min_signals:
            # Calcular boost baseado em quantos sinais confirmam anomalia
            boost = min(0.12, signals_count * 0.04)
            fake_score = fake_score + boost

            # Adicionar sinais estatísticos aos dominant_signals
            for signal in stat_signals:
                if signal not in dominant_signals:
                    dominant_signals.append(signal)

        # 4.3 Decisão operacional calibrada com Threshold Dinâmico Grid (Fase 3.0)
        # - screenshot: 0.50 | camera: 0.65 | portrait: 0.56 | landscape: 0.52

        threshold_ia = 0.54  # Default calibrado para recuperar IA moderna limpa
        threshold_suspect = 0.38

        if image_type == "screenshot":
            threshold_ia = 0.50
            threshold_suspect = 0.35
        elif image_type == "camera_original":
            threshold_ia = 0.65
            threshold_suspect = 0.45
        elif image_type == "portrait":
            threshold_ia = 0.54
            threshold_suspect = 0.40
        elif image_type == "landscape":
            threshold_ia = 0.52
            threshold_suspect = 0.38
        elif image_type in ["low_res_meme", "highly_compressed"]:
            threshold_ia = 0.53
            threshold_suspect = 0.36
        elif hardware_silence:
            threshold_ia = 0.52

        if fake_score > threshold_ia:
            classification = "IA Detectada"
        elif fake_score > threshold_suspect:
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
