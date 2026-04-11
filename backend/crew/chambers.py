"""
chambers.py — Agrupamento de relatórios forenses por tema.

Este arquivo contém as "Câmaras" - funções de formatação que recebem
os dados pré-computados do forense.py e montam relatórios temáticos.

SEM Agentes, sem LLM, SEM re-execução de tools - apenas leitura direta do dict.
"""

# Importações removidas - agora usamos dados diretos do forensic_data


def run_manipulation_chamber(forensic_data: dict) -> str:
    """
    Câmara focada em detectar edição humana (Photoshop, colagens).
    Usa dados pré-computados do forense.py - SEM re-execução de tools.

    Args:
        forensic_data: Dados pré-computados do forense.py

    Returns:
        Relatório formatado em markdown com análises de manipulação.
    """
    report = "## CÂMARA DE MANIPULAÇÃO DIGITAL\n\n"

    # ELA (Contexto de Edição) - LIDO DIRETO DO DICIONÁRIO
    ela_tamper = forensic_data.get("ela_tampering", 0.0)
    ela_origin = forensic_data.get("ela_origin", 0.0)

    report += f"### ELA (Error Level Analysis - Inconsistência)\n"
    report += f"- Score de Edição: {ela_tamper:.2f}\n"
    if ela_tamper > 0.60:
        report += "- **ALERTA**: Detectada diferença de qualidade em áreas específicas da imagem. Sugere colagem (Copy-Paste).\n"
    elif ela_tamper < 0.30:
        report += "- Sem inconsistências locais relevantes de compressão.\n"
    report += f"- Score de Origem: {ela_origin:.2f}\n\n"

    # CMFD (Clonagem de pixels) - LIDO DIRETO
    cmfd_features = forensic_data.get("cmfd_features", 0)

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
    report += "\n"

    # Rotation/Resampling - LIDO DIRETO
    rotation_score = forensic_data.get("rotation_stress_score", 0)

    report += "### Rotation/Resampling Stress (Interpolação)\n"
    if rotation_score > 0.60:
        report += (
            f"- **ALERTA**: Estresse de interpolação alto ({rotation_score:.2f})\n"
        )
        report += "- Padrões periódicos de interpolação bicúbica detectados.\n"
    elif rotation_score > 0.35:
        report += f"- Estresse de interpolação moderado ({rotation_score:.2f})\n"
    else:
        report += f"- Estresse de interpolação baixo ({rotation_score:.2f})\n"
    report += "\n"

    return report


def run_signal_chamber(forensic_data: dict) -> str:
    """
    Câmara focada na física do sensor (Ruído e Frequência).
    Usa dados pré-computados do forense.py - SEM re-execução de tools.
    """
    report = "## CÂMARA DE SINAL FÍSICO (Sensor)\n\n"

    # LIDO DIRETO DO DICIONÁRIO
    prnu_var = forensic_data.get("prnu_var", 0)
    cfa_grad = forensic_data.get("cfa_grad", 0)
    fft_lines = forensic_data.get("fft_lines_count", 0)
    fft_origin = forensic_data.get("fft_origin", 0)
    fft_tampering = forensic_data.get("fft_tampering", 0.0)
    laplace_anomaly = forensic_data.get("laplace_anomaly_score", 0)

    report += "### PRNU (Photo-Response Non-Uniformity)\n"
    if prnu_var > 4.5:
        report += f"- Ruído do sensor: Natural (Variância: {prnu_var:.2f})\n"
    elif prnu_var < 2.0:
        report += f"- Ruído do sensor: Baixo ({prnu_var:.2f}) - Ruído liso (IA)\n"
    else:
        report += f"- Ruído do sensor: Zona intermediária ({prnu_var:.2f})\n"
    report += "\n"

    report += "### CFA (Color Filter Array - Padrão Bayer)\n"
    if cfa_grad > 4.0:
        report += f"- Gradiente Bayer: Irregular ({cfa_grad:.2f})\n"
    else:
        report += f"- Gradiente Bayer: Suave ({cfa_grad:.2f})\n"
    report += "\n"

    report += "### FFT (Transformada de Fourier - Grades de IA)\n"
    if fft_lines > 8 or fft_origin > 0.60:
        report += f"- **ANOMALIA GEOMÉTRICA**: Grade sintética detectada (score: {fft_origin:.2f})\n"
    elif fft_lines > 0:
        report += f"- Sinais leves de estruturação matemática ({fft_lines} linhas)\n"
    else:
        report += "- Espectro limpo\n"
    report += "\n"

    # Laplace Edge Analysis - LIDO DIRETO
    report += "### Laplace Edge Analysis\n"
    if laplace_anomaly > 0.70:
        report += (
            f"- **ANOMALIA**: Variância de bordas anormal ({laplace_anomaly:.2f})\n"
        )
    elif laplace_anomaly > 0.40:
        report += f"- Variância de bordas moderada ({laplace_anomaly:.2f})\n"
    else:
        report += f"- Variância de bordas natural ({laplace_anomaly:.2f})\n"
    report += "\n"

    return report

    return report


def run_semantic_chamber(forensic_data: dict) -> str:
    """
    Câmara focada em análise neural e biométrica (ML + Face).
    Usa dados pré-computados do forense.py - SEM re-execução de tools.
    """
    report = "## CÂMARA SEMÂNTICA (Neural + Biometria)\n\n"

    # ML Score - LIDO DIRETO
    ml_score = forensic_data.get("ml_score", 0)

    report += "### ML ViT (Vision Transformer)\n"
    if ml_score > 0.85:
        report += f"- Score IA: {ml_score:.2%} - **Alta probabilidade de IA**\n"
    elif ml_score > 0.50:
        report += f"- Score IA: {ml_score:.2%} - Indícios moderados de IA\n"
    elif ml_score > 0.20:
        report += f"- Score IA: {ml_score:.2%} - Resultado ambíguo\n"
    else:
        report += f"- Score IA: {ml_score:.2%} - Sem evidência neural forte\n"
    report += "\n"

    # Biometria - LIDO DIRETO
    iris_error = forensic_data.get("iris_error", 0)
    anatomy_score = forensic_data.get("anatomy_score", 0)

    report += "### Biometria Facial (Anatomia)\n"
    if iris_error > 25:
        report += f"- **ANOMALIA CRÍTICA**: Íris distorcida (erro: {iris_error:.1f}%)\n"
    elif anatomy_score > 0.5:
        report += f"- Anomalia detectada (score: {anatomy_score:.2f})\n"
    else:
        report += f"- Estrutura facial consistente com imagem real\n"
    report += "\n"

    return report


def run_metadata_chamber(forensic_data: dict) -> str:
    """
    Câmara focada em metadados (EXIF, XMP, C2PA, Hardware Seal).
    Usa dados pré-computados do forense.py - SEM re-execução de tools.
    """
    report = "## CÂMARA DE METADADOS\n\n"

    # LIDO DIRETO DO DICIONÁRIO
    has_seal = forensic_data.get("has_immunity_seal", False)
    known_sig = forensic_data.get("known_ai_signature")
    export_score = forensic_data.get("export_like_score", 0)

    report += "### EXIF / XMP\n"
    if known_sig:
        report += f"- **ASSINATURA DE IA DETECTADA**: {known_sig}\n"
    elif has_seal:
        report += "- **SELO DE IMUNIDADE DE HARDWARE** (Apple/Sony/Nikon)\n"
    else:
        report += "- Sem metadados de câmera ou assinaturas de IA\n"

    if export_score >= 1.0:
        report += "- **Perfil de Export Sintético** detectado\n"

    report += "\n"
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
        "deepfake": run_deepfake_chamber(forensic_data),
    }


def run_statistical_chamber(forensic_data: dict) -> str:
    """
    Câmara focada na análise estatística do DNA dos pixels.
    Usa dados pré-computados do forense.py - SEM re-execução de tools.
    """
    report = "## CÂMARA DE DNA ESTATÍSTICO (Micro-textura e Distribuição)\n\n"

    # LIDO DIRETO DO DICIONÁRIO
    kurtosis = forensic_data.get("stat_kurtosis", 0.0)
    skew_sum = forensic_data.get("stat_skewness", 0.0)
    entropy = forensic_data.get("stat_entropy", 0.0)
    lbp_var = forensic_data.get("lbp_variance", 0.0)
    signals = forensic_data.get("stat_signals", [])

    # Curtose
    report += "### DNA DOS PIXELS (Curtose)\n"
    if kurtosis > 15.0:
        report += (
            f"- **ANOMALIA**: Curtose = {kurtosis:.2f} (Distribuição pontiaguda)\n"
        )
    elif kurtosis < 1.0:
        report += f"- **ANOMALIA**: Curtose = {kurtosis:.2f} (Distribuição plana)\n"
    elif 2.0 <= kurtosis <= 10.0:
        report += f"- Curtose = {kurtosis:.2f} (Zona natural)\n"
    else:
        report += f"- Curtose = {kurtosis:.2f} (Zona intermediária)\n"
    report += "\n"

    # Entropia
    report += "### DENSIDADE DE INFORMAÇÃO (Entropia)\n"
    if entropy < 11.5:
        report += f"- **ALERTA**: Entropia = {entropy:.2f} (Muito baixa - IA)\n"
    elif entropy > 15.0:
        report += f"- **ALERTA**: Entropia = {entropy:.2f} (Muito alta - Edição)\n"
    else:
        report += f"- Entropia = {entropy:.2f} (Normal)\n"
    report += "\n"

    # LBP
    report += "### ASSINATURA DE MICRO-TEXTURA (LBP)\n"
    if lbp_var < 2.5:
        report += f"- **ANOMALIA CRÍTICA**: LBP = {lbp_var:.2f} (Textura muito suave)\n"
    elif lbp_var < 3.5:
        report += f"- **ALERTA**: LBP = {lbp_var:.2f} (Abaixo do normal)\n"
    else:
        report += f"- LBP = {lbp_var:.2f} (Textura natural)\n"
    report += "\n"

    # Sinais
    if signals:
        report += "### SINAIS DETECTADOS\n"
        for sig in signals:
            report += f"- {sig}\n"

    return report


def run_deepfake_chamber(forensic_data: dict) -> str:
    """
    Câmara focada na detecção de deepfakes (Face Swap).
    Usa dados pré-computados do forense.py - SEM re-execução de tools.
    """
    report = "## CÂMARA DE DEEPFAKE (Manipulação Facial)\n\n"

    # LIDO DIRETO DO DICIONÁRIO
    deepfake_score = forensic_data.get("deepfake_score", 0.0)
    deepfake_signals = forensic_data.get("deepfake_signals", [])
    face_detected = forensic_data.get("deepfake_face_detected", False)

    if not face_detected:
        report += "### Status\n"
        report += "- Nenhuma face detectada para análise de deepfake.\n"
        report += "- Análise de manipulação facial não aplicável.\n"
        return report

    report += f"### Score de Deepfake\n"
    if deepfake_score > 0.7:
        report += f"- **ALTA PROBABILIDADE DE FACE SWAP**: {deepfake_score:.2f}\n"
    elif deepfake_score > 0.5:
        report += f"- **ALERTA**: Probabilidade moderada de manipulação facial: {deepfake_score:.2f}\n"
    elif deepfake_score > 0.3:
        report += f"- Sinais leves de deepfake detectados: {deepfake_score:.2f}\n"
    else:
        report += f"- Sem evidências de manipulação facial: {deepfake_score:.2f}\n"

    if deepfake_signals:
        report += "\n### Sinais de Deepfake Detectados\n"
        for sig in deepfake_signals:
            report += f"- {sig}\n"

    report += "\n"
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
