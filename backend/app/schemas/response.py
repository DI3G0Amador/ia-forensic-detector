from pydantic import BaseModel, Field
from typing import Optional


class AnalysisResponse(BaseModel):
    """Schema de resposta do endpoint de análise forense."""

    ia_probability_percent: float = Field(
        ..., description="Probabilidade de IA em percentual (0-100)"
    )
    classification_text: str = Field(
        ..., description="Texto descritivo da classificação"
    )
    classification: str = Field(
        ...,
        description="Classificação categórica: 'Provável IA', 'Provável real' ou 'Incerto'",
    )

    # Detecção de Screenshot (Sprint 12)
    is_screenshot: bool = Field(
        False, description="Verdadeiro se for um print de tela detectado"
    )
    requires_confirmation: bool = Field(
        False, description="Verdadeiro se requer confirmação do usuário (Pre-Check)"
    )
    screenshot_reason: Optional[str] = Field(
        None, description="Motivo pelo qual a imagem foi classificada como print"
    )

    # Métricas forenses físicas e neurais
    received_size: str = Field(
        ..., description="Dimensões originais da evidência (LxA)"
    )
    ela_score: float = Field(
        ..., description="Índice de anomalia de compressão (Error Level Analysis)"
    )
    prnu_var: float = Field(
        ...,
        description="Variância do ruído microscópico de silício do sensor (PRNU/Wavelet)",
    )
    cfa_grad: float = Field(
        ...,
        description="Gradiente de interpolação da matriz de filtro de cor (CFA/Bayer)",
    )
    ml_score: float = Field(
        ..., description="Confiança bruta do modelo de Machine Learning (ViT/Swin)"
    )
    fake_score: float = Field(
        ..., description="Score matemático final da fusão híbrida (0-1)"
    )
    cmfd_features: Optional[int] = Field(
        None, description="Quantidade de evidências de clonagem detectadas pelo CMFD"
    )
    anatomy_score: Optional[float] = Field(
        None, description="Score biométrico de anomalia anatômica (0.0-1.0)"
    )

    # Visuais e Evidências
    ela_heatmap_full: Optional[str] = Field(
        None, description="Data URI do heatmap ELA em base64 para renderização imediata"
    )
    thumbnail: Optional[str] = Field(
        None, description="Miniatura leve (~5-10KB) para exibição no histórico"
    )

    # Fase 2: FFT com Hough + PRNU com Variância (Heatmaps visuais)
    fft_heatmap: Optional[str] = Field(
        None,
        description="Data URI do espectro FFT com linhas detectadas (Hough Transform)",
    )
    fft_lines_count: Optional[int] = Field(
        None, description="Quantidade de linhas retas detectadas no espectro FFT"
    )
    prnu_heatmap: Optional[str] = Field(
        None, description="Data URI do mapa de calor do ruído PRNU (Wavelet/VIRIDIS)"
    )
    fft_origin: Optional[float] = Field(
        None, description="Score de origem no domínio FFT (0.0=câmera, 1.0=IA)"
    )
    fft_tampering: Optional[float] = Field(
        None, description="Score espectral de edição/redimensionamento"
    )
    ela_origin: Optional[float] = Field(
        None, description="Score ELA orientado à origem da imagem"
    )
    ela_tampering: Optional[float] = Field(
        None, description="Score ELA orientado à integridade/edição"
    )

    # Sistema Freemium (PocketBase)
    upsell_message: str = Field(
        ..., description="Mensagem de upsell para conversão do relatório pago"
    )
    credits_remaining: int = Field(
        ..., description="Saldo de créditos restantes do usuário"
    )
    reports_remaining: int = Field(
        0, description="Saldo de créditos de relatório restantes do usuário"
    )
    credit_used: bool = Field(
        ...,
        description="Flag booleana indicando se um crédito foi descontado nesta transação",
    )
    credit_message: str = Field(
        ..., description="Mensagem de status sobre o consumo de crédito"
    )
    plan: Optional[str] = Field(
        None, description="Plano atual do usuário (free, basic, advanced, pro)"
    )

    # Sistema Multi-Agentes (CrewAI Supervisor)
    supervisor_explanation: Optional[str] = Field(
        None, description="Explicação em linguagem natural do Supervisor IA"
    )
    supervisor_confidence: Optional[int] = Field(
        None, description="Nível de confiança do Supervisor (0-100)"
    )
    supervisor_justification: Optional[str] = Field(
        None, description="Resumo técnico dos fatores decisivos"
    )
    agent_reports: Optional[list] = Field(
        None, description="Relatórios individuais dos agentes especialistas"
    )

    # Identificador para download (Sprint 5)
    analysis_id: Optional[str] = Field(
        None, description="ID interno da análise para geração do laudo PDF"
    )

    # Fase 3: Matriz 2D (Origem vs Integridade)
    source_score: Optional[float] = Field(
        None, description="Score de origem (0.0=Câmera, 1.0=IA)"
    )
    classificacao_origem: Optional[str] = Field(
        None,
        description="Classificação de origem: Câmera Real, Gerada por IA, ou Origem Incerta",
    )
    tampering_score: Optional[float] = Field(
        None, description="Score de integridade (0.0=Intacta, 1.0=Manipulada)"
    )
    classificacao_integridade: Optional[str] = Field(
        None,
        description="Classificação de integridade: Intacta, Manipulada Digitalmente, ou Possível Edição Leve",
    )
    combined_verdict: Optional[str] = Field(
        None, description="Veredito combinado da Matriz 2D (Origem + Integridade)"
    )
    combined_summary: Optional[str] = Field(
        None, description="Resumo textual do veredito combinado da Matriz 2D"
    )
    dominant_signals: Optional[list] = Field(
        None, description="Lista dos 2 sinais mais fortes detectados"
    )
    suppressed_signals: Optional[list] = Field(
        None, description="Lista de sinais suprimidos (falsos positivos evitados)"
    )

    # Fase 4: Ferramentas Avançadas (Laplace + Rotation)
    laplace_var: Optional[float] = Field(
        None, description="Variância do Laplaciano (bordas)"
    )
    laplace_anomaly_score: Optional[float] = Field(
        None, description="Score de anomalia de bordas (0.0=natural, 1.0=artificial)"
    )
    rotation_stress_score: Optional[float] = Field(
        None,
        description="Score de estresse de interpolação (rotação/redimensionamento)",
    )
    export_like_score: Optional[float] = Field(
        None, description="Prior fraco para canvas com perfil de export sintético"
    )
    screenshot_roi_applied: Optional[bool] = Field(
        None,
        description="Indica se houve recorte inteligente da área útil em screenshot",
    )
    screenshot_roi_reason: Optional[str] = Field(
        None, description="Motivo técnico do ROI aplicado em screenshot"
    )

    # Fase 6: Análise Estatística (Sprint 13)
    stat_kurtosis: Optional[float] = Field(
        None, description="Curtose média dos canais RGB (distribuição de pixels)"
    )
    stat_skewness: Optional[float] = Field(
        None, description="Soma das magnitudes de assimetria por canal RGB"
    )
    stat_entropy: Optional[float] = Field(
        None, description="Entropia global da imagem (informação)"
    )
    lbp_variance: Optional[float] = Field(
        None, description="Variância do padrão LBP (micro-textura)"
    )
    known_ai_signature: Optional[str] = Field(
        None,
        description="Assinatura de IA detectada (Gemini, DALL-E, Midjourney, etc.)",
    )

    # Sprint 14: Deepfake Detection
    deepfake_score: Optional[float] = Field(
        None, description="Score de probabilidade de deepfake (face swap)"
    )
    deepfake_signals: Optional[list] = Field(
        None, description="Lista de sinais específicos de manipulação facial"
    )
    deepfake_face_detected: Optional[bool] = Field(
        None, description="Indica se uma face foi detectada para análise"
    )
