from pydantic import BaseModel, Field
from typing import Optional


class AnalysisResponse(BaseModel):
    """Schema de resposta do endpoint de análise forense."""
    ia_probability_percent: float = Field(..., description="Probabilidade de IA em percentual (0-100)")
    classification_text: str = Field(..., description="Texto descritivo da classificação")
    classification: str = Field(..., description="Classificação categórica: 'Provável IA', 'Provável real' ou 'Incerto'")
    
    # Métricas forenses
    received_size: str = Field(..., description="Dimensões da imagem (LxA)")
    brightness_avg: float = Field(..., description="Média de brilho (0-255)")
    brightness_var: float = Field(..., description="Variância de brilho")
    ela_score: float = Field(..., description="Score de Error Level Analysis")
    entropy_approx: float = Field(..., description="Aproximação de entropia via desvio padrão")
    fft_score: float = Field(..., description="Score da Transformada de Fourier")
    fake_score: float = Field(..., description="Score final de detecção de IA (0-1)")
    
    # Visuais
    ela_heatmap_full: Optional[str] = Field(None, description="Data URI do heatmap ELA em base64")
    ela_heatmap_base64: Optional[str] = Field(None, description="Heatmap ELA raw base64")
    
    # Freemium
    upsell_message: str = Field(..., description="Mensagem de upsell para relatório pago")
    credits_remaining: int = Field(..., description="Créditos restantes do usuário")
    credit_used: bool = Field(..., description="Se um crédito foi consumido nesta análise")
    credit_message: str = Field(..., description="Mensagem descritiva sobre o consumo de crédito")
