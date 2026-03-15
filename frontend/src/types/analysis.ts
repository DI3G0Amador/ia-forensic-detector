/** Resposta da API de análise forense (espelho do backend AnalysisResponse) */
export interface AnalysisResponse {
  ia_probability_percent: number
  classification_text: string
  classification: 'Provável IA' | 'Provável real' | 'Incerto'

  // Métricas forenses
  received_size: string
  brightness_avg: number
  brightness_var: number
  ela_score: number
  entropy_approx: number
  fft_score: number
  fake_score: number

  // Visuais
  ela_heatmap_full: string | null
  ela_heatmap_base64: string | null

  // Freemium
  upsell_message: string
  credits_remaining: number
  credit_used: boolean
  credit_message: string
}

/** Request body para o endpoint de análise */
export interface AnalysisRequest {
  image_base64: string
}
