"""
chambers.py — Agrupamento de relatórios forenses por tema.

Este arquivo contém as "Câmaras" - funções de formatação que recebem
os dados pré-computados do forense.py e montam relatórios temáticos.

Sem Agentes, sem LLM, apenas formatação inteligente de texto (f-strings).

Suporta o padrão Bypass: as câmaras chamam as tools com precomputed
para que elas pulem o cálculo pesado.
"""

from tools.ela_tool import run_ela_analysis
from tools.cmfd_tool import analyze_cloning_cmfd
from tools.fft_prnu_tool import run_noise_fft_analysis
from tools.metadata_tool import run_metadata_analysis
from tools.vit_tool import run_vit_analysis
from tools.biometria_tool import analyze_anatomy
from tools.laplace_tool import run_laplace_analysis
from tools.rotation_tool import run_rotation_analysis
from tools.statistical_tool import run_statistical_analysis


def run_manipulation_chamber(forensic_data: dict) -> str:
    """
    Câmara focada em detectar edição humana (Photoshop, colagens).

    Args:
        forensic_data: Dados pré-computados do forense.py

    Returns:
        Relatório formatado em markdown com análises de manipulação.
    """
    report = "## CÂMARA DE MANIPULAÇÃO DIGITAL\n\n"

    # ELA Analysis (Contexto de Edição)
    ela_result = run_ela_analysis(img=None, precomputed=forensic_data)
    ela_tamper = forensic_data.get("ela_tampering", 0.0)

    report += f"### ELA (Error Level Analysis - Inconsistência)\n"
    report += f"- Score de Edição: {ela_tamper:.2f}\n"
    if ela_tamper > 0.60:
        report += "- **ALERTA**: Detectada diferença de qualidade em áreas específicas da imagem. Sugere colagem (Copy-Paste).\n"
    elif ela_tamper < 0.30:
        report += "- Sem inconsistências locais relevantes de compressão.\n"
    report += f"- Detalhamento: {ela_result.explanation}\n\n"

    # CMFD (Clonagem de pixels)
    cmfd_result = analyze_cloning_cmfd(img=None, precomputed=forensic_data)
    cmfd_features = cmfd_result.raw_metrics.get("cloned_features", 0)

    report += "### CMFD (Copy-Move Forgery - Clonagem)\n"
    if cmfd_features > 30:
        report += f"- **ALERTA CRÍTICO**: Detectados {cmfd_features} blocos de pixels clonados.\n"
        report += f"- A probabilidade de fraude por Copy-Move beira 100%.\n"
    elif cmfd_features > 18:
        report += f"- **ALERTA**: Detectados {cmfd_features} pares de similaridade espacial anômala.\n"
        report += f"- Fortes indícios de carimbo de clonagem.\n"
    elif cmfd_features > 12:
        report += f"- Alerta leve: {cmfd_features} pontos suspeitos detectados.\n"
    else:
        report += "- Nenhuma clonagem de pixels detectada.\n"
    report += f"- Interpretação: {cmfd_result.explanation}\n\n"

    # === FASE 4: NOVA FERRAMENTA ===
    # Rotation/Resampling - entra na Câmara de Manipulação
    rotation_result = run_rotation_analysis(img=None, precomputed=forensic_data)
    rotation_score = rotation_result.raw_metrics.get("rotation_stress_score", 0)

    report += "### Rotation/Resampling Stress (Interpolação)\n"
    if rotation_score > 0.60:
        report += (
            f"- **ALERTA**: Estresse de interpolação alto ({rotation_score:.2f})\n"
        )
        report += "- Padrões periódicos de interpolação bicúbica detectados.\n"
        report += (
            "- Consistentes com rotação/redimensionamento de objetos (Photoshop).\n"
        )
    elif rotation_score > 0.35:
        report += f"- Estresse de interpolação moderado ({rotation_score:.2f})\n"
        report += "- Possíveis artefatos de reamostragem detectados.\n"
    else:
        report += f"- Estresse de interpolação baixo ({rotation_score:.2f})\n"
        report += "- Sem padrões significativos de interpolação.\n"
    report += f"- Interpretação: {rotation_result.explanation}\n\n"

    return report


def run_signal_chamber(forensic_data: dict) -> str:
    """
    Câmara focada na física do sensor (Ruído e Frequência).
    Simulação Matemática da Visão Humana Avançada.

    Args:
        forensic_data: Dados pré-computados do forense.py

    Returns:
        Relatório formatado em markdown com análises de sinal físico.
    """
    report = "## CÂMARA DE SINAL FÍSICO (Sensor)\n\n"

    # Noise/FFT Analysis
    fft_result = run_noise_fft_analysis(img=None, precomputed=forensic_data)
    prnu_var = fft_result.raw_metrics.get("prnu_var", 0)
    cfa_grad = fft_result.raw_metrics.get("cfa_grad", 0)
    fft_score = fft_result.raw_metrics.get("fft_score", 0)
    fft_lines = fft_result.raw_metrics.get("fft_lines_count", 0)
    fft_origin = forensic_data.get("fft_origin", fft_score)
    fft_tampering = forensic_data.get("fft_tampering", 0.0)

    report += "### PRNU (Photo-Response Non-Uniformity)\n"
    if prnu_var > 4.5:
        report += f"- Ruído do sensor: Natural (Variância: {prnu_var:.2f})\n"
        report += "- Característica de silício de câmera real detectada.\n"
    elif prnu_var < 2.0:
        report += f"- Ruído do sensor: Baixo (Variância: {prnu_var:.2f}) - Ruído liso (Synthetic Noise)\n"
        report += (
            "- Ausência de imperfeições térmicas; típico de imagens geradas por IA.\n"
        )
    else:
        report += f"- Ruído do sensor: Zona intermediária ({prnu_var:.2f})\n"
    report += "\n"

    report += "### CFA (Color Filter Array - Padrão Bayer)\n"
    if cfa_grad > 4.0:
        report += f"- Gradiente Bayer: Irregular ({cfa_grad:.2f})\n"
        report += "- Consistente com a interpolação física de um sensor real.\n"
    else:
        report += f"- Gradiente Bayer: Suave ({cfa_grad:.2f})\n"
        report += "- Transições de cor perfeitas demais; indício de redes neurais.\n"
    report += "\n"

    report += "### FFT (Transformada de Fourier - Grades de IA)\n"
    report += "Detecta 'grades' invisíveis deixadas por redes neurais generativas.\n"

    if fft_lines > 8 or fft_origin > 0.60:
        report += f"- **ANOMALIA GEOMÉTRICA**: Detectada grade sintética (Origin Score: {fft_origin:.2f}).\n"
        report += "- Isso prova que a imagem foi 'montada' por um algoritmo, não capturada por uma lente.\n"
    elif fft_lines > 0:
        report += f"- Detectados sinais leves de estruturação matemática ({fft_lines} linhas).\n"
    else:
        report += "- Espectro limpo: Ausência de grades matemáticas de IA.\n"

    if fft_tampering > 0.60:
        report += f"- Também há anomalias espectrais de edição/redimensionamento (FFT Tampering: {fft_tampering:.2f}).\n"

    # ELA como sinal de Origem (Misto)
    ela_origin = forensic_data.get("ela_origin", forensic_data.get("ela_score", 0.0))
    report += "\n### ELA (Contexto de Origem IA)\n"
    if ela_origin > 0.70:
        report += f"- **ALERTA**: Assinatura de compressão uniforme típica de IA ({ela_origin:.2f}).\n"
    elif ela_origin < 0.30:
        report += (
            f"- Ruído de compressão coerente com sensor físico ({ela_origin:.2f}).\n"
        )
    else:
        report += f"- Compressão em zona intermediária; sozinha não prova câmera nem IA ({ela_origin:.2f}).\n"

    report += f"- Interpretação: {fft_result.explanation}\n\n"

    # === FASE 4: NOVAS FERRAMENTAS ===
    # Laplace (Edge Analysis) - entra na Câmara de Sinal
    laplace_result = run_laplace_analysis(img=None, precomputed=forensic_data)
    laplace_var = laplace_result.raw_metrics.get("laplace_var", 0)
    laplace_score = laplace_result.raw_metrics.get("laplace_anomaly_score", 0)

    report += "### Laplace Edge Analysis (Variância de Bordas)\n"
    if laplace_score > 0.70:
        report += f"- **ANOMALIA**: Variância de bordas anormal ({laplace_var:.2f})\n"
        report += (
            "- Padrão de over-sharpening ou fundo excessivamente liso detectado.\n"
        )
    elif laplace_score > 0.40:
        report += f"- Variância de bordas moderada ({laplace_var:.2f})\n"
        report += "- Alguns artefatos de borda detectados.\n"
    else:
        report += f"- Variância de bordas natural ({laplace_var:.2f})\n"
        report += "- Padrão de bordas consistente com fotografia real.\n"
    report += f"- Interpretação: {laplace_result.explanation}\n\n"

    return report


def run_semantic_chamber(forensic_data: dict) -> str:
    """
    Câmara focada em análise neural e biométrica (ML + Face).

    Args:
        forensic_data: Dados pré-computados do forense.py

    Returns:
        Relatório formatado em markdown com análises semânticas.
    """
    report = "## CÂMARA SEMÂNTICA (Neural + Biometria)\n\n"

    # ViT/ML Analysis
    vit_result = run_vit_analysis(img=None, precomputed=forensic_data)
    ml_score = vit_result.raw_metrics.get("fake_prob", 0)

    report += "### ML ViT (Vision Transformer)\n"
    if ml_score > 0.85:
        report += f"- Score IA: {ml_score:.2%} - **Alta probabilidade de IA**\n"
    elif ml_score > 0.50:
        report += f"- Score IA: {ml_score:.2%} - Indícios moderados de IA\n"
    elif ml_score > 0.20:
        report += f"- Score IA: {ml_score:.2%} - Resultado ambíguo\n"
    else:
        report += f"- Score IA: {ml_score:.2%} - Sem evidência neural forte de IA, mas isso não prova câmera real\n"
    report += f"- Confiança: {vit_result.confidence}%\n"
    report += f"- Interpretação: {vit_result.explanation}\n\n"

    # Biometria/Anatomia
    anatomy_result = analyze_anatomy(img=None, precomputed=forensic_data)
    global_sym = anatomy_result.raw_metrics.get("global_symmetry_diff_pct", 0)
    iris_sym = anatomy_result.raw_metrics.get("iris_symmetry_diff_pct", 0)
    worst_iris = anatomy_result.raw_metrics.get("worst_iris_circularity_error_pct", 0)

    report += "### Biometria Facial (Anatomia)\n"
    if iris_sym > 30 or worst_iris > 25:
        report += f"- **ANOMALIA CRÍTICA**: Íris distorcida (simetria: {iris_sym:.1f}%, erro: {worst_iris:.1f}%)\n"
        report += "- Comum em imagens geradas por IA.\n"
    elif global_sym > 18:
        report += f"- Anomalia severa: Estrutura 3D assimétrica ({global_sym:.1f}%)\n"
    else:
        report += f"- Simetria facial: {global_sym:.1f}% (normal: < 12%)\n"
    report += f"- Interpretação: {anatomy_result.explanation}\n\n"

    return report


def run_metadata_chamber(forensic_data: dict) -> str:
    """
    Câmara focada em metadados (EXIF, XMP, C2PA, Hardware Seal).

    Args:
        forensic_data: Dados pré-computados do forense.py

    Returns:
        Relatório formatado em markdown com análise de metadados.
    """
    report = "## CÂMARA DE METADADOS\n\n"

    metadata_result = run_metadata_analysis(img=None, precomputed=forensic_data)
    has_camera = metadata_result.raw_metrics.get("has_camera_exif", False)
    has_ai_sig = metadata_result.raw_metrics.get("has_ai_signature", False)
    has_seal = metadata_result.raw_metrics.get("has_immunity_seal", False)
    found_tags = metadata_result.raw_metrics.get("found_tags", [])

    report += "### EXIF / XMP\n"
    if has_ai_sig:
        report += "- **ASSINATURA DE IA DETECTADA**\n"
    elif has_seal:
        report += "- **SELO DE IMUNIDADE DE HARDWARE** (Apple/Sony/Nikon)\n"
    elif has_camera:
        report += f"- Câmera real detectada: {', '.join(found_tags)}\n"
    else:
        report += "- Sem metadados de câmera ou assinaturas de IA\n"

    report += f"- Interpretação: {metadata_result.explanation}\n\n"

    return report


def run_all_chambers(forensic_data: dict) -> dict:
    """
    Executa todas as câmaras e retorna um dicionário com os relatórios.

    Args:
        forensic_data: Dados pré-computados do forense.py

    Returns:
        Dict com os 4 relatórios das câmaras.
    """
    return {
        "manipulation": run_manipulation_chamber(forensic_data),
        "signal": run_signal_chamber(forensic_data),
        "semantic": run_semantic_chamber(forensic_data),
        "metadata": run_metadata_chamber(forensic_data),
        "statistical": run_statistical_chamber(forensic_data),
    }


def run_statistical_chamber(forensic_data: dict) -> str:
    """
    Câmara focada na análise estatística do DNA dos pixels (Sprint 13).

    Interpreta Curtose, Assimetria, Entropia e LBP de forma leiga.

    Args:
        forensic_data: Dados pré-computados do forense.py

    Returns:
        Relatório formatado em markdown com análises estatísticas.
    """
    report = "## CÂMARA DE DNA ESTATÍSTICO (Micro-textura e Distribuição)\n\n"

    stat_result = run_statistical_analysis(img=None, precomputed=forensic_data)
    raw = stat_result.raw_metrics or {}

    kurtosis = raw.get("stat_kurtosis", 0.0)
    skew_sum = raw.get("stat_skewness", 0.0)
    entropy = raw.get("stat_entropy", 0.0)
    lbp_var = raw.get("lbp_variance", 0.0)
    signals = raw.get("signals", [])
    anomaly_score = raw.get("anomaly_score", 0.0)

    # === Curtose (Distribuição de Pixels) ===
    report += "### DNA DOS PIXELS (Curtose - Distribuição)\n"
    if kurtosis > 15.0:
        report += f"- **ANOMALIA**: Curtose = {kurtosis:.2f} (Distribuição muito pontiaguda)\n"
        report += "- Pixels 'amontoados' de forma artificial; típico de algoritmos generativos.\n"
    elif kurtosis < 1.0:
        report += f"- **ANOMALIA**: Curtose = {kurtosis:.2f} (Distribuição plana)\n"
        report += "- Ausência de extremos; padrão não-natural.\n"
    elif 2.0 <= kurtosis <= 10.0:
        report += f"- Curtose = {kurtosis:.2f} (Zona natural)\n"
        report += "- Distribuição típica de fotografia real.\n"
    else:
        report += f"- Curtose = {kurtosis:.2f} (Zona intermediária)\n"
    report += "\n"

    # === Assimetria (Skewness) ===
    report += "### SIMETRIA ESTATÍSTICA (Assimetria)\n"
    if skew_sum > 3.0:
        report += f"- **ANOMALIA**: Skewness = {skew_sum:.2f} (Alta assimetria)\n"
        report += "- distribuição unilateral de pixels.\n"
    elif skew_sum < 0.2:
        report += (
            f"- **ANOMALIA**: Skewness = {skew_sum:.2f} (Quase simétrica demais)\n"
        )
        report += "- Distribuição artificialmente simétrica.\n"
    else:
        report += f"- Skewness = {skew_sum:.2f} (Normal)\n"
    report += "\n"

    # === Entropia (Densidade de Informação) ===
    report += "### DENSIDADE DE INFORMAÇÃO (Entropia)\n"
    if entropy < 11.5:
        report += f"- **ALERTA**: Entropia = {entropy:.2f} (Muito baixa)\n"
        report += (
            "- Imagem 'limpa' demais; típica de IA que não captura ruído natural.\n"
        )
    elif entropy > 15.0:
        report += f"- **ALERTA**: Entropia = {entropy:.2f} (Muito alta)\n"
        report += "- Informação excessiva; pode indicar artefatos ou edição heavy.\n"
    else:
        report += f"- Entropia = {entropy:.2f} (Normal)\n"
    report += "- Densidade de informação consistente com fotografia real.\n"
    report += "\n"

    # === LBP (Micro-textura) ===
    report += "### ASSINATURA DE MICRO-TEXTURA (LBP)\n"
    if lbp_var < 2.5:
        report += f"- **ANOMALIA CRÍTICA**: LBP = {lbp_var:.2f} (Textura muito suave)\n"
        report += "- Textura 'plástica' ou excessivamente uniforme.\n"
        report += "- Forte indicativo de geração por IA.\n"
    elif lbp_var < 3.5:
        report += f"- **ALERTA**: LBP = {lbp_var:.2f} (Textura abaixo do normal)\n"
        report += "- Micro-textura mais suave que o típico de câmera real.\n"
    else:
        report += f"- LBP = {lbp_var:.2f} (Textura natural)\n"
        report += "- Variação de micro-textura consistente com sensor de câmera.\n"
    report += "\n"

    # === Sinais e Booster ===
    if signals:
        report += "### SINAIS ESTATÍSTICOS DETECTADOS\n"
        for sig in signals:
            report += f"- {sig}\n"
        report += f"\n"

    if anomaly_score > 0.4 and len(signals) >= 2:
        report += "### 🚨 BOOSTER ESTATÍSTICO ATIVADO\n"
        report += f"- Score de anomalia: {anomaly_score:.2f}\n"
        report += f"- {len(signals)} sinais convergiram na mesma direção.\n"
        report += "- Houve consenso matemático de anomalias na zona de incerteza.\n"

    report += f"- Interpretação: {stat_result.explanation}\n\n"

    return report


def format_chambers_for_llm(forensic_data: dict) -> str:
    """
    Formata todas as câmaras em um único texto para enviar ao LLM Supervisor.

    Args:
        forensic_data: Dados pré-computados do forense.py

    Returns:
        String formatada com todos os relatórios das câmaras.
    """
    chambers = run_all_chambers(forensic_data)

    combined = "=" * 60 + "\nRELATÓRIO DAS CÂMARAS FORENSES\n" + "=" * 60 + "\n\n"

    for name, report in chambers.items():
        combined += report + "\n"

    # Adiciona informações da Matriz 2D (Fase 3)
    source_score = forensic_data.get("source_score")
    classificacao_origem = forensic_data.get("classificacao_origem")
    tampering_score = forensic_data.get("tampering_score")
    classificacao_integridade = forensic_data.get("classificacao_integridade")
    dominant_signals = forensic_data.get("dominant_signals", [])
    suppressed_signals = forensic_data.get("suppressed_signals", [])
    # Include statistical signals in dominant signals
    stat_data = forensic_data.get("stat_signals", [])
    if stat_data and stat_data not in dominant_signals:
        for sig in stat_data:
            if sig not in dominant_signals:
                dominant_signals.append(sig)

    combined += (
        "\n" + "=" * 60 + "\nMATRIZ 2D: ORIGEM vs INTEGRIDADE\n" + "=" * 60 + "\n\n"
    )

    if source_score is not None:
        combined += f"### EIXO 1: ORIGEM (De onde veio a imagem?)\n"
        combined += f"- Score de Origem: {source_score:.2f} (0.0=Câmera, 1.0=IA)\n"
        combined += f"- Classificação: **{classificacao_origem or 'Indefinida'}**\n\n"

    if tampering_score is not None:
        combined += f"### EIXO 2: INTEGRIDADE (A imagem foi editada?)\n"
        combined += f"- Score de Integridade: {tampering_score:.2f} (0.0=Intacta, 1.0=Manipulada)\n"
        combined += (
            f"- Classificação: **{classificacao_integridade or 'Indefinida'}**\n\n"
        )

    if dominant_signals:
        combined += "### SINAIS DOMINANTES (O que mais gritou)\n"
        for signal in dominant_signals:
            combined += f"- {signal}\n"
        combined += "\n"

    if suppressed_signals:
        combined += "### SINAIS SUPRIMIDOS (Falsos positivos evitados)\n"
        for signal in suppressed_signals:
            combined += f"- {signal}\n"
        combined += "\n"

    return combined
