"""Geracao de laudos forenses em PDF com padrao tecnico-profissional."""

import base64
import hashlib
import io
import json
import logging
import traceback
from datetime import datetime
from pathlib import Path

from fpdf import FPDF
from PIL import Image

logger = logging.getLogger(__name__)


def _safe_text(value) -> str:
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8", errors="replace")
    if value is None:
        value = ""
    return str(value).encode("latin-1", "replace").decode("latin-1")


def _fmt_float(value, decimals: int = 2) -> str:
    try:
        return f"{float(value):.{decimals}f}"
    except Exception:
        return "N/A"


def _split_supervisor_report(
    explanation: str | None, justification: str | None, simple_fallback: str
) -> dict[str, str]:
    text = (explanation or "").strip()
    lower = text.lower()

    idx_conclusion = lower.find("conclusão pericial:")
    idx_technical = lower.find("fundamentação técnica:")
    idx_simple = lower.find("em linguagem simples:")

    if idx_conclusion >= 0 or idx_technical >= 0 or idx_simple >= 0:
        next_after_conclusion = min(
            [i for i in [idx_technical, idx_simple] if i >= 0] or [len(text)]
        )
        next_after_technical = min([i for i in [idx_simple] if i >= 0] or [len(text)])

        conclusion = (
            text[
                idx_conclusion + len("Conclusão pericial:") : next_after_conclusion
            ].strip()
            if idx_conclusion >= 0
            else ""
        )
        technical = (
            text[
                idx_technical + len("Fundamentação técnica:") : next_after_technical
            ].strip()
            if idx_technical >= 0
            else ""
        )
        simple = (
            text[idx_simple + len("Em linguagem simples:") :].strip()
            if idx_simple >= 0
            else ""
        )

        return {
            "conclusion": conclusion or text,
            "technical": technical or (justification or "").strip(),
            "simple": simple or simple_fallback,
        }

    return {
        "conclusion": text,
        "technical": (justification or "").strip(),
        "simple": simple_fallback,
    }


def _agent_signal(score: float) -> str:
    try:
        score = float(score)
    except Exception:
        return "Inconclusivo"
    if score > 0.55:
        return "Pro-IA"
    if score < 0.45:
        return "Pro-Real"
    return "Inconclusivo"


class ForensicReportPDF(FPDF):
    brand_primary = (198, 154, 61)
    brand_text = (15, 23, 42)
    brand_muted = (100, 116, 139)

    def _draw_brand_logo(self):
        base = Path(__file__).resolve().parents[3]
        candidates = [
            base / "frontend" / "public" / "logo.jpg",
            base / "frontend" / "public" / "logo-icon.png",
            base / "backend" / "assets" / "logo.jpg",
            base / "backend" / "assets" / "logo.png",
        ]
        for path in candidates:
            if path.exists():
                try:
                    self.image(str(path), x=10, y=6.5, w=18)
                    return
                except Exception:
                    return

    def header(self):
        self.set_fill_color(255, 255, 255)
        self.rect(0, 0, 210, 29, style="F")
        self.set_draw_color(226, 232, 240)
        self.set_line_width(0.4)
        self.line(10, 26, 200, 26)
        self.set_draw_color(*self.brand_primary)
        self.set_line_width(0.5)
        self.line(10, 27, 200, 27)

        self._draw_brand_logo()

        self.set_xy(31, 7)
        self.set_font("helvetica", "B", 17)
        self.set_text_color(*self.brand_text)
        self.cell(0, 8, "EXPLORAI FORENSE", new_x="LMARGIN", new_y="NEXT")

        self.set_x(31)
        self.set_font("helvetica", "", 9)
        self.set_text_color(*self.brand_primary)
        self.cell(
            0,
            5,
            "Laudo Tecnico de Autenticidade Digital",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        self.ln(10)

    def footer(self):
        self.set_y(-13)
        self.set_font("helvetica", "I", 8)
        self.set_text_color(148, 163, 184)
        self.cell(0, 6, f"Pagina {self.page_no()} | ExplorAI Forense", align="C")

    def section_title(self, title: str):
        self.set_fill_color(245, 247, 255)
        self.set_text_color(*self.brand_text)
        self.set_font("helvetica", "B", 12)
        self.cell(0, 9, _safe_text(title), new_x="LMARGIN", new_y="NEXT", fill=True)
        self.ln(1)

    def body_text(self, text: str):
        self.set_font("helvetica", "", 10)
        self.set_text_color(51, 65, 85)
        self.multi_cell(0, 5.4, _safe_text(text))
        self.ln(1)

    def key_value_row(self, key: str, value: str):
        self.set_font("helvetica", "B", 9)
        self.set_text_color(71, 85, 105)
        self.cell(58, 6, _safe_text(key), border=0)
        self.set_font("helvetica", "", 9)
        self.set_text_color(15, 23, 42)
        self.cell(0, 6, _safe_text(value), new_x="LMARGIN", new_y="NEXT")


def _build_conclusion(
    classification: str, trigger: str | None, fake_score: float
) -> str:
    if trigger == "immunity":
        return "Conclusão técnica: autenticidade de hardware detectada; evidência forte de imagem real."
    if trigger == "cmfd":
        return "Conclusão técnica: padrão de clonagem de pixels detectado; evidência forte de edição/manipulação."
    if trigger == "anatomy":
        return "Conclusão técnica: anomalia biométrica severa detectada; evidência forte de síntese por IA."
    if "IA" in (classification or ""):
        return "Conclusão técnica: conjunto de sinais converge para alta probabilidade de geração artificial."
    if "real" in (classification or "").lower():
        return "Conclusão técnica: conjunto de sinais converge para autenticidade fotográfica predominante."
    return f"Conclusão técnica: sinais mistos; decisão final por fusão estatística (fake_score={_fmt_float(fake_score, 4)})."


def _judicial_verdict_label(classification: str) -> str:
    if "IA" in (classification or ""):
        return "CONVERGENCIA DE SINAIS DE ARTIFICIALIDADE"
    if "real" in (classification or "").lower():
        return "CONVERGENCIA DE SINAIS DE AUTENTICIDADE FOTOGRAFICA"
    return "SINAIS MISTOS COM NECESSIDADE DE CORROBORACAO PERICIAL"


def _ml_disagreement_note(data: dict) -> str:
    agents = data.get("agent_reports", []) or []
    ml_agent = None
    for agent in agents:
        name = _safe_text(agent.get("agent_name", "")).lower()
        if "vit" in name or "ml" in name:
            ml_agent = agent
            break

    if not ml_agent:
        return "Sem divergencia relevante de classificador neural registrada no conjunto atual."

    score = ml_agent.get("score", 0.5)
    signal = _agent_signal(score)
    conf = _safe_text(ml_agent.get("confidence", "0"))
    fake_score = float(data.get("fake_score", 0.0) or 0.0)

    if signal == "Pro-Real" and fake_score >= 0.55:
        return (
            "Houve divergência controlada: o classificador neural visual apontou sinal Pró-Real "
            f"(confiança interna {conf}%), porém os eixos físicos (CFA/ELA/PRNU) prevaleceram na fusão. "
            "Esse padrão é compatível com IA de alta verossimilhança estética que engana detectores visuais simples."
        )

    return (
        f"Classificador neural em {signal} (confiança interna {conf}%). "
        "A decisão final foi mantida por fusão hierárquica entre sinais físicos e estruturais."
    )


def _simple_language_summary(data: dict) -> str:
    classification = _safe_text(data.get("classification", "Incerto"))
    cfa = float(data.get("cfa_grad", 0.0) or 0.0)
    ela = float(data.get("ela_score", 0.0) or 0.0)
    ml = float(data.get("ml_score", 0.0) or 0.0)

    if "IA" in classification:
        return (
            "Em linguagem simples: a imagem parece real para observadores comuns e até para parte dos modelos de visão, "
            f"mas a perícia de baixo nível encontrou assinatura física inconsistente de sensor (CFA={_fmt_float(cfa, 2)}) "
            f"e compressão atípica (ELA={_fmt_float(ela, 2)}), confirmando origem sintética com alta segurança técnica."
        )
    if "real" in classification.lower():
        return (
            "Em linguagem simples: os sinais físicos essenciais de captura por câmera foram preservados e não houve "
            "inconsistências robustas suficientes para sustentar tese de síntese artificial."
        )
    return (
        "Em linguagem simples: há sinais conflitantes. O sistema não descarta artificialidade nem autenticidade sem "
        "corroboração técnica adicional."
    )


def _forensic_efficiency_rows(data: dict) -> list[tuple[str, str, str]]:
    cfa = float(data.get("cfa_grad", 0.0) or 0.0)
    ela = float(data.get("ela_score", 0.0) or 0.0)
    ml_note = _ml_disagreement_note(data)

    if cfa < 3.0:
        cfa_status = f"Alerta forte no CFA ({_fmt_float(cfa, 2)})"
        cfa_arg = "A estrutura de demosaicing Bayer não foi reproduzida de forma fisicamente plausível."
    elif cfa < 8.0:
        cfa_status = f"Faixa intermediária no CFA ({_fmt_float(cfa, 2)})"
        cfa_arg = "Sinal físico contextual com peso técnico moderado na fusão final."
    else:
        cfa_status = f"Faixa alta no CFA ({_fmt_float(cfa, 2)})"
        cfa_arg = "Padrão mais compatível com sensor real, sem descarte automático dos demais eixos."

    if ela >= 0.80:
        ela_status = f"Alerta forte ELA ({_fmt_float(ela, 2)})"
        ela_arg = "Inconsistências de recompressão reforçam hipótese de síntese/edição digital."
    elif ela >= 0.55:
        ela_status = f"Zona intermediária ELA ({_fmt_float(ela, 2)})"
        ela_arg = "Há inconsistências presentes, avaliadas em conjunto com sinais físicos de sensor."
    else:
        ela_status = f"Zona baixa ELA ({_fmt_float(ela, 2)})"
        ela_arg = "Compressão isoladamente orgânica; sem prevalência sobre os eixos físicos estruturais."

    return [
        ("Sinais Físicos", cfa_status, cfa_arg),
        ("Análise ELA", ela_status, ela_arg),
        (
            "Classificador ML",
            "Divergência controlada"
            if "divergencia" in ml_note.lower()
            else "Coerente",
            ml_note,
        ),
    ]


def _reference_band_rows(data: dict) -> list[tuple[str, str, str, str]]:
    cfa = float(data.get("cfa_grad", 0.0) or 0.0)
    ela = float(data.get("ela_score", 0.0) or 0.0)
    prnu = float(data.get("prnu_var", 0.0) or 0.0)
    ml = float(data.get("ml_score", 0.0) or 0.0)
    fake = float(data.get("fake_score", 0.0) or 0.0)

    def cfa_read(v: float) -> str:
        if v < 3.0:
            return "Baixo para camera Bayer"
        if v > 10.0:
            return "Compativel com sensor real"
        return "Faixa contextual"

    def ela_read(v: float) -> str:
        if v >= 0.80:
            return "Inconsistencia forte"
        if v >= 0.55:
            return "Inconsistencia moderada"
        return "Compressao organica"

    def prnu_read(v: float) -> str:
        if v < 2.0:
            return "Ruido fisico fraco"
        if v > 8.0:
            return "Assinatura de sensor forte"
        return "Faixa intermediaria"

    def ml_read(v: float) -> str:
        if v >= 0.85:
            return "Neural pro-IA"
        if v <= 0.35:
            return "Neural pro-Real"
        return "Neural inconclusivo"

    def fake_read(v: float) -> str:
        if v >= 0.55:
            return "Convergencia pro-IA"
        if v <= 0.42:
            return "Convergencia pro-Real"
        return "Zona mista"

    return [
        ("CFA", _fmt_float(cfa, 2), "<3.0 / 3.0-10.0 / >10.0", cfa_read(cfa)),
        ("ELA", _fmt_float(ela, 3), "<0.55 / 0.55-0.79 / >=0.80", ela_read(ela)),
        ("PRNU", _fmt_float(prnu, 4), "<2.0 / 2.0-8.0 / >8.0", prnu_read(prnu)),
        ("ML", _fmt_float(ml, 4), "<=0.35 / 0.36-0.84 / >=0.85", ml_read(ml)),
        (
            "Fake Score",
            _fmt_float(fake, 4),
            "<=0.42 / 0.43-0.54 / >=0.55",
            fake_read(fake),
        ),
    ]


def _legal_objective_conclusion(data: dict) -> list[tuple[str, str]]:
    classification = _safe_text(data.get("classification", "Incerto"))
    fake_score = data.get("fake_score", 0.0)
    trigger = _safe_text(data.get("absolute_trigger") or "não acionada")
    ela = data.get("ela_score", 0.0)
    prnu = data.get("prnu_var", 0.0)
    cfa = data.get("cfa_grad", 0.0)
    ml = data.get("ml_score", 0.0)
    cmfd = data.get("cmfd_features", 0)
    anatomy = data.get("anatomy_score", 0.0)

    blocks: list[tuple[str, str]] = []
    blocks.append(
        (
            "Síntese Fática",
            "A evidência digital foi submetida a análise automatizada multicamada, "
            "com correlação entre sinais físicos (ELA/PRNU/CFA), sinais estruturais "
            "(CMFD/Anatomy) e classificador neural (ML).",
        )
    )

    blocks.append(
        (
            "Quesito Técnico Respondido",
            "Classificação final: "
            f"{classification}. Fake score consolidado: {_fmt_float(fake_score, 4)}. "
            f"Regra absoluta: {trigger}.",
        )
    )

    blocks.append(
        (
            "Fundamentação Objetiva",
            f"ELA={_fmt_float(ela, 3)}, PRNU={_fmt_float(prnu, 4)}, "
            f"CFA={_fmt_float(cfa, 2)}, ML={_fmt_float(ml, 4)}, "
            f"CMFD={_safe_text(cmfd)}, Anatomy={_fmt_float(anatomy, 2)}.",
        )
    )

    probability_text = ""
    if "IA" in classification:
        probability_text = (
            "Há predomínio de evidências técnicas de artificialidade, com convergência "
            "entre os eixos analíticos e baixa probabilidade de origem puramente fotográfica."
        )
    elif "real" in classification.lower():
        probability_text = (
            "Há predomínio de sinais de autenticidade fotográfica, sem indícios robustos "
            "suficientes para descaracterizar origem real da captura."
        )
    else:
        probability_text = (
            "Sinais em faixa mista, com necessidade de corroboração por perícia humana "
            "complementar e demais elementos probatórios para fechamento conclusivo."
        )

    blocks.append(("Conclusão em termos de Probabilidade Técnica", probability_text))
    blocks.append(
        (
            "Nota de Uso Processual",
            "Recomenda-se juntada deste laudo como elemento técnico de suporte, em conjunto "
            "com cadeia de custódia completa e, quando cabível, perícia oficial presencial. "
            "Este documento não substitui ato pericial estatal quando exigido por rito judicial específico.",
        )
    )
    return blocks


def _explain_metric(name: str, value, data: dict) -> str:
    try:
        v = float(value)
    except Exception:
        return f"{name}: valor indisponível para interpretação técnica."

    if name == "ELA":
        if v >= 0.80:
            return f"ELA={_fmt_float(v, 3)} indica forte inconsistência local de recompressão, compatível com síntese/edição digital."
        if v <= 0.50:
            return f"ELA={_fmt_float(v, 3)} indica padrão de compressão orgânico, mais compatível com captura fotográfica real."
        return f"ELA={_fmt_float(v, 3)} em zona intermediária; exige correlação com PRNU, CFA e ML para conclusão segura."

    if name == "PRNU":
        if v < 2.0:
            return f"PRNU={_fmt_float(v, 4)} baixo sugere ausência de ruído físico de sensor, sinal recorrente em imagens sintéticas."
        if v > 8.0:
            return f"PRNU={_fmt_float(v, 4)} elevado sugere assinatura de sensor fotográfico real."
        return (
            f"PRNU={_fmt_float(v, 4)} moderado; evidência não conclusiva isoladamente."
        )

    if name == "CFA":
        if v < 3.0:
            return f"CFA={_fmt_float(v, 2)} muito baixo sugere padrão de demosaicing pouco natural para câmera Bayer."
        if v > 10.0:
            return f"CFA={_fmt_float(v, 2)} preserva gradiente de interpolação compatível com captura por câmera real."
        return f"CFA={_fmt_float(v, 2)} intermediário; sinal contextual para a fusão técnica."

    if name == "ML":
        if v >= 0.85:
            return f"ML={_fmt_float(v, 4)} aponta alta confiança do classificador para padrão artificial."
        if v <= 0.35:
            return f"ML={_fmt_float(v, 4)} aponta baixa probabilidade de artificialidade pelo classificador neural."
        return f"ML={_fmt_float(v, 4)} em zona moderada, exigindo confirmação por evidências físicas."

    if name == "CMFD":
        if v > 10:
            return f"CMFD={int(v)} features aponta forte indício de clonagem de pixels (copy-move)."
        if v > 0:
            return f"CMFD={int(v)} features sugere possível edição localizada, sem conclusão absoluta isolada."
        return "CMFD=0 não encontrou evidências robustas de clonagem de blocos."

    if name == "ANATOMY":
        if v > 35:
            return f"Anatomy={_fmt_float(v, 2)} alto sugere anomalia biométrica relevante (íris/pupila) associada à geração por IA."
        if v < 12:
            return f"Anatomy={_fmt_float(v, 2)} baixo não indica anomalias biométrico-faciais severas."
        return f"Anatomy={_fmt_float(v, 2)} em faixa contextual; sem gatilho biométrico absoluto."

    if name == "FAKE":
        cls = _safe_text(data.get("classification", "Incerto"))
        return f"FakeScore={_fmt_float(v, 4)} é o consolidado matemático da fusão híbrida, refletindo a classificação final: {cls}."

    return f"{name}={_fmt_float(v, 4)} sem regra interpretativa específica."


def generate_forensic_pdf(data: dict) -> bytes:
    """Gera PDF em memória a partir do payload de análise."""
    try:
        classification = _safe_text(data.get("classification", "Incerto"))
        judicial_label = _judicial_verdict_label(classification)
        ia_prob = data.get("ia_probability_percent", 0.0)
        fake_score = data.get("fake_score", 0.0)
        supervisor_conf = data.get("supervisor_confidence", "N/A")
        absolute_trigger = data.get("absolute_trigger")
        analysis_id = _safe_text(data.get("analysis_id", "N/A"))
        generated_at = datetime.now().strftime("%d/%m/%Y %H:%M")

        pdf = ForensicReportPDF(format="A4", unit="mm")
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        pdf.set_draw_color(226, 232, 240)
        pdf.set_fill_color(255, 255, 255)
        pdf.rect(10, 33, 190, 36, style="DF")

        pdf.set_xy(14, 37)
        pdf.set_font("helvetica", "B", 14)
        if "IA" in classification:
            pdf.set_text_color(220, 38, 38)
        elif "real" in classification.lower():
            pdf.set_text_color(22, 163, 74)
        else:
            pdf.set_text_color(217, 119, 6)
        pdf.cell(0, 8, f"VEREDITO: {judicial_label}", new_x="LMARGIN", new_y="NEXT")

        pdf.set_x(14)
        pdf.set_font("helvetica", "", 10)
        pdf.set_text_color(71, 85, 105)
        pdf.cell(
            0,
            6,
            f"Classificação original: {classification}  |  Probabilidade IA: {_fmt_float(ia_prob, 1)}%  |  Confiança Supervisor: {supervisor_conf}%",
        )

        pdf.set_xy(14, 57)
        pdf.set_font("helvetica", "I", 9)
        pdf.set_text_color(100, 116, 139)
        pdf.multi_cell(
            182,
            4.8,
            _safe_text(_build_conclusion(classification, absolute_trigger, fake_score)),
        )

        pdf.ln(10)
        pdf.section_title("1. Identificação e Cadeia Mínima de Custódia")
        pdf.key_value_row("ID da Análise", analysis_id)
        pdf.key_value_row("Data/Hora de Emissão", generated_at)
        pdf.key_value_row("Motor", "ExplorAI Forense v1")
        pdf.key_value_row(
            "Escopo", "Análise técnica automatizada de autenticidade de imagem"
        )

        pdf.section_title("2. Parecer Consolidado")
        supervisor_expl = data.get(
            "supervisor_explanation",
            "Não houve parecer textual detalhado; mantendo decisão técnica do motor estatístico.",
        )
        report_sections = _split_supervisor_report(
            supervisor_expl,
            data.get("supervisor_justification", ""),
            _simple_language_summary(data),
        )

        pdf.set_font("helvetica", "B", 10)
        pdf.set_text_color(30, 41, 59)
        pdf.multi_cell(0, 5.6, "Conclusão Pericial")
        pdf.body_text(report_sections["conclusion"])

        if report_sections["technical"]:
            pdf.set_font("helvetica", "B", 10)
            pdf.set_text_color(30, 41, 59)
            pdf.multi_cell(0, 5.6, "Fundamentação Técnica")
            pdf.body_text(report_sections["technical"])

        if report_sections["simple"]:
            pdf.set_font("helvetica", "B", 10)
            pdf.set_text_color(30, 41, 59)
            pdf.multi_cell(0, 5.6, "Em Linguagem Simples")
            pdf.body_text(report_sections["simple"])

        pdf.section_title("3. Métricas Técnicas Fundamentais")
        pdf.key_value_row("Fake Score (0-1)", _fmt_float(fake_score, 4))
        pdf.key_value_row("ELA Score", _fmt_float(data.get("ela_score", 0.0), 3))
        pdf.key_value_row("PRNU Variance", _fmt_float(data.get("prnu_var", 0.0), 4))
        pdf.key_value_row("CFA Gradient", _fmt_float(data.get("cfa_grad", 0.0), 2))
        pdf.key_value_row("ML Score", _fmt_float(data.get("ml_score", 0.0), 4))
        pdf.key_value_row("CMFD Features", _safe_text(data.get("cmfd_features", 0)))
        pdf.key_value_row(
            "Anatomy Score", _fmt_float(data.get("anatomy_score", 0.0), 2)
        )
        pdf.key_value_row(
            "Regra Absoluta", _safe_text(absolute_trigger or "não acionada")
        )

        disqualified = data.get("disqualified_tests") or []
        if disqualified:
            pdf.key_value_row(
                "Outliers Desqualificados",
                ", ".join([_safe_text(x) for x in disqualified]),
            )

        pdf.section_title("4. Interpretação Técnica por Eixo")
        pdf.body_text(
            "Hierarquia aplicada: sinais físicos (CFA/ELA/PRNU) possuem precedência sobre inferência visual neural quando há conflito, "
            "especialmente em cenários de IA de alta qualidade estética."
        )
        pdf.body_text(_explain_metric("FAKE", data.get("fake_score", 0.0), data))
        pdf.body_text(_explain_metric("ELA", data.get("ela_score", 0.0), data))
        pdf.body_text(_explain_metric("PRNU", data.get("prnu_var", 0.0), data))
        pdf.body_text(_explain_metric("CFA", data.get("cfa_grad", 0.0), data))
        pdf.body_text(_explain_metric("ML", data.get("ml_score", 0.0), data))
        pdf.body_text(_explain_metric("CMFD", data.get("cmfd_features", 0), data))
        pdf.body_text(_explain_metric("ANATOMY", data.get("anatomy_score", 0.0), data))

        pdf.section_title("5. Resumo Executivo em Linguagem Simples")
        pdf.body_text(report_sections["simple"])

        pdf.section_title("6. Tabela de Eficiência Forense")
        pdf.set_font("helvetica", "B", 9)
        pdf.set_fill_color(241, 245, 249)
        pdf.set_text_color(51, 65, 85)
        pdf.cell(36, 7, "Eixo Analítico", border=1, fill=True)
        pdf.cell(44, 7, "Status", border=1, fill=True)
        pdf.cell(
            110,
            7,
            "Argumento de Confiança",
            border=1,
            fill=True,
            new_x="LMARGIN",
            new_y="NEXT",
        )

        pdf.set_font("helvetica", "", 8)
        for axis, status, arg in _forensic_efficiency_rows(data):
            axis_txt = _safe_text(axis)[:24]
            status_txt = _safe_text(status)[:28]
            arg_txt = _safe_text(arg)[:72]
            pdf.cell(36, 10, axis_txt, border=1)
            pdf.cell(44, 10, status_txt, border=1)
            pdf.cell(110, 10, arg_txt, border=1, new_x="LMARGIN", new_y="NEXT")

        pdf.section_title("7. Matriz de Especialistas")
        agents = data.get("agent_reports", []) or []
        if not agents:
            pdf.body_text("Sem relatórios individuais de agentes para esta análise.")
        else:
            pdf.set_font("helvetica", "B", 9)
            pdf.set_fill_color(241, 245, 249)
            pdf.set_text_color(51, 65, 85)
            pdf.cell(90, 7, "Agente", border=1, fill=True)
            pdf.cell(35, 7, "Sinal", border=1, fill=True)
            pdf.cell(25, 7, "Confiança", border=1, fill=True)
            pdf.cell(40, 7, "Score", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

            pdf.set_font("helvetica", "", 9)
            for agent in agents[:12]:
                name = _safe_text(agent.get("agent_name", "Agente"))
                score = agent.get("score", 0.5)
                conf = _safe_text(agent.get("confidence", "0"))
                signal = _agent_signal(score)
                score_txt = _fmt_float(score, 4)

                pdf.set_text_color(30, 41, 59)
                pdf.cell(90, 7, name[:45], border=1)
                pdf.cell(35, 7, signal, border=1)
                pdf.cell(25, 7, f"{conf}%", border=1)
                pdf.cell(40, 7, score_txt, border=1, new_x="LMARGIN", new_y="NEXT")

            pdf.ln(2)
            pdf.section_title("8. Parecer Individual dos Agentes")
            for idx, agent in enumerate(agents[:8], 1):
                name = _safe_text(agent.get("agent_name", f"Agente {idx}"))
                score_txt = _fmt_float(agent.get("score", 0.5), 4)
                conf = _safe_text(agent.get("confidence", "0"))
                explanation = _safe_text(
                    agent.get("explanation", "Sem justificativa textual registrada.")
                )
                raw_metrics = agent.get("raw_metrics") or {}

                pdf.set_font("helvetica", "B", 10)
                pdf.set_text_color(30, 41, 59)
                pdf.set_x(10)
                pdf.multi_cell(
                    0,
                    5.6,
                    f"{idx}. {name} | Sinal: {_agent_signal(agent.get('score', 0.5))} | Confiança: {conf}% | Score: {score_txt}",
                )
                pdf.set_font("helvetica", "", 9)
                pdf.set_text_color(51, 65, 85)
                pdf.set_x(10)
                pdf.multi_cell(0, 5, explanation)

                if raw_metrics:
                    raw_json = _safe_text(json.dumps(raw_metrics, ensure_ascii=False))
                    if len(raw_json) > 420:
                        raw_json = raw_json[:420] + "..."
                    pdf.set_font("helvetica", "I", 8)
                    pdf.set_text_color(100, 116, 139)
                    pdf.set_x(10)
                    pdf.multi_cell(0, 4.5, f"Métricas brutas: {raw_json}")
                pdf.ln(1)

        pdf.section_title("9. Conclusão Pericial Objetiva")
        for title, text in _legal_objective_conclusion(data):
            pdf.set_font("helvetica", "B", 10)
            pdf.set_text_color(30, 41, 59)
            pdf.set_x(10)
            pdf.multi_cell(0, 5.5, _safe_text(title))
            pdf.set_font("helvetica", "", 9)
            pdf.set_text_color(51, 65, 85)
            pdf.set_x(10)
            pdf.multi_cell(0, 5, _safe_text(text))
            pdf.ln(0.8)

        pdf.section_title("10. Escopo, Limites e Uso Jurídico")
        pdf.body_text(
            "Este documento constitui parecer técnico automatizado para suporte de triagem e auditoria. "
            "A conclusão deve ser analisada em conjunto com contexto probatório, cadeia de custódia completa e, "
            "quando necessário, perícia humana complementar."
        )

        payload_for_hash = json.dumps(
            data, ensure_ascii=False, sort_keys=True, default=str
        )
        digest = hashlib.sha256(payload_for_hash.encode("utf-8")).hexdigest()

        pdf.section_title("11. Integridade do Relatório")
        pdf.key_value_row("Hash SHA-256 (payload analisado)", digest)
        pdf.key_value_row(
            "Assinatura de Emissão", "ExplorAI Forense - emissão automatizada"
        )

        pdf.add_page()
        pdf.section_title("12. Quadro Comparativo de Faixas de Referência")
        pdf.body_text(
            "As faixas abaixo são referências internas de interpretação forense desta metodologia, "
            "utilizadas para padronizar leitura técnica e reduzir ambiguidade argumentativa."
        )

        pdf.set_font("helvetica", "B", 8)
        pdf.set_fill_color(241, 245, 249)
        pdf.set_text_color(51, 65, 85)
        pdf.cell(22, 8, "Métrica", border=1, fill=True)
        pdf.cell(28, 8, "Valor", border=1, fill=True)
        pdf.cell(66, 8, "Faixa de Referência", border=1, fill=True)
        pdf.cell(
            84, 8, "Leitura Técnica", border=1, fill=True, new_x="LMARGIN", new_y="NEXT"
        )

        pdf.set_font("helvetica", "", 8)
        for metric, value, band, reading in _reference_band_rows(data):
            pdf.cell(22, 8, _safe_text(metric), border=1)
            pdf.cell(28, 8, _safe_text(value), border=1)
            pdf.cell(66, 8, _safe_text(band), border=1)
            pdf.cell(
                84, 8, _safe_text(reading), border=1, new_x="LMARGIN", new_y="NEXT"
            )

        pdf.ln(3)
        pdf.section_title("13. Glossário Técnico Essencial")

        glossary_rows = [
            (
                "CFA (Color Filter Array)",
                "Analisa o padrão de interpolação de cor do sensor (Bayer/demosaicing).",
                f"No caso: CFA={_fmt_float(data.get('cfa_grad', 0.0), 2)}; valor baixo pode indicar origem não capturada por sensor físico.",
            ),
            (
                "ELA (Error Level Analysis)",
                "Detecta inconsistências de recompressão e distribuição de erro JPEG.",
                f"No caso: ELA={_fmt_float(data.get('ela_score', 0.0), 3)}; sinal de compressão pode divergir de foto nativa.",
            ),
            (
                "PRNU (Sensor Noise)",
                "Assinatura estatística de ruído fino associada ao hardware da câmera.",
                f"No caso: PRNU={_fmt_float(data.get('prnu_var', 0.0), 4)}; leitura integrada com CFA e ELA.",
            ),
            (
                "ML ViT (Classificador Neural)",
                "Classificador visual treinado para padrões estéticos de artificialidade.",
                f"No caso: ML={_fmt_float(data.get('ml_score', 0.0), 4)}; pode divergir em IA visualmente sofisticada.",
            ),
            (
                "Fake Score (Fusão Híbrida)",
                "Consolida os eixos forenses com pesos técnicos e regras de precedência.",
                f"No caso: Fake Score={_fmt_float(data.get('fake_score', 0.0), 4)}; base do veredito final.",
            ),
        ]

        for term, concept, app in glossary_rows:
            pdf.set_font("helvetica", "B", 9)
            pdf.set_text_color(30, 41, 59)
            pdf.set_x(10)
            pdf.multi_cell(0, 5.2, _safe_text(term))

            pdf.set_font("helvetica", "", 8)
            pdf.set_text_color(51, 65, 85)
            pdf.set_x(10)
            pdf.multi_cell(0, 4.8, _safe_text(concept))

            pdf.set_font("helvetica", "I", 8)
            pdf.set_text_color(100, 116, 139)
            pdf.set_x(10)
            pdf.multi_cell(0, 4.6, _safe_text(app))
            pdf.ln(1)

        heatmap_b64 = data.get("ela_heatmap_full")
        if heatmap_b64 and "base64," in heatmap_b64:
            try:
                pdf.add_page()
                pdf.section_title("Anexo Técnico: Evidência Visual ELA")
                _, encoded = heatmap_b64.split(",", 1)
                image_data = base64.b64decode(encoded)
                img = Image.open(io.BytesIO(image_data))
                if img.mode != "RGB":
                    img = img.convert("RGB")

                img_byte_arr = io.BytesIO()
                img.save(img_byte_arr, format="PNG")
                img_byte_arr.seek(0)

                pdf.image(img_byte_arr, x=20, y=45, w=170)
                pdf.set_xy(20, 230)
                pdf.body_text(
                    "Mapa ELA para inspeção visual de inconsistências de compressão. "
                    "Áreas mais intensas indicam variações locais de recompressão e possível manipulação."
                )
            except Exception as e:
                logger.warning("Falha ao renderizar anexo ELA: %s", e)

        return bytes(pdf.output())
    except Exception as e:
        logger.error("Erro detalhado na geração do PDF: %s", traceback.format_exc())
        raise e
