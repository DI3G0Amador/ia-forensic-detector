from pydantic import BaseModel, Field
from typing import Optional

class AnalysisResponse(BaseModel):
    """Schema de resposta do endpoint de análise forense."""
    ia_probability_percent: float = Field(..., description="Probabilidade de IA em percentual (0-100)")
    classification_text: str = Field(..., description="Texto descritivo da classificação")
    classification: str = Field(..., description="Classificação categórica: 'Provável IA', 'Provável real' ou 'Incerto'")
    
    # Métricas forenses físicas e neurais
    received_size: str = Field(..., description="Dimensões originais da evidência (LxA)")
    ela_score: float = Field(..., description="Índice de anomalia de compressão (Error Level Analysis)")
    prnu_var: float = Field(..., description="Variância do ruído microscópico de silício do sensor (PRNU/Wavelet)")
    cfa_grad: float = Field(..., description="Gradiente de interpolação da matriz de filtro de cor (CFA/Bayer)")
    ml_score: float = Field(..., description="Confiança bruta do modelo de Machine Learning (ViT/Swin)")
    fake_score: float = Field(..., description="Score matemático final da fusão híbrida (0-1)")
    
    # Visuais e Evidências
    ela_heatmap_full: Optional[str] = Field(None, description="Data URI do heatmap ELA em base64 para renderização imediata")
    
    # Sistema Freemium (PocketBase)
    upsell_message: str = Field(..., description="Mensagem de upsell para conversão do relatório pago")
    credits_remaining: int = Field(..., description="Saldo de créditos restantes do usuário")
    credit_used: bool = Field(..., description="Flag booleana indicando se um crédito foi descontado nesta transação")
    credit_message: str = Field(..., description="Mensagem de status sobre o consumo de crédito")